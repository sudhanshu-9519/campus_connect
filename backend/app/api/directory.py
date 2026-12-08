"""Faculty directory.

* GET  /directory/faculty[/{id}], /directory/departments – any signed-in user
* GET/PUT /directory/me                                 – faculty, their own profile
* GET/PUT /admin/directory/{id}                         – admins, any faculty profile
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin, require_roles
from app.db import get_db
from app.models import FacultyProfile, Role, User
from app.schemas import DirectoryListOut, DirectoryProfileIn, DirectoryProfileOut, FacultyCardOut
from app.services import directory as svc

router = APIRouter(prefix="/directory", tags=["directory"])
admin_router = APIRouter(prefix="/admin/directory", tags=["admin"], dependencies=[Depends(require_admin)])

require_faculty = require_roles(Role.FACULTY)
NOT_FOUND = "Faculty member not found."


@router.get("/faculty", response_model=DirectoryListOut)
def list_faculty(
    q: str | None = Query(default=None, max_length=100),
    program_id: int | None = None,
    branch_id: int | None = None,
    department: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = svc.apply_filters(svc.faculty_query(), q=q, program_id=program_id, branch_id=branch_id, department=department)
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(User.id).order_by(None).subquery())) or 0
    rows = db.execute(stmt.order_by(func.lower(User.full_name), User.id).limit(limit).offset(offset)).all()
    return DirectoryListOut(items=[svc.card(u, p) for u, p in rows], total=total, limit=limit, offset=offset)


@router.get("/departments", response_model=list[str])
def list_departments(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.departments(db)


@router.get("/faculty/{user_id}", response_model=FacultyCardOut)
def get_faculty(user_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    found = svc.get_faculty(db, user_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return svc.card(*found)


@router.get("/me", response_model=DirectoryProfileOut)
def my_profile(user: User = Depends(require_faculty), db: Session = Depends(get_db)):
    return svc.profile_out(user, db.get(FacultyProfile, user.id))


@router.put("/me", response_model=DirectoryProfileOut)
def update_my_profile(body: DirectoryProfileIn, user: User = Depends(require_faculty), db: Session = Depends(get_db)):
    profile = svc.save_profile(db, user, body)
    db.commit()
    return svc.profile_out(user, profile)


def _faculty_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.role != Role.FACULTY:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return user


@admin_router.get("/{user_id}", response_model=DirectoryProfileOut)
def admin_get_profile(user_id: int, db: Session = Depends(get_db)):
    user = _faculty_user(db, user_id)
    return svc.profile_out(user, db.get(FacultyProfile, user.id))


@admin_router.put("/{user_id}", response_model=DirectoryProfileOut)
def admin_update_profile(user_id: int, body: DirectoryProfileIn, db: Session = Depends(get_db)):
    user = _faculty_user(db, user_id)
    profile = svc.save_profile(db, user, body)
    db.commit()
    return svc.profile_out(user, profile)
