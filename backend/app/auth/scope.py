"""Academic scope: validation and the central view/manage rules.

A *scope* is (program, branch?, semester?). Content such as documents and
announcements targets a scope; ``None`` in a target means "the whole program"
(or "every semester").

Rules (all decisions go through ``can_view`` / ``can_manage``):

* **Admin** – can view and manage everything.
* **Student** – has exactly one scope. Can view a target when the program
  matches, the target branch is empty or equals theirs, and the target
  semester is empty or equals theirs. A student with no branch (e.g. an MBA
  student without a specialization) therefore sees program-wide material only.
  Students never manage content.
* **Faculty** – has zero or more teaching assignments. In an assignment,
  an empty branch/semester means "all branches/semesters of the program".
  - *View*: some assignment overlaps the target (same program, and branch and
    semester each either match or are empty on one side). So a CSE teacher
    also sees program-wide B.Tech material.
  - *Manage*: some assignment fully covers the target. A CSE-only teacher
    cannot manage program-wide B.Tech material or ECE material.
* Inactive users never reach these checks (their sessions are rejected).
"""

from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, false, or_, true
from sqlalchemy.orm import Session

from app.models import Branch, BranchMode, Program, Role, Semester, User


@dataclass(frozen=True)
class Scope:
    program_id: int
    branch_id: int | None = None
    semester_id: int | None = None


class ScopeError(ValueError):
    """Raised when a requested scope is invalid; message is safe to show."""


# --- Matching rules ---------------------------------------------------------


def _eq_or_target_empty(user_value: int | None, target_value: int | None) -> bool:
    return target_value is None or target_value == user_value


def _overlaps(assigned: int | None, target: int | None) -> bool:
    return assigned is None or target is None or assigned == target


def _covers(assigned: int | None, target: int | None) -> bool:
    return assigned is None or assigned == target


def student_scope(user: User) -> Scope | None:
    if user.program_id is None:
        return None
    return Scope(user.program_id, user.branch_id, user.semester_id)


def faculty_scopes(user: User) -> list[Scope]:
    return [Scope(a.program_id, a.branch_id, a.semester_id) for a in user.assignments]


def can_view(user: User, target: Scope) -> bool:
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.STUDENT:
        s = student_scope(user)
        return (
            s is not None
            and s.program_id == target.program_id
            and _eq_or_target_empty(s.branch_id, target.branch_id)
            and _eq_or_target_empty(s.semester_id, target.semester_id)
        )
    if user.role == Role.FACULTY:
        return any(
            a.program_id == target.program_id
            and _overlaps(a.branch_id, target.branch_id)
            and _overlaps(a.semester_id, target.semester_id)
            for a in faculty_scopes(user)
        )
    return False


def can_manage(user: User, target: Scope) -> bool:
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.FACULTY:
        return any(
            a.program_id == target.program_id
            and _covers(a.branch_id, target.branch_id)
            and _covers(a.semester_id, target.semester_id)
            for a in faculty_scopes(user)
        )
    return False


# --- The same rules as SQL filters -----------------------------------------
#
# Used for list queries so the database only returns rows the user may see.
# tests/test_scope_rules.py checks these agree with can_view/can_manage.


def _sql_eq_or_target_empty(col, value: int | None):
    return or_(col.is_(None), col == value) if value is not None else col.is_(None)


def _sql_overlaps(col, assigned: int | None):
    return true() if assigned is None else or_(col.is_(None), col == assigned)


def _sql_covers(col, assigned: int | None):
    return true() if assigned is None else col == assigned


def view_filter(user: User, model) -> ColumnElement[bool]:
    """SQL condition: rows of ``model`` (with program/branch/semester ids) the user may view."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.STUDENT:
        s = student_scope(user)
        if s is None:
            return false()
        return and_(
            model.program_id == s.program_id,
            _sql_eq_or_target_empty(model.branch_id, s.branch_id),
            _sql_eq_or_target_empty(model.semester_id, s.semester_id),
        )
    if user.role == Role.FACULTY:
        clauses = [
            and_(
                model.program_id == a.program_id,
                _sql_overlaps(model.branch_id, a.branch_id),
                _sql_overlaps(model.semester_id, a.semester_id),
            )
            for a in faculty_scopes(user)
        ]
        return or_(*clauses) if clauses else false()
    return false()


def manage_filter(user: User, model) -> ColumnElement[bool]:
    """SQL condition: rows of ``model`` the user may manage."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.FACULTY:
        clauses = [
            and_(
                model.program_id == a.program_id,
                _sql_covers(model.branch_id, a.branch_id),
                _sql_covers(model.semester_id, a.semester_id),
            )
            for a in faculty_scopes(user)
        ]
        return or_(*clauses) if clauses else false()
    return false()


# --- Validation -------------------------------------------------------------


def validate_scope(
    db: Session,
    program_id: int | None,
    branch_id: int | None,
    semester_id: int | None,
    *,
    require_branch_if_program_requires: bool,
    require_semester: bool,
    existing: Scope | None = None,
) -> Scope:
    """Check that the IDs exist, belong together and are active.

    Inactive programs/branches/semesters can't be *newly* chosen, but a record
    that already uses one (``existing``) may keep it while other fields change,
    e.g. a student in a deactivated branch can still move to the next semester.
    """
    keep = existing or Scope(-1)
    if program_id is None:
        raise ScopeError("A program is required.")
    program = db.get(Program, program_id)
    if program is None:
        raise ScopeError("Unknown program.")
    if not program.is_active and program_id != keep.program_id:
        raise ScopeError(f"{program.name} is no longer active.")

    label = (program.branch_label or "branch").lower()
    if branch_id is not None:
        if program.branch_mode == BranchMode.NONE:
            raise ScopeError(f"{program.name} does not have branches.")
        branch = db.get(Branch, branch_id)
        if branch is None or branch.program_id != program.id:
            raise ScopeError(f"That {label} does not belong to {program.name}.")
        if not branch.is_active and branch_id != keep.branch_id:
            raise ScopeError(f"The {branch.code} {label} is no longer active.")
    elif require_branch_if_program_requires and program.branch_mode == BranchMode.REQUIRED:
        raise ScopeError(f"{program.name} students must have a {label}.")

    if semester_id is not None:
        semester = db.get(Semester, semester_id)
        if semester is None or semester.program_id != program.id:
            raise ScopeError(f"That semester does not belong to {program.name}.")
        if not semester.is_active and semester_id != keep.semester_id:
            raise ScopeError(f"Semester {semester.number} is no longer active.")
    elif require_semester:
        raise ScopeError("A semester is required.")

    return Scope(program_id, branch_id, semester_id)


def validate_student_scope(db: Session, program_id, branch_id, semester_id, *, existing: Scope | None = None) -> Scope:
    return validate_scope(
        db, program_id, branch_id, semester_id,
        require_branch_if_program_requires=True, require_semester=True, existing=existing,
    )


def validate_assignment_scope(
    db: Session, program_id, branch_id, semester_id, *, existing: Scope | None = None
) -> Scope:
    return validate_scope(
        db, program_id, branch_id, semester_id,
        require_branch_if_program_requires=False, require_semester=False, existing=existing,
    )
