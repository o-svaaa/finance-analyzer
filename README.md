# Умный анализатор финансов

## Основная функциональность · недели 6–10

[Рабочая версия, инструкция запуска и сценарий защиты](FinanceAnalyzer/README.md). Для демонстрации используется каталог `FinanceAnalyzer`. Ниже описана ранняя версия проекта.


Веб-приложение для учёта личных финансов: транзакции с автоматической категоризацией, бюджеты, финансовые цели, аналитика и уведомления. Проект по дисциплине «Технологии создания и поддержки ПО».

## Стек

Python 3.12, FastAPI, SQLAlchemy 2.0, шаблоны Jinja2, PostgreSQL (по умолчанию для разработки используется SQLite).

## Быстрый запуск

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux / macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Откройте http://127.0.0.1:8000 — приложение предложит войти или зарегистрироваться. Таблицы и предустановленные категории создаются автоматически при первом запуске. По умолчанию данные хранятся в файле `finance.db`.

### Запуск с PostgreSQL (необязательно)

```bash
docker compose up -d
# Windows (PowerShell):
$env:DATABASE_URL="postgresql+psycopg2://finance:finance@localhost:5432/finance"
# Linux / macOS:
export DATABASE_URL="postgresql+psycopg2://finance:finance@localhost:5432/finance"
uvicorn app.main:app --reload
```

## Тесты

```bash
pytest
```

## Что реализовано

- регистрация, вход и выход; пароли хранятся хэшем, вход по токену в cookie;
- защита страниц: без входа — переход на страницу входа, для `/api/...` — ответ 401;
- транзакции: добавление, список, редактирование, удаление, смена категории;
- автоматическая категоризация по ключевым словам в описании (иначе «Прочее»), 13 предустановленных категорий;
- главная страница: баланс, расходы за текущий месяц, последние транзакции;
- модели Budget, Goal, Notification подготовлены (логика — в следующих задачах).

## Структура

```
app/
  main.py          запуск приложения, создание таблиц, обработка «не вошёл»
  config.py        настройки (БД, секретный ключ)
  database.py      подключение к БД и сессии
  models.py        сущности: User, Category, Transaction, Budget, Goal, Notification
  security.py      хэш паролей и токены
  categorizer.py   поиск категории по ключевым словам
  seed_data.py     предустановленные категории
  services.py      работа с категориями, расчёт баланса
  deps.py          определение текущего пользователя
  routers/         маршруты: auth, transactions, pages
  templates/       HTML-шаблоны
  static/          стили
tests/             автотесты
docs/              ТЗ, UML, декомпозиция
```

## Документация

- [Состояние проекта](project-status.md)
- ТЗ, UML-диаграммы и декомпозиция на задачи — в папке `docs/`
