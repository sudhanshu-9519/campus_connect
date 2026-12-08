"""Milestone 2: the central view/manage scope rules (used by documents in M3)."""

import pytest
from sqlalchemy import select

from app.auth.scope import Scope, can_manage, can_view
from app.models import User
from tests.conftest import ADMIN, FACULTY_CSE, FACULTY_MBA, STUDENT_BCA, STUDENT_CSE, STUDENT_ECE, STUDENT_MBA


@pytest.fixture
def user(db):
    return lambda email: db.scalar(select(User).where(User.email == email))


def T(ids, program, branch=None, sem=None) -> Scope:
    return Scope(
        ids.program(program),
        ids.branch(program, branch) if branch else None,
        ids.sem(program, sem) if sem else None,
    )


# (who, target, can_view, can_manage)
CASES = [
    # Admin: everything.
    (ADMIN, ("BCA", None, 6), True, True),
    (ADMIN, ("BTECH", "ME", 1), True, True),
    # CSE student, semester 3.
    (STUDENT_CSE, ("BTECH", None, None), True, False),   # program-wide
    (STUDENT_CSE, ("BTECH", "CSE", None), True, False),  # branch-wide
    (STUDENT_CSE, ("BTECH", "CSE", 3), True, False),     # exact
    (STUDENT_CSE, ("BTECH", None, 3), True, False),      # all branches, sem 3
    (STUDENT_CSE, ("BTECH", "CSE", 4), False, False),    # other semester
    (STUDENT_CSE, ("BTECH", "ECE", 3), False, False),    # other branch
    (STUDENT_CSE, ("BCA", None, None), False, False),    # other program
    # ECE student sees ECE, not CSE.
    (STUDENT_ECE, ("BTECH", "ECE", 3), True, False),
    (STUDENT_ECE, ("BTECH", "CSE", 3), False, False),
    # BCA student (no branches).
    (STUDENT_BCA, ("BCA", None, 1), True, False),
    (STUDENT_BCA, ("BCA", None, None), True, False),
    (STUDENT_BCA, ("BCA", None, 2), False, False),
    # MBA FIN student.
    (STUDENT_MBA, ("MBA", "FIN", 3), True, False),
    (STUDENT_MBA, ("MBA", "MKT", 3), False, False),
    # CSE faculty (all semesters of B.Tech CSE).
    (FACULTY_CSE, ("BTECH", "CSE", 5), True, True),
    (FACULTY_CSE, ("BTECH", "CSE", None), True, True),
    (FACULTY_CSE, ("BTECH", None, None), True, False),   # sees program-wide, can't manage it
    (FACULTY_CSE, ("BTECH", None, 2), True, False),
    (FACULTY_CSE, ("BTECH", "ECE", 3), False, False),
    (FACULTY_CSE, ("MBA", None, None), False, False),
    # MBA faculty (whole program).
    (FACULTY_MBA, ("MBA", None, None), True, True),
    (FACULTY_MBA, ("MBA", "HR", 2), True, True),
    (FACULTY_MBA, ("BCA", None, 1), False, False),
]


@pytest.mark.parametrize("who,target,view,manage", CASES)
def test_scope_rules(user, ids, who, target, view, manage):
    u = user(who)
    scope = T(ids, *target)
    assert can_view(u, scope) is view
    assert can_manage(u, scope) is manage


def test_mba_student_without_specialization_sees_only_program_wide(db, ids):
    u = User(role="student", program_id=ids.program("MBA"), branch_id=None, semester_id=ids.sem("MBA", 1))
    assert can_view(u, T(ids, "MBA", None, 1))
    assert can_view(u, T(ids, "MBA"))
    assert not can_view(u, T(ids, "MBA", "FIN", 1))


def test_faculty_with_no_assignments_sees_nothing(ids):
    u = User(role="faculty")
    assert not can_view(u, T(ids, "BTECH"))
    assert not can_manage(u, T(ids, "BTECH"))
