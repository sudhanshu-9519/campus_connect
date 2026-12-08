"""Read-only academic structure endpoints.

Requires a signed-in user (applied in app.main). The structure itself is not
sensitive and admins need all of it for user forms; per-user scoped filter
choices for the document library arrive in Milestone 3. Milestone 4 adds
admin editing.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Program, Subject
from app.schemas import ProgramOut, SubjectOut

router = APIRouter(prefix="/academics", tags=["academics"])


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db)):
    stmt = (
        select(Program)
        .options(selectinload(Program.branches), selectinload(Program.semesters))
        .order_by(Program.code)
    )
    return db.scalars(stmt).all()


@router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(
    program_id: int | None = None,
    branch_id: int | None = None,
    semester_id: int | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Subject).order_by(Subject.code)
    if program_id is not None:
        stmt = stmt.where(Subject.program_id == program_id)
    if branch_id is not None:
        # Include common subjects (no branch) alongside branch-specific ones.
        stmt = stmt.where((Subject.branch_id == branch_id) | (Subject.branch_id.is_(None)))
    if semester_id is not None:
        stmt = stmt.where(Subject.semester_id == semester_id)
    return db.scalars(stmt).all()
