import itertools

_counter = itertools.count(1)


def register(client, balance="0"):
    email = f"user{next(_counter)}@example.com"
    response = client.post(
        "/register",
        data={"email": email, "password": "secret123", "start_balance": balance},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return email


def add(client, description, amount="100", tx_type="expense", category_id="", date="2026-10-13"):
    return client.post(
        "/transactions/new",
        data={"type": tx_type, "amount": amount, "date": date, "description": description, "category_id": category_id},
        follow_redirects=False,
    )


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_pages_require_login(client):
    response = client.get("/transactions", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.get("/api/transactions").status_code == 401


def test_register_login_logout(client):
    email = register(client)
    assert client.get("/").status_code == 200
    client.post("/logout", follow_redirects=False)
    assert client.get("/", follow_redirects=False).status_code == 303
    ok = client.post("/login", data={"email": email, "password": "secret123"}, follow_redirects=False)
    assert ok.status_code == 303
    bad = client.post("/login", data={"email": email, "password": "wrong"}, follow_redirects=False)
    assert bad.status_code == 400


def test_register_validation(client):
    email = register(client)
    again = client.post("/register", data={"email": email, "password": "secret123"}, follow_redirects=False)
    assert again.status_code == 400
    short = client.post("/register", data={"email": "a@b.ru", "password": "123"}, follow_redirects=False)
    assert short.status_code == 400


def test_add_transaction_with_auto_category(client):
    register(client, balance="1000")
    assert add(client, "Такси домой", amount="250").status_code == 303
    rows = client.get("/api/transactions").json()
    assert len(rows) == 1
    assert rows[0]["category"] == "Транспорт"
    assert rows[0]["amount"] == "250.00"


def test_unknown_description_goes_to_other(client):
    register(client)
    add(client, "что-то непонятное")
    assert client.get("/api/transactions").json()[0]["category"] == "Прочее"


def test_validation_errors(client):
    register(client)
    assert add(client, "x", amount="abc").status_code == 400
    assert add(client, "x", amount="-5").status_code == 400
    assert add(client, "x", date="не дата").status_code == 400
    assert client.get("/api/transactions").json() == []


def test_edit_and_change_category(client):
    register(client)
    add(client, "кофе")
    tx = client.get("/api/transactions").json()[0]
    assert tx["category"] == "Кафе и рестораны"
    # ручная смена категории: id категории «Подарки» берём из формы
    page = client.get(f"/transactions/{tx['id']}/edit").text
    marker = 'value="'
    gifts_id = page.split(">Подарки<")[0].rsplit(marker, 1)[1].split('"')[0]
    response = client.post(
        f"/transactions/{tx['id']}/edit",
        data={"type": "expense", "amount": "300", "date": "2026-10-14", "description": "кофе", "category_id": gifts_id},
        follow_redirects=False,
    )
    assert response.status_code == 303
    changed = client.get("/api/transactions").json()[0]
    assert changed["category"] == "Подарки"
    assert changed["amount"] == "300.00"


def test_delete_transaction(client):
    register(client)
    add(client, "кофе")
    tx_id = client.get("/api/transactions").json()[0]["id"]
    assert client.post(f"/transactions/{tx_id}/delete", follow_redirects=False).status_code == 303
    assert client.get("/api/transactions").json() == []


def test_user_cannot_access_foreign_transaction(client, second_client):
    register(client)
    add(client, "кофе")
    tx_id = client.get("/api/transactions").json()[0]["id"]
    register(second_client)
    assert second_client.get("/api/transactions").json() == []
    assert second_client.get(f"/transactions/{tx_id}/edit").status_code == 404
    assert second_client.post(f"/transactions/{tx_id}/delete", follow_redirects=False).status_code == 404
