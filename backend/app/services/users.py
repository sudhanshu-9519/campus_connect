"""User creation/update rules shared by the admin API, seed and CLI.

Role ↔ scope invariants (enforced here, nowhere else):

* student – program + semester required; branch required when the program's
  branch mode is ``required``, forbidden when it is ``none``; no assignments.
* faculty – no personal program/branch/semester; zero or more assignments.
* admin   – no scope and no assignments (admins see everything).
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.auth.scope import Scope, ScopeError, validate_assignment_scope, validate_student_scope
from app.models import FacultyAssignment, Role, User
from app.schemas import AssignmentIn


class UserRuleError(ValueError):
    """Invalid user data; the message is safe to show to an admin."""


def email_taken(db: Session, email: str, *, exclude_id: int | None = None) -> bool:
    stmt = select(func.count()).select_from(User).where(User.email == email)
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return bool(db.scalar(stmt))


def apply_role_and_scope(
    db: Session,
    user: User,
    *,
    role: Role,
    program_id: int | None,
    branch_id: int | None,
    semester_id: int | None,
    assignments: list[AssignmentIn] | None,
) -> None:
    """Set role, personal scope and assignments on ``user`` after validating them.

    ``assignments=None`` means "keep existing assignments" (only meaningful
    for faculty); an empty list clears them.
    """
    try:
        if role == Role.STUDENT:
            if assignments:
                raise UserRuleError("Students cannot have teaching assignments.")
            current = (
                Scope(user.program_id, user.branch_id, user.semester_id)
                if user.role == Role.STUDENT and user.program_id is not None
                else None
            )
            validate_student_scope(db, program_id, branch_id, semester_id, existing=current)
            user.program_id, user.branch_id, user.semester_id = program_id, branch_id, semester_id
            user.assignments.clear()
        else:
            if any(v is not None for v in (program_id, branch_id, semester_id)):
                raise UserRuleError(
                    "Only students have a personal program/branch/semester. "
                    "Give faculty teaching assignments instead."
                )
            user.program_id = user.branch_id = user.semester_id = None
            if role == Role.ADMIN:
                if assignments:
                    raise UserRuleError("Admins have access to everything and don't need assignments.")
                user.assignments.clear()
            elif assignments is not None:
                _replace_assignments(db, user, assignments)
        user.role = role
    except ScopeError as e:
        raise UserRuleError(str(e)) from e


def _replace_assignments(db: Session, user: User, assignments: list[AssignmentIn]) -> None:
    seen: set[tuple[int, int | None, int | None]] = set()
    current = {(a.program_id, a.branch_id, a.semester_id) for a in user.assignments}
    new: list[FacultyAssignment] = []
    for a in assignments:
        key = (a.program_id, a.branch_id, a.semester_id)
        # An assignment the faculty member already has may stay even if part of it was deactivated.
        validate_assignment_scope(db, *key, existing=Scope(*key) if key in current else None)
        if key in seen:
            continue
        seen.add(key)
        new.append(FacultyAssignment(program_id=a.program_id, branch_id=a.branch_id, semester_id=a.semester_id))
    user.assignments.clear()
    db.flush()
    user.assignments.extend(new)


def create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role: Role,
    is_active: bool = True,
    program_id: int | None = None,
    branch_id: int | None = None,
    semester_id: int | None = None,
    assignments: list[AssignmentIn] | None = None,
) -> User:
    if email_taken(db, email):
        raise UserRuleError("A user with that email already exists.")
    user = User(full_name=full_name, email=email, password_hash=hash_password(password), is_active=is_active)
    apply_role_and_scope(
        db,
        user,
        role=role,
        program_id=program_id,
        branch_id=branch_id,
        semester_id=semester_id,
        assignments=assignments or [],
    )
    db.add(user)
    db.flush()
    return user
