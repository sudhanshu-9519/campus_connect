"""Milestone 4: admin management of programs, branches, semesters and subjects.

These tests change the academic structure, so they run on their own database
(the ``isolated_db`` fixture) and can't affect other tests.
"""

import pytest
from sqlalchemy import select

from app.models import Branch, Program, Semester, Subject, User
from tests.conftest import ADMIN, FACULTY_CSE, STUDENT_BCA, STUDENT_CSE

pytestmark = pytest.mark.usefixtures("isolated_db")

BASE = "/api/admin/academics"


@pytest.fixture
def lookup(isolated_db):
    def _get(model, **filters):
        with isolated_db() as s:
            return s.scalar(select(model).filter_by(**filters))

    return _get


@pytest.fixture
def admin(login_as):
    return login_as(ADMIN)


def program_id(lookup, code):
    return lookup(Program, code=code).id


def branch_id(lookup, program_code, code):
    return lookup(Branch, program_id=program_id(lookup, program_code), code=code).id


def semester_id(lookup, program_code, number):
    return lookup(Semester, program_id=program_id(lookup, program_code), number=number).id


# --- Access ---------------------------------------------------------------------------


@pytest.mark.parametrize("email", [STUDENT_CSE, FACULTY_CSE])
def test_only_admins_can_change_the_structure(login_as, lookup, email):
    c = login_as(email)
    bca = program_id(lookup, "BCA")
    assert c.post(f"{BASE}/programs", json={"code": "BSC", "name": "B.Sc", "branch_mode": "none"}).status_code == 403
    assert c.patch(f"{BASE}/programs/{bca}", json={"name": "Hacked"}).status_code == 403
    assert c.post(f"{BASE}/programs/{bca}/semesters").status_code == 403
    assert c.patch(f"{BASE}/branches/1", json={"is_active": False}).status_code == 403
    assert c.post(f"{BASE}/subjects", json={"program_id": bca, "semester_id": 1, "code": "X1", "name": "X"}).status_code == 403
    assert lookup(Program, code="BCA").name == "Bachelor of Computer Applications"


# --- Programs ---------------------------------------------------------------------------


def test_create_program_with_semesters_and_unique_code(admin):
    res = admin.post(f"{BASE}/programs", json={"code": "bsc", "name": "Bachelor of Science", "branch_mode": "optional", "semesters": 6})
    assert res.status_code == 201, res.text
    p = res.json()
    assert p["code"] == "BSC" and p["branch_label"] == "Specialization" and [s["number"] for s in p["semesters"]] == [1, 2, 3, 4, 5, 6]
    assert admin.post(f"{BASE}/programs", json={"code": "BSc", "name": "Duplicate", "branch_mode": "none"}).status_code == 409


def test_cannot_drop_branches_from_a_program_that_has_them(admin, lookup):
    res = admin.patch(f"{BASE}/programs/{program_id(lookup, 'BTECH')}", json={"branch_mode": "none"})
    assert res.status_code == 409
    assert lookup(Program, code="BTECH").branch_mode.value == "required"


def test_cannot_require_branches_while_students_lack_one(admin, lookup):
    mba = program_id(lookup, "MBA")
    student = {
        "full_name": "No Spec Student", "email": "nospec@test.local", "password": "Valid@1234", "role": "student",
        "program_id": mba, "semester_id": semester_id(lookup, "MBA", 1),
    }
    assert admin.post("/api/admin/users", json=student).status_code == 201
    res = admin.patch(f"{BASE}/programs/{mba}", json={"branch_mode": "required"})
    assert res.status_code == 409 and "1 MBA student" in res.json()["detail"]


def test_deactivating_a_program_keeps_existing_users_working(admin, login_as, lookup):
    bca = program_id(lookup, "BCA")
    assert admin.patch(f"{BASE}/programs/{bca}", json={"is_active": False}).json()["is_active"] is False

    # Hidden from pickers and can't be assigned to new users...
    assert "BCA" not in {p["code"] for p in admin.get("/api/documents/options").json()["programs"]}
    new_user = {"full_name": "Late Joiner", "email": "late@test.local", "password": "Valid@1234", "role": "student",
                "program_id": bca, "semester_id": semester_id(lookup, "BCA", 1)}
    assert admin.post("/api/admin/users", json=new_user).status_code == 422

    # ...but the existing BCA student still signs in with their scope intact.
    me = login_as(STUDENT_BCA).get("/api/auth/me").json()
    assert me["program"]["code"] == "BCA"

    assert admin.patch(f"{BASE}/programs/{bca}", json={"is_active": True}).json()["is_active"] is True


# --- Branches ---------------------------------------------------------------------------


def test_add_and_rename_branches(admin, lookup):
    btech = program_id(lookup, "BTECH")
    res = admin.post(f"{BASE}/programs/{btech}/branches", json={"code": "it", "name": "Information Technology"})
    assert res.status_code == 201 and res.json()["code"] == "IT"
    assert admin.post(f"{BASE}/programs/{btech}/branches", json={"code": "CSE", "name": "Duplicate"}).status_code == 409
    assert admin.patch(f"{BASE}/branches/{res.json()['id']}", json={"name": "Info Tech"}).json()["name"] == "Info Tech"


def test_programs_without_branches_reject_new_branches(admin, lookup):
    res = admin.post(f"{BASE}/programs/{program_id(lookup, 'BCA')}/branches", json={"code": "X", "name": "Nope"})
    assert res.status_code == 409


def test_deactivated_branch_is_kept_for_existing_users_but_not_offered(admin, login_as, lookup):
    cse = branch_id(lookup, "BTECH", "CSE")
    assert admin.patch(f"{BASE}/branches/{cse}", json={"is_active": False}).status_code == 200

    me = login_as(STUDENT_CSE).get("/api/auth/me").json()
    assert me["branch"]["code"] == "CSE"  # existing student unaffected

    options = admin.get("/api/documents/options").json()
    btech = next(p for p in options["programs"] if p["code"] == "BTECH")
    assert "CSE" not in {b["code"] for b in btech["branches"]}

    student = {"full_name": "New CSE", "email": "newcse@test.local", "password": "Valid@1234", "role": "student",
               "program_id": program_id(lookup, "BTECH"), "branch_id": cse, "semester_id": semester_id(lookup, "BTECH", 1)}
    assert admin.post("/api/admin/users", json=student).status_code == 422

    assert admin.patch(f"{BASE}/branches/{cse}", json={"is_active": True}).json()["is_active"] is True


# --- Semesters & subjects -----------------------------------------------------------------


def test_add_and_deactivate_semesters(admin, lookup):
    bca = program_id(lookup, "BCA")
    added = admin.post(f"{BASE}/programs/{bca}/semesters")
    assert added.status_code == 201 and added.json()["number"] == 7
    for _ in range(5):
        admin.post(f"{BASE}/programs/{bca}/semesters")
    assert admin.post(f"{BASE}/programs/{bca}/semesters").status_code == 409  # max 12

    sem = added.json()["id"]
    assert admin.patch(f"{BASE}/semesters/{sem}", json={"is_active": False}).json()["is_active"] is False
    bca_opts = next(p for p in admin.get("/api/documents/options").json()["programs"] if p["code"] == "BCA")
    assert 7 not in {s["number"] for s in bca_opts["semesters"]}


def test_subjects_are_validated_and_unique(admin, lookup):
    btech = program_id(lookup, "BTECH")
    sem5 = semester_id(lookup, "BTECH", 5)
    body = {"program_id": btech, "branch_id": branch_id(lookup, "BTECH", "CSE"), "semester_id": sem5, "code": "cs501", "name": "Compilers"}
    res = admin.post(f"{BASE}/subjects", json=body)
    assert res.status_code == 201 and res.json()["code"] == "CS501"
    assert admin.post(f"{BASE}/subjects", json=body).status_code == 409

    wrong_branch = body | {"code": "CS502", "branch_id": branch_id(lookup, "MBA", "FIN")}
    assert admin.post(f"{BASE}/subjects", json=wrong_branch).status_code == 422
    wrong_sem = body | {"code": "CS503", "semester_id": semester_id(lookup, "BCA", 1)}
    assert admin.post(f"{BASE}/subjects", json=wrong_sem).status_code == 422


def test_deactivated_subject_leaves_pickers(admin, lookup):
    ds = lookup(Subject, code="CS301")
    assert admin.patch(f"{BASE}/subjects/{ds.id}", json={"is_active": False}).status_code == 200
    codes = {s["code"] for s in admin.get("/api/documents/options").json()["subjects"]}
    assert "CS301" not in codes and "CS302" in codes


def test_codes_cannot_be_changed(admin, lookup):
    p = program_id(lookup, "BCA")
    assert admin.patch(f"{BASE}/programs/{p}", json={"code": "XYZ"}).status_code == 422
    assert admin.patch(f"{BASE}/branches/{branch_id(lookup, 'BTECH', 'ME')}", json={"code": "MECH"}).status_code == 422


def test_isolated_database_really_is_isolated(isolated_db):
    """Sanity check: changes above never reach the shared test database."""
    from app.db import SessionLocal

    with SessionLocal() as shared:
        assert shared.scalar(select(Program).where(Program.code == "BSC")) is None
        assert shared.scalar(select(User).where(User.email == "nospec@test.local")) is None
