"""Faculty directory: who appears, what is shown, and profile updates.

Rules (agreed with the project owner):
* every signed-in user can see the directory;
* only *active* faculty accounts are listed;
* a phone number is included only when its owner set ``show_phone`` – it is
  left out of the response entirely otherwise, not just hidden in the UI;
* faculty edit their own profile; admins can edit anyone's.
"""

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import FacultyAssignment, FacultyProfile, Role, User
from app.schemas import DirectoryProfileIn, DirectoryProfileOut, FacultyCardOut, TeachingRef
from app.services.documents import escape_like


def faculty_query() -> Select:
    return (
        select(User, FacultyProfile)
        .outerjoin(FacultyProfile, FacultyProfile.user_id == User.id)
        .where(User.role == Role.FACULTY, User.is_active.is_(True))
        .options(
            selectinload(User.assignments).selectinload(FacultyAssignment.program),
            selectinload(User.assignments).selectinload(FacultyAssignment.branch),
            selectinload(User.assignments).selectinload(FacultyAssignment.semester),
        )
    )


def apply_filters(
    stmt: Select, *, q: str | None, program_id: int | None, branch_id: int | None, department: str | None
) -> Select:
    if q:
        for term in [t for t in q.lower().split() if t][:6]:
            like = f"%{escape_like(term)}%"
            stmt = stmt.where(
                or_(
                    func.lower(User.full_name).like(like, escape="\\"),
                    func.lower(User.email).like(like, escape="\\"),
                    func.lower(func.coalesce(FacultyProfile.department, "")).like(like, escape="\\"),
                    func.lower(func.coalesce(FacultyProfile.designation, "")).like(like, escape="\\"),
                )
            )
    if program_id is not None:
        # "Teaches in this program (and branch)": an assignment for that program whose
        # branch is the chosen one or covers every branch.
        cond = [FacultyAssignment.user_id == User.id, FacultyAssignment.program_id == program_id]
        if branch_id is not None:
            cond.append(or_(FacultyAssignment.branch_id.is_(None), FacultyAssignment.branch_id == branch_id))
        stmt = stmt.where(exists().where(and_(*cond)))
    if department:
        stmt = stmt.where(FacultyProfile.department == department)
    return stmt


def card(user: User, profile: FacultyProfile | None) -> FacultyCardOut:
    p = profile
    return FacultyCardOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        designation=p.designation if p else None,
        department=p.department if p else None,
        office_location=p.office_location if p else None,
        office_hours=p.office_hours if p else None,
        bio=p.bio if p else None,
        phone=p.phone if p and p.show_phone else None,
        teaches=[TeachingRef.model_validate(a) for a in user.assignments],
    )


def get_faculty(db: Session, user_id: int) -> tuple[User, FacultyProfile | None] | None:
    row = db.execute(faculty_query().where(User.id == user_id)).first()
    return (row[0], row[1]) if row else None


def departments(db: Session) -> list[str]:
    stmt = (
        select(FacultyProfile.department)
        .join(User, User.id == FacultyProfile.user_id)
        .where(User.role == Role.FACULTY, User.is_active.is_(True), FacultyProfile.department.is_not(None))
        .distinct()
        .order_by(FacultyProfile.department)
    )
    return list(db.scalars(stmt))


def profile_out(user: User, profile: FacultyProfile | None) -> DirectoryProfileOut:
    p = profile
    return DirectoryProfileOut(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        designation=p.designation if p else None,
        department=p.department if p else None,
        office_location=p.office_location if p else None,
        office_hours=p.office_hours if p else None,
        bio=p.bio if p else None,
        phone=p.phone if p else None,
        show_phone=p.show_phone if p else False,
    )


def save_profile(db: Session, user: User, data: DirectoryProfileIn) -> FacultyProfile:
    profile = db.get(FacultyProfile, user.id)
    if profile is None:
        profile = FacultyProfile(user_id=user.id)
        db.add(profile)
    for field, value in data.model_dump().items():
        setattr(profile, field, value)
    db.flush()
    return profile
