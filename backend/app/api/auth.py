"""Login, logout and the signed-in user's own profile."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, get_login_throttle, session_token
from app.auth.passwords import hash_password, needs_rehash, verify_password
from app.auth.sessions import create_session, purge_stale_sessions, revoke_all_sessions, revoke_session
from app.auth.throttle import LoginThrottle
from app.config import get_settings
from app.db import get_db
from app.models import User
from app.schemas import LoginIn, PasswordChange, ProfileUpdate, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

INVALID_LOGIN = "Incorrect email or password."


def _set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name,
        token,
        max_age=s.session_ttl_hours * 3600,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/api",
    )


def _clear_session_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/api", httponly=True, secure=s.cookie_secure, samesite="lax")


@router.post("/login", response_model=UserOut)
def login(
    body: LoginIn,
    response: Response,
    db: Session = Depends(get_db),
    throttle: LoginThrottle = Depends(get_login_throttle),
):
    wait = throttle.retry_after(body.email)
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Too many failed sign-in attempts. Try again in {max(1, wait // 60)} minute(s).",
            headers={"Retry-After": str(wait)},
        )

    user = db.scalar(select(User).where(User.email == body.email))
    # verify_password runs even for unknown emails so timing doesn't reveal accounts.
    if not verify_password(user.password_hash if user else None, body.password) or user is None:
        throttle.record_failure(body.email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_LOGIN)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has been deactivated. Contact an administrator.")

    throttle.reset(body.email)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    purge_stale_sessions(db)
    token = create_session(db, user)
    db.commit()
    _set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    revoke_session(db, session_token(request))
    db.commit()
    _clear_session_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.full_name = body.full_name
    db.commit()
    return user


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordChange,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    # Sign out every other device; keep this one signed in.
    revoke_all_sessions(db, user.id, except_token=session_token(request))
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
