import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# По умолчанию — локальный файл SQLite; для PostgreSQL задайте DATABASE_URL.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./finance.db")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "24"))
COOKIE_NAME = "access_token"
