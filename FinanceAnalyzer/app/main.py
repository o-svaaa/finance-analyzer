import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date
from hashlib import sha256
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .analytics import expense_report, expense_timeline
from .auth import current_user, password_hash, password_matches, token_digest
from .db import connect, initialize
from .planning import budget_report, lock_finances, notify_budget_crossing, notify_goal_crossing, parse_month
from .transactions import dashboard_totals, list_operations, parse_money, suggest_category


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


ROOT = Path(__file__).parent
app = FastAPI(title="Анализатор финансов", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")
templates.env.filters["money"] = lambda value: f"{value:,.2f}".replace(",", " ").replace(".", ",")
chart_scripts = [
    f"/static/{name}?v={sha256((ROOT / 'static' / name).read_bytes()).hexdigest()[:16]}"
    for name in ("chart.umd.js", "analytics.js")
]


def page(request, template, status=200, **context):
    return templates.TemplateResponse(request=request, name=template, context=context, status_code=status)


def redirect(path):
    return RedirectResponse(path, status_code=303)


@app.middleware("http")
async def verify_form_origin(request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        expected = f"{request.url.scheme}://{request.url.netloc}"
        if (origin and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
            return PlainTextResponse("Недопустимый источник запроса.", status_code=403)
    return await call_next(request)


@app.get("/login")
@app.get("/register")
def auth_form(request: Request):
    return page(request, "auth.html", register=request.url.path == "/register")


@app.post("/login")
@app.post("/register")
def authenticate(request: Request, email: str = Form(), password: str = Form(), initial: str = Form("0")):
    register = request.url.path == "/register"
    email = email.strip().lower()
    error = None
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
        error = "Введите корректный email."
    elif not 8 <= len(password) <= 128:
        error = "Введите пароль длиной от 8 до 128 символов."
    if not error:
        with connect() as db:
            if register:
                try:
                    balance = parse_money(initial or "0")
                except ValueError as exc:
                    return page(request, "auth.html", 422, register=True, email=email, error=str(exc))
                user = db.execute(
                    """INSERT INTO users(email, password_hash, initial_balance) VALUES (%s, %s, %s)
                       ON CONFLICT (email) DO NOTHING RETURNING id""",
                    (email, password_hash(password), balance),
                ).fetchone()
                if not user:
                    error = "Этот email уже зарегистрирован."
            else:
                user = db.execute("SELECT id, password_hash FROM users WHERE email = %s", (email,)).fetchone()
                if not user or not password_matches(password, user["password_hash"]):
                    error = "Неверный email или пароль."
            if not error:
                token = secrets.token_urlsafe(32)
                previous = request.cookies.get("finance_session")
                if previous:
                    db.execute("DELETE FROM sessions WHERE digest = %s", (token_digest(previous),))
                db.execute(
                    "INSERT INTO sessions VALUES (%s, %s, now() + interval '1 day')",
                    (token_digest(token), user["id"]),
                )
                response = redirect("/")
                response.set_cookie("finance_session", token, max_age=86400, httponly=True,
                                    samesite="strict", secure=os.getenv("SECURE_COOKIE") == "1")
                return response
    return page(request, "auth.html", 422, register=register, email=email, initial=initial, error=error)


@app.post("/logout")
def logout(request: Request):
    token = request.cookies.get("finance_session")
    if token:
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE digest = %s", (token_digest(token),))
    response = redirect("/login")
    response.delete_cookie("finance_session")
    return response


@app.get("/")
def dashboard(request: Request):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        totals = dashboard_totals(db, user["id"], date.today())
        return page(request, "dashboard.html", user=user, monthly=totals["monthly"],
                    balance=user["initial_balance"] + totals["net"], rows=list_operations(db, user["id"], 5))


@app.get("/transactions")
def operations(request: Request, offset: int = Query(0, ge=0, le=2_147_483_600, multiple_of=100)):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        rows = list_operations(db, user["id"], 101, offset)
        return page(request, "transactions.html", user=user, rows=rows[:100], today=date.today(),
                    offset=offset, has_next=len(rows) > 100)


def get_operation(db, operation_id, user_id):
    row = db.execute("SELECT * FROM transactions WHERE id = %s AND user_id = %s",
                     (operation_id, user_id)).fetchone()
    if not row:
        raise HTTPException(404, "Операция не найдена")
    return row


def categories(db, user_id):
    return db.execute(
        "SELECT id, name FROM categories WHERE owner_id IS NULL OR owner_id = %s ORDER BY name",
        (user_id,),
    ).fetchall()


@app.get("/transactions/{operation_id}/edit")
def edit(request: Request, operation_id: int):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        row = get_operation(db, operation_id, user["id"])
        return page(request, "edit.html", user=user, row=row, categories=categories(db, user["id"]))


@app.post("/transactions")
@app.post("/transactions/{operation_id:int}/edit")
def save_operation(request: Request, kind: str = Form(), amount: str = Form(),
                   operation_date: str = Form(), description: str = Form(),
                   category_id: int | None = Form(None)):
    operation_id = request.path_params.get("operation_id")
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        user_id = user["id"]
        lock_finances(db, user_id)
        description = description.strip()
        if operation_id is not None:
            get_operation(db, operation_id, user_id)
        row = dict(id=operation_id, kind=kind, amount=amount, operation_date=operation_date,
                   description=description, category_id=category_id)
        try:
            if kind not in ("income", "expense") or not 1 <= len(description) <= 200:
                raise ValueError("Выберите тип и введите описание длиной до 200 символов.")
            value = parse_money(amount, positive=True)
            try:
                day = date.fromisoformat(operation_date)
            except ValueError:
                raise ValueError("Укажите действительную дату операции.") from None
            if day > date.today():
                raise ValueError("Дата операции не может быть в будущем.")
            available = categories(db, user_id)
            if operation_id is not None and category_id is not None:
                if category_id not in {category["id"] for category in available}:
                    raise ValueError("Выберите категорию из справочника.")
            else:
                name = suggest_category(kind, description)
                category_id = next(category["id"] for category in available if category["name"] == name)
        except ValueError as exc:
            if operation_id is None:
                return page(request, "transactions.html", 422, user=user, row=row, error=str(exc),
                            rows=list_operations(db, user_id, 100), today=date.today())
            return page(request, "edit.html", 422, user=user, row=row, error=str(exc),
                        categories=categories(db, user_id))
        fields = (kind, value, day, description, category_id)
        month = day.replace(day=1)
        if kind == "expense":
            previous_budget = budget_report(db, user_id, month, category_id)
        if operation_id is None:
            db.execute(
                """INSERT INTO transactions(kind, amount, operation_date, description, category_id, user_id)
                   VALUES (%s, %s, %s, %s, %s, %s)""", (*fields, user_id),
            )
        else:
            db.execute(
                """UPDATE transactions SET kind = %s, amount = %s, operation_date = %s,
                   description = %s, category_id = %s WHERE id = %s AND user_id = %s""",
                (*fields, operation_id, user_id),
            )
        if kind == "expense" and previous_budget:
            notify_budget_crossing(db, user_id, month, previous_budget,
                                   budget_report(db, user_id, month, category_id))
        return redirect("/transactions")


@app.post("/transactions/{operation_id}/delete")
def delete(request: Request, operation_id: int):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        lock_finances(db, user["id"])
        deleted = db.execute("DELETE FROM transactions WHERE id = %s AND user_id = %s",
                             (operation_id, user["id"])).rowcount
        if not deleted:
            raise HTTPException(404, "Операция не найдена")
        return redirect("/transactions")


@app.get("/budgets")
def budgets(request: Request, month: str = ""):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        month = month or date.today().strftime("%Y-%m")
        available = categories(db, user["id"])
        try:
            first = parse_month(month)
        except ValueError as exc:
            return page(request, "budgets.html", 422, user=user, month=month,
                        categories=available, error=str(exc))
        return page(request, "budgets.html", user=user, month=month,
                    categories=available, rows=budget_report(db, user["id"], first))


@app.post("/budgets")
def save_budget(request: Request, month: str = Form(), category_id: int = Form(), amount: str = Form()):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        user_id = user["id"]
        available = categories(db, user_id)
        first = None
        try:
            first = parse_month(month)
            limit = parse_money(amount, positive=True)
            if category_id not in {category["id"] for category in available}:
                raise ValueError("Выберите категорию из справочника.")
        except ValueError as exc:
            return page(request, "budgets.html", 422, user=user, month=month, amount=amount,
                        category_id=category_id, categories=available, error=str(exc),
                        rows=budget_report(db, user_id, first) if first else [])
        lock_finances(db, user_id)
        before = budget_report(db, user_id, first, category_id)
        db.execute(
            """INSERT INTO budgets(user_id, category_id, month, amount) VALUES (%s, %s, %s, %s)
               ON CONFLICT (user_id, month, category_id) DO UPDATE SET amount = EXCLUDED.amount""",
            (user_id, category_id, first, limit),
        )
        notify_budget_crossing(db, user_id, first, before, budget_report(db, user_id, first, category_id))
        return redirect(f"/budgets?month={first.isoformat()[:7]}")


@app.get("/goals")
def goals(request: Request):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        rows = db.execute("SELECT * FROM goals WHERE user_id = %s ORDER BY deadline, id",
                          (user["id"],)).fetchall()
        return page(request, "goals.html", user=user, rows=rows)


def get_goal(db, user_id, goal_id, *, lock=False):
    query = "SELECT * FROM goals WHERE user_id = %s AND id = %s"
    goal = db.execute(query + (" FOR UPDATE" if lock else ""), (user_id, goal_id)).fetchone()
    if not goal:
        raise HTTPException(404, "Цель не найдена")
    return goal


@app.get("/goals/new")
@app.get("/goals/{goal_id:int}/edit")
def goal_form(request: Request):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        goal_id = request.path_params.get("goal_id")
        goal = get_goal(db, user["id"], goal_id) if goal_id is not None else {"deadline": date.today()}
        return page(request, "goal_form.html", user=user, goal=goal)


@app.post("/goals/new")
@app.post("/goals/{goal_id:int}/edit")
def save_goal(request: Request, title: str = Form(), target: str = Form(), deadline: str = Form()):
    goal_id = request.path_params.get("goal_id")
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        user_id = user["id"]
        title = title.strip()
        goal = get_goal(db, user_id, goal_id, lock=True) if goal_id is not None else None
        try:
            if not 1 <= len(title) <= 100:
                raise ValueError("Введите название длиной от 1 до 100 символов.")
            value = parse_money(target, positive=True)
            try:
                due_date = date.fromisoformat(deadline)
            except ValueError:
                raise ValueError("Укажите корректную дату окончания.") from None
        except ValueError as exc:
            return page(request, "goal_form.html", 422, user=user, error=str(exc),
                        goal=dict(id=goal_id, title=title, target=target, deadline=deadline))
        if goal is None:
            db.execute("INSERT INTO goals(user_id, title, target, deadline) VALUES (%s, %s, %s, %s)",
                       (user_id, title, value, due_date))
        else:
            db.execute("UPDATE goals SET title = %s, target = %s, deadline = %s WHERE id = %s AND user_id = %s",
                       (title, value, due_date, goal_id, user_id))
            notify_goal_crossing(db, user_id, goal, goal["saved"], value, title)
        return redirect("/goals")


@app.post("/goals/{goal_id:int}/deposit")
def add_to_goal(request: Request, goal_id: int, amount: str = Form()):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        user_id = user["id"]
        goal = get_goal(db, user_id, goal_id, lock=True)
        try:
            saved = goal["saved"] + parse_money(amount, positive=True)
            parse_money(str(saved), positive=True)
        except ValueError as exc:
            rows = db.execute("SELECT * FROM goals WHERE user_id = %s ORDER BY deadline, id",
                              (user_id,)).fetchall()
            return page(request, "goals.html", 422, user=user, rows=rows, error=str(exc))
        db.execute("UPDATE goals SET saved = %s WHERE user_id = %s AND id = %s", (saved, user_id, goal_id))
        notify_goal_crossing(db, user_id, goal, saved, goal["target"], goal["title"])
        return redirect("/goals")


@app.post("/goals/{goal_id:int}/delete")
def delete_goal(request: Request, goal_id: int):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        result = db.execute("DELETE FROM goals WHERE id = %s AND user_id = %s", (goal_id, user["id"]))
        if not result.rowcount:
            raise HTTPException(404, "Цель не найдена")
        return redirect("/goals")


@app.get("/notifications")
def notifications(request: Request):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        rows = db.execute("SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC",
                          (user["id"],)).fetchall()
        return page(request, "notifications.html", user=user, rows=rows)


@app.post("/notifications/{notification_id:int}/read")
def read_notification(request: Request, notification_id: int):
    with connect() as db:
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        result = db.execute(
            "UPDATE notifications SET read_at = COALESCE(read_at, now()) WHERE user_id = %s AND id = %s",
            (user["id"], notification_id),
        )
        if not result.rowcount:
            raise HTTPException(404, "Уведомление не найдено")
        return redirect("/notifications")


def parse_period(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError
    return first, last


@app.get("/analytics")
def analytics(request: Request, start: str = "", end: str = "",
              compare_start: str = "", compare_end: str = ""):
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        user = current_user(db, request)
        if not user:
            return redirect("/login")
        today = date.today()
        start = start or today.replace(day=1).isoformat()
        end = end or today.isoformat()
        dates = dict(start=start, end=end, compare_start=compare_start, compare_end=compare_end)
        try:
            first, last = parse_period(start, end)
            comparison = parse_period(compare_start, compare_end) if compare_start or compare_end else None
        except ValueError:
            return page(request, "analytics.html", 422, user=user, **dates,
                        error="Укажите обе даты для каждого выбранного периода. Начало должно быть не позже конца.")
        rows = expense_report(db, user["id"], first, last)
        total = sum(row["total"] for row in rows)
        interval = "day" if (last - first).days < 62 else "month"
        timeline = expense_timeline(db, user["id"], first, last, interval)
        period_format = "%d.%m.%Y" if interval == "day" else "%m.%Y"
        timeline_data = [{"label": row["period"].strftime(period_format), "amount": float(row["total"])}
                         for row in timeline]
        comparison_total = change = change_percent = None
        if comparison:
            comparison_rows = expense_report(db, user["id"], *comparison)
            comparison_total = sum(row["total"] for row in comparison_rows)
            change = total - comparison_total
            if comparison_total:
                change_percent = change * 100 / comparison_total
        chart_data = [{"category": row["category"], "amount": float(row["total"])} for row in rows]
        return page(request, "analytics.html", user=user, **dates, rows=rows, total=total,
                    chart_data=chart_data, chart_scripts=chart_scripts, timeline_data=timeline_data,
                    timeline=timeline, period_format=period_format, interval=interval,
                    comparison_total=comparison_total, change=change, change_percent=change_percent)
