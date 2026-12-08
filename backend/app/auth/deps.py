"""FastAPI dependencies for authentication and role checks."""

from collections.abc import Callable
from functools import lru_cache

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.sessions import resolve_session
from app.auth.throttle import LoginThrottle
from app.config import get_settings
from app.db import get_db
from app.models import Role, User


@lru_cache
def get_login_throttle() -> LoginThrottle:
    s = get_settings()
    return LoginThrottle(s.login_max_failures, s.login_window_minutes * 60)


def session_token(request: Request) -> str | None:
    return request.cookies.get(get_settings().session_cookie_name)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = resolve_session(db, session_token(request))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in to continue.")
    return user


def require_roles(*roles: Role) -> Callable[..., User]:
    """Dependency factory: the current user must have one of ``roles``."""

    def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have permission to do that.")
        return user

    return _check


require_admin = require_roles(Role.ADMIN)
require_staff = require_roles(Role.ADMIN, Role.FACULTY)
