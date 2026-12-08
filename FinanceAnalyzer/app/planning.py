import re
from datetime import date


def lock_finances(db, user_id):
    # Compare before and after under the same per-account lock as the write.
    db.execute("SELECT id FROM users WHERE id = %s FOR NO KEY UPDATE", (user_id,)).fetchone()


def parse_month(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("Укажите месяц бюджета.")
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError:
        raise ValueError("Укажите корректный месяц бюджета.") from None


def budget_report(db, user_id, month, category_id=None):
    category_filter = "" if category_id is None else "AND b.category_id = %s"
    params = (user_id, month) if category_id is None else (user_id, month, category_id)
    return db.execute(
        f"""SELECT b.category_id, c.name, b.amount, COALESCE(SUM(t.amount), 0) AS spent
           FROM budgets b JOIN categories c ON b.category_id = c.id
           LEFT JOIN transactions t ON t.user_id = b.user_id AND t.category_id = b.category_id
                AND t.kind = 'expense' AND t.operation_date >= b.month
                AND t.operation_date < b.month + interval '1 month'
           WHERE b.user_id = %s AND b.month = %s {category_filter}
           GROUP BY b.category_id, c.name, b.amount ORDER BY c.name""",
        params,
    ).fetchall()


def budget_exceeded(rows):
    return bool(rows and rows[0]["spent"] > rows[0]["amount"])


def notify_budget_crossing(db, user_id, month, before, after):
    if budget_exceeded(after) and not budget_exceeded(before):
        name = after[0]["name"]
        notify(db, user_id, "budget", f"Превышен бюджет категории «{name}» за {month:%m.%Y}.")


def notify_goal_crossing(db, user_id, goal, saved, target, title):
    if goal["saved"] < goal["target"] and saved >= target:
        notify(db, user_id, "goal", f"Цель «{title}» достигнута.")


def notify(db, user_id, kind, message):
    db.execute("INSERT INTO notifications(user_id, kind, message) VALUES (%s, %s, %s)",
               (user_id, kind, message))
