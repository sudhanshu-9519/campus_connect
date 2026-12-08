"""Admin-only management of programs, branches, semesters and subjects.

Nothing here deletes rows: items are deactivated instead, so existing users,
documents and announcements keep valid references. Inactive items stop
appearing in pickers (user forms, upload form, filters) and can't be
assigned to anything new, but existing assignments are left untouched.
Codes are fixed after creation because seeds and people refer to them.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import require_admin
from app.db import get_db
from app.models import Branch, BranchMode, Program, Role, Semester, Subject, User
from app.schemas import (
    BranchCreate,
    BranchOut,
    BranchUpdate,
    ProgramCreate,
    ProgramOut,
    ProgramUpdate,
    SemesterOut,
    SemesterUpdate,
    SubjectCreate,
    SubjectOut,
    SubjectUpdate,
)

router = APIRouter(prefix="/admin/academics", tags=["admin"], dependencies=[Depends(require_admin)])

MAX_SEMESTERS = 12


def _409(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, msg)


def _404(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found.")


def _program(db: Session, program_id: int) -> Program:
    p = db.scalar(
        select(Program)
        .where(Program.id == program_id)
        .options(selectinload(Program.branches), selectinload(Program.semesters))
    )
    if p is None:
        raise _404("Program")
    return p


# --- Programs ------------------------------------------------------------------------


@router.post("/programs", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
def create_program(body: ProgramCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Program.id).where(func.upper(Program.code) == body.code)):
        raise _409(f"A program with code {body.code} already exists.")
    label = body.branch_label or ({BranchMode.REQUIRED: "Branch", BranchMode.OPTIONAL: "Specialization"}.get(body.branch_mode))
    p = Program(
        code=body.code,
        name=body.name,
        branch_mode=body.branch_mode,
        branch_label=None if body.branch_mode == BranchMode.NONE else label,
    )
    db.add(p)
    db.flush()
    db.add_all(Semester(program_id=p.id, number=n) for n in range(1, body.semesters + 1))
    db.commit()
    return _program(db, p.id)


@router.patch("/programs/{program_id}", response_model=ProgramOut)
def update_program(program_id: int, body: ProgramUpdate, db: Session = Depends(get_db)):
    p = _program(db, program_id)
    sent = body.model_fields_set
    if "name" in sent and body.name:
        p.name = body.name
    if "is_active" in sent and body.is_active is not None:
        p.is_active = body.is_active

    if "branch_mode" in sent and body.branch_mode is not None and body.branch_mode != p.branch_mode:
        if body.branch_mode == BranchMode.NONE and p.branches:
            raise _409(
                f"{p.name} already has {len(p.branches)} branch(es), which existing records may use. "
                "Deactivate them instead of removing branches from the program."
            )
        if body.branch_mode == BranchMode.REQUIRED:
            missing = db.scalar(
                select(func.count())
                .select_from(User)
                .where(User.role == Role.STUDENT, User.program_id == p.id, User.branch_id.is_(None))
            )
            if missing:
                raise _409(
                    f"{missing} {p.code} student(s) have no {(p.branch_label or 'branch').lower()}. "
                    "Assign them one before making it required."
                )
        p.branch_mode = body.branch_mode

    if "branch_label" in sent:
        p.branch_label = body.branch_label or None
    if p.branch_mode != BranchMode.NONE and not p.branch_label:
        p.branch_label = "Branch"
    if p.branch_mode == BranchMode.NONE:
        p.branch_label = None

    db.commit()
    return _program(db, p.id)


# --- Branches ------------------------------------------------------------------------


@router.post("/programs/{program_id}/branches", response_model=BranchOut, status_code=status.HTTP_201_CREATED)
def create_branch(program_id: int, body: BranchCreate, db: Session = Depends(get_db)):
    p = _program(db, program_id)
    if p.branch_mode == BranchMode.NONE:
        raise _409(f"{p.name} doesn't use branches. Change its branch setting first.")
    if any(b.code.upper() == body.code for b in p.branches):
        raise _409(f"{p.code} already has a {(p.branch_label or 'branch').lower()} with code {body.code}.")
    b = Branch(program_id=p.id, code=body.code, name=body.name)
    db.add(b)
    db.commit()
    return b


@router.patch("/branches/{branch_id}", response_model=BranchOut)
def update_branch(branch_id: int, body: BranchUpdate, db: Session = Depends(get_db)):
    b = db.get(Branch, branch_id)
    if b is None:
        raise _404("Branch")
    if body.name:
        b.name = body.name
    if body.is_active is not None:
        b.is_active = body.is_active
    db.commit()
    return b


# --- Semesters -----------------------------------------------------------------------


@router.post("/programs/{program_id}/semesters", response_model=SemesterOut, status_code=status.HTTP_201_CREATED)
def add_semester(program_id: int, db: Session = Depends(get_db)):
    p = _program(db, program_id)
    next_number = max((s.number for s in p.semesters), default=0) + 1
    if next_number > MAX_SEMESTERS:
        raise _409(f"A program can have at most {MAX_SEMESTERS} semesters.")
    s = Semester(program_id=p.id, number=next_number)
    db.add(s)
    db.commit()
    return s


@router.patch("/semesters/{semester_id}", response_model=SemesterOut)
def update_semester(semester_id: int, body: SemesterUpdate, db: Session = Depends(get_db)):
    s = db.get(Semester, semester_id)
    if s is None:
        raise _404("Semester")
    s.is_active = body.is_active
    db.commit()
    return s


# --- Subjects ------------------------------------------------------------------------


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(body: SubjectCreate, db: Session = Depends(get_db)):
    p = _program(db, body.program_id)
    semester = db.get(Semester, body.semester_id)
    if semester is None or semester.program_id != p.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"That semester doesn't belong to {p.name}.")
    if body.branch_id is not None:
        branch = db.get(Branch, body.branch_id)
        if branch is None or branch.program_id != p.id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"That branch doesn't belong to {p.name}.")
    if db.scalar(select(Subject.id).where(Subject.program_id == p.id, func.upper(Subject.code) == body.code)):
        raise _409(f"{p.code} already has a subject with code {body.code}.")
    s = Subject(program_id=p.id, branch_id=body.branch_id, semester_id=body.semester_id, code=body.code, name=body.name)
    db.add(s)
    db.commit()
    return s


@router.patch("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(subject_id: int, body: SubjectUpdate, db: Session = Depends(get_db)):
    s = db.get(Subject, subject_id)
    if s is None:
        raise _404("Subject")
    if body.name:
        s.name = body.name
    if body.is_active is not None:
        s.is_active = body.is_active
    db.commit()
    return s
