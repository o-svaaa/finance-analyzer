import json
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import app

pytestmark = pytest.mark.integration


def register(client, email="owner@example.test", initial="10000"):
    details = {"email": email, "password": "example-password", "initial": initial}
    response = client.post("/register", data=details)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    return details


def operation(amount, description, day, kind="expense"):
    return {"kind": kind, "amount": amount, "description": description, "operation_date": day.isoformat()}


def set_budget(client, month, category_id, amount):
    response = client.post("/budgets", data={"month": month, "category_id": category_id, "amount": amount})
    assert response.status_code == 303


def category_id(name):
    with connect() as db:
        return db.execute("SELECT id FROM categories WHERE name = %s", (name,)).fetchone()["id"]


def records(query):
    with connect() as db:
        return db.execute(query).fetchall()


def chart_data(response, element_id):
    match = re.search(rf'<script id="{element_id}" type="application/json">(.*?)</script>', response.text)
    assert match
    return json.loads(match.group(1))


def test_registration_login_and_transaction_lifecycle(client):
    assert client.get("/transactions").headers["location"] == "/login"
    details = register(client)
    assert records("SELECT password_hash FROM users")[0]["password_hash"] != details["password"]
    assert client.post("/register", data=details).status_code == 422
    assert client.post("/login", data={**details, "password": "wrong-password"}).status_code == 422
    today = date.today()
    assert client.post("/transactions", data=operation("8000", "Стипендия", today, "income")).status_code == 303
    expense = operation("1250,50", "Продукты", today)
    assert client.post("/transactions", data=expense).status_code == 303
    assert client.post("/transactions", data={**expense, "amount": "0"}).status_code == 422
    assert "16 749,50 ₽" in client.get("/").text

    entry = records("SELECT id, amount, category_id FROM transactions WHERE kind = 'expense'")[0]
    assert entry["amount"] == Decimal("1250.50")
    assert entry["category_id"] == category_id("Продукты")
    path = f"/transactions/{entry['id']}"
    assert client.post(f"{path}/edit", data={**expense, "amount": "1500",
                       "category_id": category_id("Прочее")}).status_code == 303
    assert "Прочее" in client.get("/transactions").text
    assert "16 500,00 ₽" in client.get("/").text
    assert client.post(f"{path}/delete").status_code == 303
    assert "18 000,00 ₽" in client.get("/").text
    assert client.post("/logout").status_code == 303
    assert client.get("/").headers["location"] == "/login"
    assert client.post("/login", data=details).status_code == 303
    assert "Стипендия" in client.get("/transactions").text


def test_budget_crossing_read_state_and_recategorization(client):
    register(client)
    today = date.today()
    month = today.strftime("%Y-%m")
    previous_month = today.replace(day=1) - timedelta(days=1)
    set_budget(client, month, category_id("Продукты"), "1000")
    for day, amount in [(previous_month, "500"), (today, "1000")]:
        assert client.post("/transactions", data=operation(amount, "Продукты", day)).status_code == 303
    assert "100,00 %" in client.get("/budgets").text
    assert records("SELECT id FROM notifications") == []

    expense = operation("250", "Продукты дополнительно", today)
    assert client.post("/transactions", data=expense).status_code == 303
    assert "125,00 %" in client.get("/budgets").text
    assert "Лимит превышен" in client.get("/budgets").text
    alert = records("SELECT id, kind, read_at FROM notifications")[0]
    assert alert["kind"] == "budget" and alert["read_at"] is None
    assert "Превышен бюджет категории" in client.get("/notifications").text
    assert client.post(f"/notifications/{alert['id']}/read").status_code == 303
    assert records("SELECT read_at FROM notifications")[0]["read_at"] is not None

    entry = records("SELECT id FROM transactions WHERE description = 'Продукты дополнительно'")[0]
    assert client.post(f"/transactions/{entry['id']}/edit",
                       data={**expense, "category_id": category_id("Прочее")}).status_code == 303
    assert "В пределах лимита" in client.get("/budgets").text
    set_budget(client, month, category_id("Продукты"), "2000")
    assert "50,00 %" in client.get("/budgets").text
    assert len(records("SELECT id FROM notifications")) == 1


def test_concurrent_expenses_create_one_budget_notification(client):
    register(client)
    today = date.today()
    set_budget(client, today.strftime("%Y-%m"), category_id("Продукты"), "1000")
    cookies = dict(client.cookies)

    def submit(_):
        with closing(TestClient(app, cookies=cookies, follow_redirects=False)) as request:
            return request.post("/transactions", data=operation("1100", "Продукты", today)).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(submit, range(2))) == [303, 303]
    assert records("SELECT SUM(amount) AS total FROM transactions")[0]["total"] == 2200
    assert len(records("SELECT id FROM notifications WHERE kind = 'budget'")) == 1


def test_savings_goal_lifecycle(client):
    register(client)
    detail = {"title": "Поездка", "target": "1000", "deadline": (date.today() + timedelta(days=30)).isoformat()}
    assert client.post("/goals/new", data=detail).status_code == 303
    goal = records("SELECT id FROM goals")[0]
    path = f"/goals/{goal['id']}"
    assert client.post(f"{path}/deposit", data={"amount": "-10"}).status_code == 422
    assert client.post(f"{path}/deposit", data={"amount": "400"}).status_code == 303
    assert "40,00 %" in client.get("/goals").text
    assert records("SELECT id FROM notifications") == []
    assert client.post(f"{path}/deposit", data={"amount": "600"}).status_code == 303
    assert "100,00 %" in client.get("/goals").text
    assert client.post(f"{path}/deposit", data={"amount": "100"}).status_code == 303
    assert records("SELECT saved FROM goals")[0]["saved"] == 1100
    assert len(records("SELECT id FROM notifications WHERE kind = 'goal'")) == 1
    assert client.post(f"{path}/edit", data={**detail, "title": "Отпуск"}).status_code == 303
    assert "Отпуск" in client.get("/goals").text
    assert client.post(f"{path}/delete").status_code == 303
    assert records("SELECT id FROM goals") == []


def test_analytics_periods_and_chart_data(client):
    register(client)
    first = date.today() - timedelta(days=1)
    last = date.today()
    previous = first - timedelta(days=1)
    for data in [
        operation("1250", "Продукты", first),
        operation("250", "Такси", last),
        operation("400", "Продукты ранее", previous),
        operation("8000", "Стипендия", last, "income"),
    ]:
        assert client.post("/transactions", data=data).status_code == 303
    dates = {"start": first.isoformat(), "end": last.isoformat()}
    report = client.get("/analytics", params={**dates, "compare_start": previous, "compare_end": previous})
    assert report.status_code == 200
    assert "+1 100,00 ₽" in report.text and "+275,00 %" in report.text
    assert chart_data(report, "expense-data") == [
        {"category": "Продукты", "amount": 1250.0}, {"category": "Транспорт", "amount": 250.0},
    ]
    assert chart_data(report, "timeline-data") == [
        {"label": first.strftime("%d.%m.%Y"), "amount": 1250.0},
        {"label": last.strftime("%d.%m.%Y"), "amount": 250.0},
    ]
    for name in ("chart.umd.js", "analytics.js"):
        script = re.search(rf'src="(/static/{re.escape(name)}\?v=([a-f0-9]{{16}}))"', report.text)
        assert script
        asset = client.get(script.group(1))
        assert asset.status_code == 200
        assert sha256(asset.content).hexdigest()[:16] == script.group(2)
    assert '<details id="timeline-table" open>' in report.text
    assert f'<td>{first:%d.%m.%Y}</td><td class="amount">1 250,00 ₽</td>' in report.text
    assert client.get("/analytics", params={**dates, "compare_start": previous}).status_code == 422
    empty = previous - timedelta(days=1)
    report = client.get("/analytics", params={**dates, "compare_start": empty, "compare_end": empty})
    assert "Процент не рассчитывается" in report.text


def test_accounts_cannot_access_each_others_data(client):
    register(client)
    today = date.today()
    assert client.post("/transactions", data=operation("1200", "Продукты владельца", today)).status_code == 303
    set_budget(client, today.strftime("%Y-%m"), category_id("Продукты"), "1000")
    assert client.post("/goals/new", data={"title": "Цель владельца", "target": "1000",
                                         "deadline": today.isoformat()}).status_code == 303
    entry = records("SELECT id FROM transactions")[0]["id"]
    goal = records("SELECT id FROM goals")[0]["id"]
    alert = records("SELECT id FROM notifications")[0]["id"]
    with closing(TestClient(app, follow_redirects=False)) as other:
        for page in ("/budgets", "/goals", "/analytics", "/notifications"):
            assert other.get(page).headers["location"] == "/login"
        register(other, "other@example.test", initial="0")
        assert other.get(f"/transactions/{entry}/edit").status_code == 404
        assert other.post(f"/transactions/{entry}/delete").status_code == 404
        assert other.post(f"/goals/{goal}/deposit", data={"amount": "100"}).status_code == 404
        assert other.post(f"/notifications/{alert}/read").status_code == 404
        assert "Операций пока нет" in other.get("/transactions").text
        assert "Лимиты за этот месяц пока не заданы" in other.get("/budgets").text
        assert "Целей пока нет" in other.get("/goals").text
        assert "За выбранный период расходов нет" in other.get("/analytics").text
        assert "Уведомлений пока нет" in other.get("/notifications").text
    assert records("SELECT saved FROM goals")[0]["saved"] == 0
    assert records("SELECT read_at FROM notifications")[0]["read_at"] is None
