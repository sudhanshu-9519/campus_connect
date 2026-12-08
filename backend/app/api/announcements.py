"""Announcement feed and publishing.

Authorization per route:
* feed (GET "")          – feed_query: active + viewable only
* manage list            – staff; manage_query (admins: all, faculty: their scope)
* detail                 – can_see (404 otherwise)
* create                 – staff, and can_manage_audience on the target
* update                 – can_manage_audience on current *and* new audience
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin, require_staff
from app.db import get_db
from app.models import Announcement, AnnouncementStatus, User
from app.models.base import utcnow
from app.schemas import AnnouncementCreate, AnnouncementListOut, AnnouncementOut, AnnouncementUpdate
from app.services.announcements import (
    AnnouncementRuleError,
    audience,
    can_manage_audience,
    can_see,
    check_timing,
    feed_query,
    load_options,
    manage_query,
    resolve_audience,
    state_of,
)

router = APIRouter(prefix="/announcements", tags=["announcements"])

NOT_FOUND = "Announcement not found."
NO_MANAGE = "You can only post announcements for the programs you teach."


def _out(a: Announcement, user: User) -> AnnouncementOut:
    out = AnnouncementOut.model_validate(a)
    out.state = state_of(a)
    out.can_manage = can_manage_audience(user, audience(a))
    return out


def _get(db: Session, ann_id: int, user: User) -> Announcement:
    a = db.scalar(select(Announcement).where(Announcement.id == ann_id).options(*load_options()))
    if a is None or not can_see(user, a):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return a


def _page(db: Session, stmt, order, limit: int, offset: int, user: User) -> AnnouncementListOut:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.options(*load_options()).order_by(*order).limit(limit).offset(offset)).all()
    return AnnouncementListOut(items=[_out(a, user) for a in items], total=total, limit=limit, offset=offset)


def _422(e: Exception) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))


@router.get("", response_model=AnnouncementListOut)
def feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (func.coalesce(Announcement.publish_at, Announcement.created_at).desc(), Announcement.id.desc())
    return _page(db, feed_query(user), order, limit, offset, user)


@router.get("/manage", response_model=AnnouncementListOut)
def manage_list(
    state: Literal["all", "active", "scheduled", "draft", "expired", "archived"] = "all",
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    order = (Announcement.updated_at.desc(), Announcement.id.desc())
    return _page(db, manage_query(user, None if state == "all" else state), order, limit, offset, user)


@router.get("/{ann_id}", response_model=AnnouncementOut)
def get_announcement(ann_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _out(_get(db, ann_id, user), user)


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def create(body: AnnouncementCreate, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    try:
        scope = resolve_audience(db, body.program_id, body.branch_id, body.semester_id)
    except AnnouncementRuleError as e:
        raise _422(e) from None
    if not can_manage_audience(user, scope):
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_MANAGE)

    ann_status = AnnouncementStatus(body.status)
    publish_at = body.publish_at
    if ann_status == AnnouncementStatus.PUBLISHED and publish_at is None:
        publish_at = utcnow()
    try:
        check_timing(ann_status, publish_at, body.expires_at)
    except AnnouncementRuleError as e:
        raise _422(e) from None

    a = Announcement(
        title=body.title,
        body=body.body,
        program_id=body.program_id,
        branch_id=body.branch_id,
        semester_id=body.semester_id,
        status=ann_status,
        publish_at=publish_at,
        expires_at=body.expires_at,
        author_id=user.id,
    )
    db.add(a)
    db.commit()
    return _out(_get(db, a.id, user), user)


@router.patch("/{ann_id}", response_model=AnnouncementOut)
def update(ann_id: int, body: AnnouncementUpdate, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    a = _get(db, ann_id, user)
    if not can_manage_audience(user, audience(a)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_MANAGE)
    sent = body.model_fields_set

    for field in ("title", "body", "status"):
        if field in sent and getattr(body, field) is None:
            raise _422(ValueError(f"{field.capitalize()} can't be empty."))

    if sent & {"program_id", "branch_id", "semester_id"}:
        pick = lambda f: getattr(body, f) if f in sent else getattr(a, f)  # noqa: E731
        try:
            scope = resolve_audience(db, pick("program_id"), pick("branch_id"), pick("semester_id"), existing=audience(a))
        except AnnouncementRuleError as e:
            raise _422(e) from None
        if not can_manage_audience(user, scope):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't move an announcement outside your scope.")
        a.program_id, a.branch_id, a.semester_id = pick("program_id"), pick("branch_id"), pick("semester_id")

    if "title" in sent:
        a.title = body.title
    if "body" in sent:
        a.body = body.body
    if "publish_at" in sent:
        a.publish_at = body.publish_at
    if "expires_at" in sent:
        a.expires_at = body.expires_at
    if "status" in sent:
        a.status = body.status
    if a.status == AnnouncementStatus.PUBLISHED and a.publish_at is None:
        a.publish_at = utcnow()

    try:
        # Archiving is always allowed; otherwise the times must make sense.
        if a.status != AnnouncementStatus.ARCHIVED and sent & {"publish_at", "expires_at", "status"}:
            check_timing(a.status, a.publish_at, a.expires_at)
    except AnnouncementRuleError as e:
        db.rollback()
        raise _422(e) from None

    a.updated_by_id = user.id
    a.updated_at = utcnow()
    db.commit()
    db.expire_all()
    return _out(_get(db, a.id, user), user)


@router.delete("/{ann_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_permanently(ann_id: int, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Admins may permanently remove an announcement once it has been archived."""
    a = _get(db, ann_id, user)
    if a.status != AnnouncementStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Archive the announcement before deleting it permanently.")
    db.delete(a)
    db.commit()
