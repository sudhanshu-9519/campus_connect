"""Announcement rules: audience, visibility, timing.

Audience is a scope like documents, with one addition: no program at all
means *everyone* — only admins may post or manage those.

* view   – everyone-announcements: all signed-in users; otherwise auth.scope rules.
* manage – everyone-announcements: admins; otherwise auth.scope.can_manage.
* feed   – published, publish_at <= now, not expired, and viewable.
"""

from datetime import datetime

from sqlalchemy import Select, or_, select, true
from sqlalchemy.orm import Session, selectinload

from app.auth.scope import Scope, ScopeError, can_manage, can_view, manage_filter, validate_assignment_scope, view_filter
from app.models import Announcement, AnnouncementStatus, Role, User
from app.models.base import utcnow


class AnnouncementRuleError(ValueError):
    """Invalid data; message is safe to show."""


def audience(a: Announcement) -> Scope | None:
    return None if a.program_id is None else Scope(a.program_id, a.branch_id, a.semester_id)


def can_view_audience(user: User, scope: Scope | None) -> bool:
    return True if scope is None else can_view(user, scope)


def can_manage_audience(user: User, scope: Scope | None) -> bool:
    return user.role == Role.ADMIN if scope is None else can_manage(user, scope)


def state_of(a: Announcement, now: datetime | None = None) -> str:
    now = now or utcnow()
    if a.status == AnnouncementStatus.ARCHIVED:
        return "archived"
    if a.status == AnnouncementStatus.DRAFT:
        return "draft"
    if a.publish_at is not None and a.publish_at > now:
        return "scheduled"
    if a.expires_at is not None and a.expires_at <= now:
        return "expired"
    return "active"


def can_see(user: User, a: Announcement) -> bool:
    """Detail access: managers see every state; others only active announcements."""
    scope = audience(a)
    if can_manage_audience(user, scope):
        return True
    return state_of(a) == "active" and can_view_audience(user, scope)


def load_options():
    return (
        selectinload(Announcement.program),
        selectinload(Announcement.branch),
        selectinload(Announcement.semester),
        selectinload(Announcement.author),
        selectinload(Announcement.updated_by),
    )


def feed_query(user: User, now: datetime | None = None) -> Select:
    now = now or utcnow()
    return select(Announcement).where(
        Announcement.status == AnnouncementStatus.PUBLISHED,
        or_(Announcement.publish_at.is_(None), Announcement.publish_at <= now),
        or_(Announcement.expires_at.is_(None), Announcement.expires_at > now),
        or_(Announcement.program_id.is_(None), view_filter(user, Announcement)),
    )


def manage_query(user: User, state: str | None, now: datetime | None = None) -> Select:
    now = now or utcnow()
    # manage_filter never matches program_id IS NULL for faculty, so
    # everyone-announcements are admin-only here automatically.
    stmt = select(Announcement).where(true() if user.role == Role.ADMIN else manage_filter(user, Announcement))
    published = Announcement.status == AnnouncementStatus.PUBLISHED
    if state == "draft":
        stmt = stmt.where(Announcement.status == AnnouncementStatus.DRAFT)
    elif state == "archived":
        stmt = stmt.where(Announcement.status == AnnouncementStatus.ARCHIVED)
    elif state == "scheduled":
        stmt = stmt.where(published, Announcement.publish_at > now)
    elif state == "expired":
        stmt = stmt.where(published, Announcement.expires_at <= now)
    elif state == "active":
        stmt = stmt.where(
            published,
            or_(Announcement.publish_at.is_(None), Announcement.publish_at <= now),
            or_(Announcement.expires_at.is_(None), Announcement.expires_at > now),
        )
    return stmt


def resolve_audience(
    db: Session,
    program_id: int | None,
    branch_id: int | None,
    semester_id: int | None,
    *,
    existing: Scope | None = None,
) -> Scope | None:
    if program_id is None:
        if branch_id is not None or semester_id is not None:
            raise AnnouncementRuleError("Choose a program before choosing a branch or semester.")
        return None
    try:
        return validate_assignment_scope(db, program_id, branch_id, semester_id, existing=existing)
    except ScopeError as e:
        raise AnnouncementRuleError(str(e)) from e


def check_timing(status: AnnouncementStatus, publish_at: datetime | None, expires_at: datetime | None) -> None:
    if status == AnnouncementStatus.PUBLISHED and expires_at and expires_at <= utcnow():
        raise AnnouncementRuleError("That expiry time has already passed.")
    if publish_at and expires_at and expires_at <= publish_at:
        raise AnnouncementRuleError("The expiry time must be after the publish time.")
