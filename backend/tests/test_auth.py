"""Milestone 2: authentication, sessions, profile and password rules."""

import itertools

import pytest
from sqlalchemy import select

from app.models import Role, User
from tests.conftest import ADMIN, CSRF, FACULTY_CSE, STUDENT_BCA, STUDENT_CSE, password_for

_counter = itertools.count()


def new_student(admin_client, ids, **overrides) -> dict:
    n = next(_counter)
    body = {
        "full_name": f"Temp Student {n}",
        "email": f"temp.student{n}@test.local",
        "password": "Temp@12345",
        "role": "student",
        "program_id": ids.program("BCA"),
        "semester_id": ids.sem("BCA", 1),
    } | overrides
    res = admin_client.post("/api/admin/users", json=body)
    assert res.status_code == 201, res.text
    return res.json() | {"password": body["password"]}


# --- Login / logout -----------------------------------------------------------


def test_login_sets_httponly_session_cookie_and_returns_profile(client):
    res = client.post("/api/auth/login", json={"email": STUDENT_CSE, "password": password_for(STUDENT_CSE)})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == STUDENT_CSE and body["role"] == "student"
    assert body["program"]["code"] == "BTECH" and body["branch"]["code"] == "CSE" and body["semester"]["number"] == 3
    cookie = res.headers["set-cookie"].lower()
    assert "cc_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie


def test_login_is_case_insensitive_for_email(client):
    res = client.post("/api/auth/login", json={"email": "  Student.CSE@Campus.Local ", "password": "Student@1234"})
    assert res.status_code == 200


@pytest.mark.parametrize(
    "email,password",
    [(STUDENT_CSE, "wrong-password1"), ("nobody@campus.local", "Student@1234")],
    ids=["wrong-password", "unknown-email"],
)
def test_failed_login_gives_the_same_generic_error(client, email, password):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 401
    assert res.json()["detail"] == "Incorrect email or password."
    assert "set-cookie" not in res.headers


def test_repeated_failures_are_throttled(client):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": FACULTY_CSE, "password": "nope-nope-1"}).status_code == 401
    res = client.post("/api/auth/login", json={"email": FACULTY_CSE, "password": password_for(FACULTY_CSE)})
    assert res.status_code == 429
    assert int(res.headers["retry-after"]) > 0


def test_logout_revokes_the_session_server_side(client):
    client.post("/api/auth/login", json={"email": STUDENT_BCA, "password": password_for(STUDENT_BCA)})
    token = client.cookies.get("cc_session")
    assert client.get("/api/auth/me").status_code == 200

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    # Replaying the old cookie must not work: the server revoked it.
    client.cookies.set("cc_session", token, path="/api")
    assert client.get("/api/auth/me").status_code == 401


def test_garbage_session_cookie_is_rejected(client):
    client.cookies.set("cc_session", "forged-token", path="/api")
    assert client.get("/api/auth/me").status_code == 401


# --- Passwords are never stored or returned in plain text -----------------------


def test_passwords_are_stored_as_argon2_hashes(db):
    for user in db.scalars(select(User)):
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash not in {"Admin@1234", "Faculty@1234", "Student@1234"}


def test_no_endpoint_returns_password_fields(login_as):
    admin = login_as(ADMIN)
    responses = [admin.get("/api/auth/me").json(), *admin.get("/api/admin/users").json()["items"]]
    for user in responses:
        assert not any("password" in key for key in user)


# --- Protected routes -----------------------------------------------------------


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/auth/me"),
        ("PATCH", "/api/auth/me"),
        ("POST", "/api/auth/me/password"),
        ("GET", "/api/academics/programs"),
        ("GET", "/api/academics/subjects"),
        ("GET", "/api/admin/users"),
        ("POST", "/api/admin/users"),
        ("GET", "/api/admin/users/1"),
        ("PATCH", "/api/admin/users/1"),
    ],
)
def test_unauthenticated_requests_are_rejected(client, method, path):
    res = client.request(method, path, json={})
    assert res.status_code == 401


def test_health_stays_public(client):
    assert client.get("/api/health").status_code == 200


def test_state_changing_requests_need_the_csrf_header(login_as):
    c = login_as(STUDENT_CSE)
    res = c.patch("/api/auth/me", json={"full_name": "X Y"}, headers={"X-Requested-With": ""})
    assert res.status_code == 403


# --- Profile: users cannot change their own role or scope -----------------------


def test_profile_update_changes_name_only(login_as, db, ids):
    admin = login_as(ADMIN)
    s = new_student(admin, ids)
    me = login_as(s["email"], s["password"])
    res = me.patch("/api/auth/me", json={"full_name": "Renamed Student"})
    assert res.status_code == 200 and res.json()["full_name"] == "Renamed Student"


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "Sneaky", "role": "admin"},
        {"full_name": "Sneaky", "program_id": 1},
        {"full_name": "Sneaky", "branch_id": 1},
        {"full_name": "Sneaky", "semester_id": 2},
        {"full_name": "Sneaky", "is_active": True},
        {"full_name": "Sneaky", "assignments": [{"program_id": 1}]},
        {"full_name": "Sneaky", "email": "other@campus.local"},
    ],
)
def test_users_cannot_change_role_or_scope_via_profile(login_as, db, payload):
    c = login_as(STUDENT_CSE)
    before = c.get("/api/auth/me").json()
    res = c.patch("/api/auth/me", json=payload)
    assert res.status_code == 422
    after = c.get("/api/auth/me").json()
    for key in ("role", "program", "branch", "semester", "email", "full_name", "assignments"):
        assert after[key] == before[key]


def test_student_cannot_escalate_via_admin_endpoint(login_as, db):
    c = login_as(STUDENT_CSE)
    me = c.get("/api/auth/me").json()
    res = c.patch(f"/api/admin/users/{me['id']}", json={"role": "admin"})
    assert res.status_code == 403
    db.expire_all()
    assert db.get(User, me["id"]).role == Role.STUDENT


# --- Password change ---------------------------------------------------------------


def test_change_password_flow(login_as, ids):
    admin = login_as(ADMIN)
    s = new_student(admin, ids)
    device_a = login_as(s["email"], s["password"])
    device_b = login_as(s["email"], s["password"])

    wrong = device_a.post("/api/auth/me/password", json={"current_password": "bad-guess-1", "new_password": "Fresh@2026"})
    assert wrong.status_code == 400

    weak = device_a.post("/api/auth/me/password", json={"current_password": s["password"], "new_password": "short"})
    assert weak.status_code == 422

    ok = device_a.post("/api/auth/me/password", json={"current_password": s["password"], "new_password": "Fresh@2026"})
    assert ok.status_code == 204
    assert device_a.get("/api/auth/me").status_code == 200  # this device stays signed in
    assert device_b.get("/api/auth/me").status_code == 401  # other devices are signed out

    login_as(s["email"], "Fresh@2026")  # new password works (asserts 200 internally)


# --- Deactivation ------------------------------------------------------------------


def test_deactivated_user_is_signed_out_and_cannot_sign_in(login_as, client, ids):
    admin = login_as(ADMIN)
    s = new_student(admin, ids)
    session = login_as(s["email"], s["password"])

    assert admin.patch(f"/api/admin/users/{s['id']}", json={"is_active": False}).status_code == 200
    assert session.get("/api/auth/me").status_code == 401

    res = client.post("/api/auth/login", json={"email": s["email"], "password": s["password"]})
    assert res.status_code == 403
