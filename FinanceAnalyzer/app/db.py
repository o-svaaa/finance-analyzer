import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

CATEGORY_RULES = {
    "Продукты": ("продукт", "супермаркет", "пятёрочка", "магнит"),
    "Транспорт": ("метро", "такси", "автобус", "бензин"),
    "Кафе и рестораны": ("кафе", "кофе", "ресторан", "пицца"),
    "Жильё и ЖКХ": ("аренда", "жкх", "квартплата"),
    "Здоровье": ("аптека", "лекарство", "врач"),
    "Одежда": ("одежда", "куртка", "обувь"),
    "Связь": ("интернет", "связь"),
    "Образование": ("курс", "учебник", "обучение"),
    "Развлечения": ("кино", "концерт", "театр"),
    "Доходы": ("зарплата", "стипендия", "премия"),
    "Прочее": (),
}


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def initialize():
    with connect() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO categories(name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
                [(name,) for name in CATEGORY_RULES],
            )
