from datetime import date
from decimal import Decimal

import pytest

from app.planning import parse_month
from app.transactions import parse_money, suggest_category


@pytest.mark.parametrize(("raw", "amount"), [(" 1250,50 ", "1250.50"), ("0", "0.00"), ("-100", "-100.00")])
def test_money_accepts_decimal_amounts(raw, amount):
    assert parse_money(raw) == Decimal(amount)


@pytest.mark.parametrize("raw", ["0", "-1", "1.001", "NaN", "Infinity", "1000000000000", "ABC"])
def test_money_rejects_invalid_positive_amounts(raw):
    with pytest.raises(ValueError):
        parse_money(raw, positive=True)


@pytest.mark.parametrize(("kind", "description", "category"), [
    ("expense", "ПЯТЕРОЧКА у дома", "Продукты"),
    ("expense", "такси", "Транспорт"),
    ("income", "Стипендия", "Доходы"),
    ("income", "Метро", "Прочее"),
    ("expense", "Нет совпадения", "Прочее"),
])
def test_category_recognition(kind, description, category):
    assert suggest_category(kind, description) == category


def test_parse_month_returns_first_day():
    assert parse_month("2026-02") == date(2026, 2, 1)


@pytest.mark.parametrize("raw", ["2026-2", "2026-02-01", "2026-13"])
def test_parse_month_rejects_invalid_months(raw):
    with pytest.raises(ValueError):
        parse_month(raw)
