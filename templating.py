from decimal import Decimal

from fastapi.templating import Jinja2Templates

from .config import BASE_DIR

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def money(value) -> str:
    if value is None:
        value = Decimal("0")
    return f"{value:,.2f}".replace(",", " ")


templates.env.filters["money"] = money
