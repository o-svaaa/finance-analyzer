from decimal import Decimal, InvalidOperation

from .db import CATEGORY_RULES


def parse_money(raw, *, positive=False):
    try:
        value = Decimal(raw.strip().replace(",", "."))
        if value.is_finite() and abs(value) <= Decimal("999999999999.99"):
            rounded = value.quantize(Decimal("0.01"))
            if rounded == value and (not positive or value > 0):
                return rounded
    except InvalidOperation:
        pass
    raise ValueError("Укажите допустимую сумму с точностью до копеек.")


def suggest_category(kind, description):
    normalized = description.casefold().replace("ё", "е")
    for name, keywords in CATEGORY_RULES.items():
        if (name == "Доходы") != (kind == "income"):
            continue
        if any(word.replace("ё", "е") in normalized for word in keywords):
            return name
    return "Прочее"


def list_operations(db, user_id, limit, offset=0):
    return db.execute(
        """SELECT t.*, c.name AS category FROM transactions t
           JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = %s ORDER BY t.operation_date DESC, t.id DESC LIMIT %s OFFSET %s""",
        (user_id, limit, offset),
    ).fetchall()


def dashboard_totals(db, user_id, today):
    return db.execute(
        """SELECT COALESCE(SUM(CASE WHEN kind = 'income' THEN amount ELSE -amount END), 0) AS net,
                  COALESCE(SUM(amount) FILTER (WHERE kind = 'expense'
                      AND operation_date BETWEEN %s AND %s), 0) AS monthly
           FROM transactions WHERE user_id = %s""",
        (today.replace(day=1), today, user_id),
    ).fetchone()
