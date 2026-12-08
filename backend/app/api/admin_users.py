"""Admin-only user management."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.deps import require_admin
from app.auth.passwords import hash_password
from app.auth.sessions import revoke_all_sessions
from app.db import get_db
from app.models import Role, User
from app.schemas import AdminUserCreate, AdminUserUpdate, UserListOut, UserOut
from app.services.documents import escape_like
from app.services.users import UserRuleError, apply_role_and_scope, create_user, email_taken

router = APIRouter(prefix="/admin/users", tags=["admin"])


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    return user


@router.get("", response_model=UserListOut)
def list_users(
    q: str | None = Query(default=None, max_length=100),
    role: Role | None = None,
    active: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(User)
    if q:
        # Escape % and _ so they're matched literally, not as wildcards.
        like = f"%{escape_like(q.strip().lower())}%"
        stmt = stmt.where(or_(func.lower(User.full_name).like(like, escape="\\"), User.email.like(like, escape="\\")))
    if role is not None:
        stmt = stmt.where(User.role == role)
    if active is not None:
        stmt = stmt.where(User.is_active.is_(active))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(User.role, User.full_name).limit(limit).offset(offset)).all()
    return UserListOut(items=items, total=total or 0)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create(body: AdminUserCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    try:
        user = create_user(db, **body.model_dump(exclude={"assignments"}), assignments=body.assignments)
    except UserRuleError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    db.commit()
    return user


@router.get("/{user_id}", response_model=UserOut)
def get(user_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _get_user_or_404(db, user_id)


@router.patch("/{user_id}", response_model=UserOut)
def update(user_id: int, body: AdminUserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = _get_user_or_404(db, user_id)
    sent = body.model_fields_set

    if user.id == admin.id:
        # Prevent an admin from locking themselves (and possibly everyone) out.
        if "role" in sent and body.role != Role.ADMIN:
            raise HTTPException(status.HTTP_409_CONFLICT, "You can't remove your own admin role.")
        if "is_active" in sent and body.is_active is False:
            raise HTTPException(status.HTTP_409_CONFLICT, "You can't deactivate your own account.")

    revoke = False
    try:
        if "full_name" in sent and body.full_name is not None:
            user.full_name = body.full_name
        if "email" in sent and body.email is not None:
            if email_taken(db, body.email, exclude_id=user.id):
                raise UserRuleError("A user with that email already exists.")
            user.email = body.email
        if "password" in sent and body.password is not None:
            user.password_hash = hash_password(body.password)
            revoke = True
        if "is_active" in sent and body.is_active is not None:
            revoke = revoke or (user.is_active and not body.is_active)
            user.is_active = body.is_active

        scope_fields = {"role", "program_id", "branch_id", "semester_id", "assignments"}
        if sent & scope_fields:
            new_role = body.role if "role" in sent and body.role is not None else user.role
            role_changed = new_role != user.role

            def pick(field: str):
                if field in sent:
                    return getattr(body, field)
                # Keep the student's current scope unless the role is changing away from student.
                return getattr(user, field) if new_role == Role.STUDENT and not role_changed else None

            apply_role_and_scope(
                db,
                user,
                role=new_role,
                program_id=pick("program_id"),
                branch_id=pick("branch_id"),
                semester_id=pick("semester_id"),
                assignments=body.assignments if "assignments" in sent else ([] if role_changed else None),
            )
            revoke = revoke or role_changed
    except UserRuleError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e

    if revoke:
        # Role change, deactivation or password reset: force a fresh sign-in.
        revoke_all_sessions(db, user.id)
    db.commit()
    db.refresh(user)
    return user
