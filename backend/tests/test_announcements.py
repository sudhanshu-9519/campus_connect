"""Milestone 4: announcement visibility, publishing rights and timing."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import Announcement, User
from app.services.announcements import audience, can_view_audience, state_of
from tests.conftest import (
    ADMIN,
    FACULTY_CSE,
    FACULTY_MBA,
    STUDENT_BCA,
    STUDENT_CSE,
    STUDENT_ECE,
    STUDENT_MBA,
)

ALL_USERS = [ADMIN, FACULTY_CSE, FACULTY_MBA, STUDENT_CSE, STUDENT_ECE, STUDENT_MBA, STUDENT_BCA]


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def now() -> datetime:
    return datetime.now(timezone.utc)


def feed_titles(client) -> list[str]:
    res = client.get("/api/announcements", params={"limit": 100})
    assert res.status_code == 200, res.text
    return [a["title"] for a in res.json()["items"]]


def by_title(db, title: str) -> Announcement:
    return db.scalar(select(Announcement).where(Announcement.title == title))


def new(client, **fields):
    body = {"title": "Test announcement", "body": "Details here."} | fields
    return client.post("/api/announcements", json=body)


EVERYONE = "[Demo] Library open late during exam weeks"
BTECH_WIDE = "[Demo] B.Tech mid-semester exams begin next week"
CSE_SEM3 = "[Demo] Data Structures lab moved to Lab 3"
DRAFT = "[Demo] Draft: CSE hackathon details"
MBA = "[Demo] MBA guest lecture on fintech"
BCA_SEM1 = "[Demo] BCA orientation for first-semester students"
SCHEDULED = "[Demo] Results will be announced soon"
EXPIRED = "[Demo] Fee payment deadline (expired example)"


# --- Feed visibility -----------------------------------------------------------------


@pytest.mark.parametrize("email", ALL_USERS)
def test_feed_matches_the_central_rules(login_as, db, email):
    user = db.scalar(select(User).where(User.email == email))
    expected = {
        a.id
        for a in db.scalars(select(Announcement))
        if state_of(a) == "active" and can_view_audience(user, audience(a))
    }
    res = login_as(email).get("/api/announcements", params={"limit": 100}).json()
    assert {a["id"] for a in res["items"]} == expected


def test_cse_student_feed(login_as):
    titles = set(feed_titles(login_as(STUDENT_CSE)))
    assert {EVERYONE, BTECH_WIDE, CSE_SEM3} <= titles
    assert not titles & {DRAFT, MBA, BCA_SEM1, SCHEDULED, EXPIRED}


def test_bca_student_feed(login_as):
    titles = set(feed_titles(login_as(STUDENT_BCA)))
    assert {EVERYONE, BCA_SEM1} <= titles
    assert not titles & {BTECH_WIDE, CSE_SEM3, MBA}


def test_feed_requires_sign_in(client):
    assert client.get("/api/announcements").status_code == 401


def test_hidden_announcements_return_404(login_as, db):
    c = login_as(STUDENT_CSE)
    missing = c.get("/api/announcements/999999").json()
    for title in (MBA, DRAFT, SCHEDULED, EXPIRED):
        res = c.get(f"/api/announcements/{by_title(db, title).id}")
        assert res.status_code == 404 and res.json() == missing


# --- Publishing rights ---------------------------------------------------------------


@pytest.mark.parametrize("email", [STUDENT_CSE, STUDENT_BCA])
def test_students_cannot_publish_or_manage(login_as, db, ids, email):
    c = login_as(email)
    assert new(c, program_id=ids.program("BCA")).status_code == 403
    assert c.get("/api/announcements/manage").status_code == 403
    target = by_title(db, BCA_SEM1 if email == STUDENT_BCA else CSE_SEM3)
    assert c.patch(f"/api/announcements/{target.id}", json={"title": "Changed"}).status_code == 403
    assert c.patch(f"/api/announcements/{target.id}", json={"status": "archived"}).status_code == 403


def test_faculty_publish_within_scope(login_as, ids):
    c = login_as(FACULTY_CSE)
    res = new(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE"), semester_id=ids.sem("BTECH", 3))
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["state"] == "active" and body["author"]["full_name"] == "Farhan CSE Faculty"
    assert body["publish_at"] is not None and body["can_manage"] is True
    assert body["id"] in [a["id"] for a in login_as(STUDENT_CSE).get("/api/announcements", params={"limit": 100}).json()["items"]]
    assert body["id"] not in [a["id"] for a in login_as(STUDENT_ECE).get("/api/announcements", params={"limit": 100}).json()["items"]]


@pytest.mark.parametrize(
    "target",
    [
        {},  # everyone – admins only
        {"program": "BTECH"},  # program-wide – not covered by a CSE-only assignment
        {"program": "BTECH", "branch": "ECE"},
        {"program": "MBA"},
    ],
)
def test_faculty_cannot_publish_outside_scope(login_as, ids, target):
    fields = {}
    if "program" in target:
        fields["program_id"] = ids.program(target["program"])
    if "branch" in target:
        fields["branch_id"] = ids.branch(target["program"], target["branch"])
    assert new(login_as(FACULTY_CSE), **fields).status_code == 403


def test_admin_can_publish_to_everyone(login_as):
    res = new(login_as(ADMIN), title="Everyone test notice")
    assert res.status_code == 201 and res.json()["program"] is None
    assert "Everyone test notice" in feed_titles(login_as(STUDENT_MBA))


def test_faculty_cannot_edit_announcements_they_dont_manage(login_as, db):
    c = login_as(FACULTY_CSE)
    btech_wide = by_title(db, BTECH_WIDE).id  # visible, not manageable
    assert c.get(f"/api/announcements/{btech_wide}").json()["can_manage"] is False
    assert c.patch(f"/api/announcements/{btech_wide}", json={"title": "Changed title"}).status_code == 403
    assert c.patch(f"/api/announcements/{by_title(db, MBA).id}", json={"title": "Changed title"}).status_code == 404


def test_faculty_cannot_move_announcement_out_of_scope(login_as, ids):
    c = login_as(FACULTY_CSE)
    a = new(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE")).json()
    assert c.patch(f"/api/announcements/{a['id']}", json={"program_id": None, "branch_id": None}).status_code == 403
    assert c.patch(f"/api/announcements/{a['id']}", json={"branch_id": ids.branch("BTECH", "ECE")}).status_code == 403


def test_manage_list_is_scoped(login_as):
    titles = {a["title"] for a in login_as(FACULTY_CSE).get("/api/announcements/manage", params={"limit": 100}).json()["items"]}
    assert {CSE_SEM3, DRAFT} <= titles
    assert not titles & {EVERYONE, BTECH_WIDE, MBA, BCA_SEM1}

    admin_titles = {a["title"] for a in login_as(ADMIN).get("/api/announcements/manage", params={"limit": 100}).json()["items"]}
    assert {EVERYONE, DRAFT, SCHEDULED, EXPIRED, MBA} <= admin_titles


@pytest.mark.parametrize(
    "state,title", [("draft", DRAFT), ("scheduled", SCHEDULED), ("expired", EXPIRED), ("active", EVERYONE)]
)
def test_manage_list_state_filter(login_as, state, title):
    items = login_as(ADMIN).get("/api/announcements/manage", params={"state": state, "limit": 100}).json()["items"]
    assert title in {a["title"] for a in items}
    assert all(a["state"] == state for a in items)


# --- Timing ---------------------------------------------------------------------------


def test_scheduled_announcements_appear_only_after_publish_time(login_as, ids):
    c = login_as(ADMIN)
    a = new(c, title="Future notice", program_id=ids.program("BCA"), publish_at=iso(now() + timedelta(days=2))).json()
    assert a["state"] == "scheduled"
    student = login_as(STUDENT_BCA)
    assert "Future notice" not in feed_titles(student)
    assert student.get(f"/api/announcements/{a['id']}").status_code == 404

    c.patch(f"/api/announcements/{a['id']}", json={"publish_at": iso(now() - timedelta(minutes=1))})
    assert "Future notice" in feed_titles(student)


def test_expired_announcements_leave_the_feed(login_as, ids):
    c = login_as(ADMIN)
    a = new(c, title="Short-lived notice", program_id=ids.program("BCA"), expires_at=iso(now() + timedelta(hours=1))).json()
    student = login_as(STUDENT_BCA)
    assert "Short-lived notice" in feed_titles(student)

    # Simulate time passing by moving both times into the past (archived check is skipped for past expiry on drafts).
    from app.db import SessionLocal

    with SessionLocal() as db:
        row = db.get(Announcement, a["id"])
        row.publish_at = now() - timedelta(days=2)
        row.expires_at = now() - timedelta(days=1)
        db.commit()
    assert "Short-lived notice" not in feed_titles(student)
    assert c.get(f"/api/announcements/{a['id']}").json()["state"] == "expired"


@pytest.mark.parametrize(
    "fields,message",
    [
        ({"publish_at": "2030-01-02T00:00:00Z", "expires_at": "2030-01-01T00:00:00Z"}, "after the publish time"),
        ({"expires_at": "2020-01-01T00:00:00Z"}, "already passed"),
        ({"publish_at": "2030-01-01T09:00:00"}, "timezone"),
    ],
)
def test_invalid_times_are_rejected(login_as, ids, fields, message):
    res = new(login_as(ADMIN), program_id=ids.program("BCA"), **fields)
    assert res.status_code == 422
    assert message in str(res.json()["detail"])


def test_draft_publish_and_archive_flow(login_as, ids):
    c = login_as(FACULTY_MBA)
    a = new(c, title="MBA draft notice", program_id=ids.program("MBA"), status="draft").json()
    assert a["state"] == "draft" and a["publish_at"] is None
    student = login_as(STUDENT_MBA)
    assert "MBA draft notice" not in feed_titles(student)

    published = c.patch(f"/api/announcements/{a['id']}", json={"status": "published"}).json()
    assert published["state"] == "active" and published["publish_at"] is not None
    assert published["updated_by"]["full_name"] == "Meera MBA Faculty"
    assert "MBA draft notice" in feed_titles(student)

    archived = c.patch(f"/api/announcements/{a['id']}", json={"status": "archived"}).json()
    assert archived["state"] == "archived"
    assert "MBA draft notice" not in feed_titles(student)
    assert student.get(f"/api/announcements/{a['id']}").status_code == 404
    assert c.get(f"/api/announcements/{a['id']}").status_code == 200  # managers can still open it


# --- Input safety ---------------------------------------------------------------------


def test_body_is_stored_as_plain_text(login_as, ids):
    body = "<script>alert(1)</script>\nLine two"
    a = new(login_as(ADMIN), program_id=ids.program("BCA"), body=body).json()
    assert a["body"] == body  # returned verbatim; the frontend renders it as text, never HTML


def test_protected_fields_are_rejected(login_as, db):
    target = by_title(db, EVERYONE).id
    c = login_as(ADMIN)
    for payload in ({"author_id": 1}, {"state": "active"}, {"created_at": "2020-01-01T00:00:00Z"}):
        assert c.patch(f"/api/announcements/{target}", json=payload).status_code == 422
    assert new(c, author_id=5).status_code == 422
    assert c.patch(f"/api/announcements/{target}", json={"title": None}).status_code == 422


def test_admin_can_delete_archived_announcements_only(login_as, ids):
    admin = login_as(ADMIN)
    a = new(admin, title="To be deleted", program_id=ids.program("BCA")).json()
    assert login_as(FACULTY_MBA).delete(f"/api/announcements/{a['id']}").status_code == 403
    assert admin.delete(f"/api/announcements/{a['id']}").status_code == 409  # must archive first
    admin.patch(f"/api/announcements/{a['id']}", json={"status": "archived"})
    assert admin.delete(f"/api/announcements/{a['id']}").status_code == 204
    assert admin.get(f"/api/announcements/{a['id']}").status_code == 404
