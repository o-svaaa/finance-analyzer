from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .config import COOKIE_NAME
from .database import get_db
from .models import User
from .security import decode_token


class NotAuthenticated(Exception):
    """Пользователь не вошёл в систему (нет токена или он недействителен)."""


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    user_id = decode_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise NotAuthenticated()
    return user
