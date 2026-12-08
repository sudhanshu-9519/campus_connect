"""Milestone 2: admin user management and role/scope validation."""

import itertools

import pytest

from tests.conftest import ADMIN, FACULTY_CSE, STUDENT_BCA, STUDENT_CSE

_n = itertools.count()


def _email(prefix="user") -> str:
    return f"{prefix}{next(_n)}@test.local"


def _student(ids, program="BTECH", branch="CSE", sem=3, **extra) -> dict:
    body = {
        "full_name": "New Student",
        "email": _email("student"),
        "password": "Valid@1234",
        "role": "student",
        "program_id": ids.program(program),
        "branch_id": ids.branch(program, branch) if branch else None,
        "semester_id": ids.sem(program, sem) if sem else None,
    }
    return body | extra


# --- Who can use the admin API ------------------------------------------------------


@pytest.mark.parametrize("email", [STUDENT_CSE, FACULTY_CSE])
def test_non_admins_get_403_on_every_admin_endpoint(login_as, email, ids):
    c = login_as(email)
    assert c.get("/api/admin/users").status_code == 403
    assert c.post("/api/admin/users", json=_student(ids)).status_code == 403
    assert c.get("/api/admin/users/1").status_code == 403
    assert c.patch("/api/admin/users/1", json={"full_name": "Hacked Name"}).status_code == 403


def test_admin_lists_and_filters_users(login_as):
    admin = login_as(ADMIN)
    res = admin.get("/api/admin/users", params={"role": "faculty"})
    assert res.status_code == 200
    emails = {u["email"] for u in res.json()["items"]}
    assert {"faculty.cse@campus.local", "faculty.mba@campus.local"} <= emails
    assert all(u["role"] == "faculty" for u in res.json()["items"])

    res = admin.get("/api/admin/users", params={"q": "bina"})
    assert [u["email"] for u in res.json()["items"]] == [STUDENT_BCA]


# --- Creating users with valid / invalid scopes ---------------------------------------


def test_admin_creates_student_with_branch(login_as, ids):
    res = login_as(ADMIN).post("/api/admin/users", json=_student(ids))
    assert res.status_code == 201, res.text
    u = res.json()
    assert (u["program"]["code"], u["branch"]["code"], u["semester"]["number"]) == ("BTECH", "CSE", 3)


def test_bca_student_needs_no_branch(login_as, ids):
    res = login_as(ADMIN).post("/api/admin/users", json=_student(ids, "BCA", None, 2))
    assert res.status_code == 201 and res.json()["branch"] is None


def test_mba_student_specialization_is_optional(login_as, ids):
    res = login_as(ADMIN).post("/api/admin/users", json=_student(ids, "MBA", None, 1))
    assert res.status_code == 201


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"branch_id": None}, "must have a branch"),  # B.Tech requires a branch
        ({"semester_id": None}, "semester is required"),
        ({"program_id": None}, "program is required"),
        ({"program_id": 99999}, "Unknown program"),
    ],
)
def test_invalid_student_scopes_are_rejected(login_as, ids, overrides, message):
    res = login_as(ADMIN).post("/api/admin/users", json=_student(ids) | overrides)
    assert res.status_code == 422
    assert message in res.json()["detail"]


def test_branch_and_semester_must_belong_to_the_program(login_as, ids):
    admin = login_as(ADMIN)
    bca_with_branch = _student(ids, "BCA", None, 1) | {"branch_id": ids.branch("BTECH", "CSE")}
    assert admin.post("/api/admin/users", json=bca_with_branch).status_code == 422

    mba_with_btech_branch = _student(ids, "MBA", None, 1) | {"branch_id": ids.branch("BTECH", "ECE")}
    assert admin.post("/api/admin/users", json=mba_with_btech_branch).status_code == 422

    btech_with_bca_sem = _student(ids) | {"semester_id": ids.sem("BCA", 1)}
    assert admin.post("/api/admin/users", json=btech_with_bca_sem).status_code == 422


def test_faculty_get_assignments_not_a_personal_scope(login_as, ids):
    admin = login_as(ADMIN)
    body = {
        "full_name": "New Faculty",
        "email": _email("faculty"),
        "password": "Valid@1234",
        "role": "faculty",
        "assignments": [
            {"program_id": ids.program("BTECH"), "branch_id": ids.branch("BTECH", "ECE")},
            {"program_id": ids.program("BCA"), "semester_id": ids.sem("BCA", 2)},
            {"program_id": ids.program("BCA"), "semester_id": ids.sem("BCA", 2)},  # duplicate, dropped
        ],
    }
    res = admin.post("/api/admin/users", json=body)
    assert res.status_code == 201, res.text
    assert len(res.json()["assignments"]) == 2
    assert res.json()["program"] is None

    with_personal_scope = body | {"email": _email("faculty"), "program_id": ids.program("BTECH")}
    assert admin.post("/api/admin/users", json=with_personal_scope).status_code == 422

    bad_assignment = body | {
        "email": _email("faculty"),
        "assignments": [{"program_id": ids.program("BCA"), "branch_id": ids.branch("BTECH", "CSE")}],
    }
    assert admin.post("/api/admin/users", json=bad_assignment).status_code == 422


def test_students_cannot_have_assignments(login_as, ids):
    body = _student(ids) | {"assignments": [{"program_id": ids.program("BTECH")}]}
    assert login_as(ADMIN).post("/api/admin/users", json=body).status_code == 422


def test_duplicate_email_and_weak_password_rejected(login_as, ids):
    admin = login_as(ADMIN)
    assert admin.post("/api/admin/users", json=_student(ids) | {"email": STUDENT_CSE}).status_code == 422
    assert admin.post("/api/admin/users", json=_student(ids) | {"password": "password"}).status_code == 422
    assert admin.post("/api/admin/users", json=_student(ids) | {"email": "not-an-email"}).status_code == 422


# --- Updating users ---------------------------------------------------------------------


def test_admin_updates_student_scope_partially(login_as, ids):
    admin = login_as(ADMIN)
    u = admin.post("/api/admin/users", json=_student(ids)).json()
    res = admin.patch(f"/api/admin/users/{u['id']}", json={"semester_id": ids.sem("BTECH", 4)})
    assert res.status_code == 200
    assert res.json()["semester"]["number"] == 4 and res.json()["branch"]["code"] == "CSE"


def test_role_change_to_faculty_clears_student_scope_and_signs_user_out(login_as, ids):
    admin = login_as(ADMIN)
    body = _student(ids)
    u = admin.post("/api/admin/users", json=body).json()
    session = login_as(body["email"], body["password"])

    res = admin.patch(
        f"/api/admin/users/{u['id']}",
        json={"role": "faculty", "assignments": [{"program_id": ids.program("BCA")}]},
    )
    assert res.status_code == 200, res.text
    assert res.json()["program"] is None and len(res.json()["assignments"]) == 1
    assert session.get("/api/auth/me").status_code == 401


def test_role_change_to_student_requires_a_scope(login_as, ids):
    admin = login_as(ADMIN)
    f = admin.post(
        "/api/admin/users",
        json={"full_name": "Temp Fac", "email": _email("f"), "password": "Valid@1234", "role": "faculty"},
    ).json()
    assert admin.patch(f"/api/admin/users/{f['id']}", json={"role": "student"}).status_code == 422
    ok = admin.patch(
        f"/api/admin/users/{f['id']}",
        json={"role": "student", "program_id": ids.program("BCA"), "semester_id": ids.sem("BCA", 1)},
    )
    assert ok.status_code == 200 and ok.json()["assignments"] == []


def test_admin_cannot_demote_or_deactivate_self(login_as):
    admin = login_as(ADMIN)
    me = admin.get("/api/auth/me").json()
    assert admin.patch(f"/api/admin/users/{me['id']}", json={"role": "student"}).status_code == 409
    assert admin.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}).status_code == 409
    assert admin.get("/api/auth/me").json()["role"] == "admin"


def test_admin_password_reset_signs_user_out(login_as, ids):
    admin = login_as(ADMIN)
    body = _student(ids)
    u = admin.post("/api/admin/users", json=body).json()
    session = login_as(body["email"], body["password"])
    assert admin.patch(f"/api/admin/users/{u['id']}", json={"password": "Reset@2026"}).status_code == 200
    assert session.get("/api/auth/me").status_code == 401
    login_as(body["email"], "Reset@2026")


def test_unknown_user_is_404(login_as):
    assert login_as(ADMIN).get("/api/admin/users/999999").status_code == 404
