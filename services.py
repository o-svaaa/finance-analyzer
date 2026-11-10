from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .categorizer import match_category
from .models import Category, Transaction, User
from .seed_data import DEFAULT_CATEGORIES, FALLBACK_CATEGORY


def seed_categories(db: Session) -> None:
    """Создаёт предустановленные категории при первом запуске."""
    exists = db.scalar(select(func.count()).select_from(Category).where(Category.is_default.is_(True)))
    if exists:
        return
    for name, keywords in DEFAULT_CATEGORIES:
        db.add(Category(name=name, keywords=",".join(keywords), is_default=True))
    db.commit()


def accessible_categories(db: Session, user_id: int) -> list[Category]:
    """Предустановленные категории и собственные категории пользователя."""
    stmt = (
        select(Category)
        .where(or_(Category.is_default.is_(True), Category.owner_id == user_id))
        .order_by(Category.id)
    )
    return list(db.scalars(stmt).all())


def categorize(db: Session, description: str, user_id: int) -> Category:
    """Автоматическая категоризация: ищет ключевые слова в описании транзакции."""
    categories = accessible_categories(db, user_id)
    rules = [(c.name, c.keywords.split(",") if c.keywords else []) for c in categories]
    name = match_category(description, rules)
    by_name = {c.name: c for c in categories}
    return by_name.get(name) or by_name[FALLBACK_CATEGORY]


def calc_balance(user: User, transactions: list[Transaction]) -> Decimal:
    """Баланс = начальный баланс + доходы - расходы."""
    total = Decimal(user.start_balance or 0)
    for t in transactions:
        total += t.amount if t.type == "income" else -t.amount
    return total


def month_expenses(transactions: list[Transaction], today: date) -> Decimal:
    return sum(
        (t.amount for t in transactions
         if t.type == "expense" and t.date.year == today.year and t.date.month == today.month),
        Decimal("0"),
    )
