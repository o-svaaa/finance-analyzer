from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401  (регистрирует таблицы в Base.metadata)
from .config import BASE_DIR
from .database import Base, SessionLocal, engine
from .deps import NotAuthenticated
from .routers import auth, pages, transactions
from .services import seed_categories


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Создаём таблицы и предустановленные категории при запуске.
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_categories(db)
    yield


app = FastAPI(title="Умный анализатор финансов", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.exception_handler(NotAuthenticated)
async def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    # Для API — ответ 401, для страниц — переход на вход.
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": "Not authenticated"}, status_code=401)
    return RedirectResponse("/login", status_code=303)


app.include_router(pages.router)
app.include_router(auth.router)
app.include_router(transactions.router)
