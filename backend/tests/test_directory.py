"""Milestone 7: faculty directory visibility, phone privacy and editing rights."""

import pytest
from sqlalchemy import select

from app.models import User
from tests.conftest import ADMIN, FACULTY_CSE, FACULTY_MBA, STUDENT_BCA, STUDENT_CSE

FACULTY_MATHS = "faculty.maths@campus.local"


def directory(client, **params) -> list[dict]:
    res = client.get("/api/directory/faculty", params={"limit": 100} | params)
    assert res.status_code == 200, res.text
    return res.json()["items"]


def by_email(items, email):
    return next(i for i in items if i["email"] == email)


# --- Who can see it, and who is listed --------------------------------------------------


@pytest.mark.parametrize("email", [STUDENT_CSE, STUDENT_BCA, FACULTY_CSE, ADMIN])
def test_every_signed_in_user_sees_all_active_faculty(login_as, db, email):
    listed = {i["email"] for i in directory(login_as(email))}
    expected = {u.email for u in db.scalars(select(User).where(User.role == "faculty", User.is_active.is_(True)))}
    assert listed == expected
    assert {FACULTY_CSE, FACULTY_MBA, FACULTY_MATHS} <= listed  # not limited to the student's own program
    assert STUDENT_CSE not in listed and ADMIN not in listed  # only faculty


def test_directory_requires_sign_in(client):
    assert client.get("/api/directory/faculty").status_code == 401


def test_cards_show_contact_details_and_teaching(login_as):
    cse = by_email(directory(login_as(STUDENT_BCA)), FACULTY_CSE)
    assert cse["designation"] == "Associate Professor"
    assert cse["office_location"] == "Block A, Room 214"
    assert cse["office_hours"].startswith("Mon & Wed")
    assert [(t["program"]["code"], t["branch"]["code"], t["semester"]) for t in cse["teaches"]] == [("BTECH", "CSE", None)]


def test_deactivated_faculty_disappear(login_as, ids):
    admin = login_as(ADMIN)
    body = {"full_name": "Temp Lecturer", "email": "temp.lecturer@test.local", "password": "Valid@1234",
            "role": "faculty", "assignments": [{"program_id": ids.program("BCA")}]}
    fac = admin.post("/api/admin/users", json=body).json()
    student = login_as(STUDENT_CSE)
    assert "temp.lecturer@test.local" in {i["email"] for i in directory(student)}
    admin.patch(f"/api/admin/users/{fac['id']}", json={"is_active": False})
    assert "temp.lecturer@test.local" not in {i["email"] for i in directory(student)}
    assert student.get(f"/api/directory/faculty/{fac['id']}").status_code == 404


def test_non_faculty_ids_are_not_found(login_as, db):
    student_id = db.scalar(select(User.id).where(User.email == STUDENT_CSE))
    c = login_as(STUDENT_CSE)
    assert c.get(f"/api/directory/faculty/{student_id}").status_code == 404
    assert c.get("/api/directory/faculty/999999").status_code == 404


# --- Phone privacy ---------------------------------------------------------------------------


def test_phone_is_only_sent_when_shared(login_as, db):
    c = login_as(STUDENT_CSE)
    items = directory(c)
    assert by_email(items, FACULTY_CSE)["phone"] == "+91 98765 43210"  # opted in
    assert by_email(items, FACULTY_MBA)["phone"] is None  # has a number, chose not to share

    mba_id = db.scalar(select(User.id).where(User.email == FACULTY_MBA))
    detail = c.get(f"/api/directory/faculty/{mba_id}")
    assert detail.json()["phone"] is None
    assert "91234" not in detail.text  # the private number never leaves the server
    assert "91234" not in c.get("/api/directory/faculty", params={"limit": 100}).text


def test_owner_sees_and_edits_their_private_phone(login_as):
    c = login_as(FACULTY_MBA)
    me = c.get("/api/directory/me").json()
    assert me["phone"] == "+91 91234 56789" and me["show_phone"] is False


# --- Editing rights ---------------------------------------------------------------------------


def test_faculty_update_their_own_profile(login_as):
    c = login_as(FACULTY_MATHS)
    body = {"designation": "Associate Professor", "department": "Department of Mathematics",
            "office_location": "Science Block, Room 110", "office_hours": "Tue 2–3 pm", "bio": "  ",
            "phone": "+91 90000 11111", "show_phone": True}
    res = c.put("/api/directory/me", json=body)
    assert res.status_code == 200, res.text
    assert res.json()["office_location"] == "Science Block, Room 110"
    assert res.json()["bio"] is None  # blank text is stored as empty
    card = by_email(directory(login_as(STUDENT_CSE)), FACULTY_MATHS)
    assert card["phone"] == "+91 90000 11111" and card["designation"] == "Associate Professor"


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "Renamed"},
        {"email": "other@campus.local"},
        {"role": "admin"},
        {"user_id": 1},
    ],
)
def test_profile_edits_cannot_touch_account_fields(login_as, payload):
    assert login_as(FACULTY_CSE).put("/api/directory/me", json=payload).status_code == 422


@pytest.mark.parametrize(
    "payload,message",
    [
        ({"phone": "call me maybe"}, "phone"),
        ({"show_phone": True}, "Add a phone number"),
        ({"designation": "x" * 81}, "designation"),
    ],
)
def test_profile_validation(login_as, payload, message):
    res = login_as(FACULTY_CSE).put("/api/directory/me", json=payload)
    assert res.status_code == 422
    assert message in str(res.json()["detail"])


@pytest.mark.parametrize("email", [STUDENT_CSE, ADMIN])
def test_only_faculty_have_a_my_profile(login_as, email):
    c = login_as(email)
    assert c.get("/api/directory/me").status_code == 403
    assert c.put("/api/directory/me", json={}).status_code == 403


def test_admin_edits_any_faculty_profile(login_as, db):
    bca_id = db.scalar(select(User.id).where(User.email == "faculty.bca@campus.local"))
    admin = login_as(ADMIN)
    res = admin.put(f"/api/admin/directory/{bca_id}", json={"office_location": "Block C, Room 14", "department": "Department of Computer Applications"})
    assert res.status_code == 200 and res.json()["office_location"] == "Block C, Room 14"
    assert admin.get(f"/api/admin/directory/{bca_id}").json()["office_location"] == "Block C, Room 14"

    student_id = db.scalar(select(User.id).where(User.email == STUDENT_CSE))
    assert admin.put(f"/api/admin/directory/{student_id}", json={}).status_code == 404  # students have no profile
    assert login_as(FACULTY_CSE).put(f"/api/admin/directory/{bca_id}", json={}).status_code == 403


# --- Search and filters -------------------------------------------------------------------------


def test_search_and_filters(login_as, ids):
    c = login_as(STUDENT_CSE)
    assert [i["email"] for i in directory(c, q="priya")] == [FACULTY_MATHS]
    assert [i["email"] for i in directory(c, q="mathematics")] == [FACULTY_MATHS]  # department
    assert {i["email"] for i in directory(c, program_id=ids.program("MBA"))} == {FACULTY_MBA}

    # Teaches B.Tech CSE: the CSE teacher plus anyone covering every branch (maths).
    btech_cse = {i["email"] for i in directory(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE"))}
    assert {FACULTY_CSE, FACULTY_MATHS} <= btech_cse and FACULTY_MBA not in btech_cse

    assert [i["email"] for i in directory(c, department="School of Management")] == [FACULTY_MBA]
    assert directory(c, q="%") == []  # wildcards are literal


def test_departments_list(login_as):
    deps = login_as(STUDENT_CSE).get("/api/directory/departments").json()
    assert "Department of Mathematics" in deps and "School of Management" in deps
    assert deps == sorted(deps)
