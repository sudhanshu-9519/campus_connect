"""Server-validated sessions.

The browser holds a random 256-bit token in an HttpOnly cookie. The database
stores only its SHA-256 hash, so every request is checked against the server
and a session can be revoked instantly (logout, deactivation, password change).
"""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User, UserSession
from app.models.base import utcnow


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=_hash_token(token),
            expires_at=utcnow() + timedelta(hours=get_settings().session_ttl_hours),
        )
    )
    db.flush()
    return token


def resolve_session(db: Session, token: str | None) -> User | None:
    """Return the active user for a token, or None if invalid/expired/revoked."""
    if not token or len(token) > 200:
        return None
    stmt = (
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == _hash_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > utcnow(),
            User.is_active.is_(True),
        )
    )
    return db.scalar(stmt)


def revoke_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(
            update(UserSession)
            .where(UserSession.token_hash == _hash_token(token), UserSession.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )


def purge_stale_sessions(db: Session) -> int:
    """Delete sessions that can never be used again (expired or revoked).

    Called on every sign-in, so the table stays small without a background job.
    Returns the number of rows removed.
    """
    result = db.execute(
        delete(UserSession).where(or_(UserSession.expires_at <= utcnow(), UserSession.revoked_at.is_not(None)))
    )
    return result.rowcount or 0


def revoke_all_sessions(db: Session, user_id: int, *, except_token: str | None = None) -> None:
    stmt = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_token:
        stmt = stmt.where(UserSession.token_hash != _hash_token(except_token))
    db.execute(stmt.values(revoked_at=utcnow()))
