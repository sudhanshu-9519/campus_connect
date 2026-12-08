"""Milestone 5: security hardening and regression checks."""

import io
import re
import zipfile
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import Settings
from app.demo_documents import make_pdf
from app.main import ConfigurationError, app, create_app
from app.models import Branch, Document, User, UserSession
from app.models.base import utcnow
from tests.conftest import ADMIN, CSRF, FACULTY_CSE, STUDENT_CSE, UPLOAD_DIR

PUBLIC = {("GET", "/api/health"), ("POST", "/api/auth/login"), ("POST", "/api/auth/logout")}


def api_routes():
    """Every API route, read from the OpenAPI schema (independent of FastAPI's
    internal router structure)."""
    for path, ops in app.openapi()["paths"].items():
        if path.startswith("/api/"):
            for method in ops:
                yield method.upper(), path


ALL_ROUTES = sorted(set(api_routes()))
assert len(ALL_ROUTES) > 30, "route inventory looks incomplete"


def concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


# --- Route inventory: nothing is accidentally public ---------------------------------


@pytest.mark.parametrize("method,path", sorted(set(ALL_ROUTES) - PUBLIC))
def test_every_non_public_route_requires_sign_in(client, method, path):
    res = client.request(method, concrete(path), json={})
    assert res.status_code == 401, f"{method} {path} -> {res.status_code}"


STAFF_OR_ADMIN = sorted(
    (m, p)
    for m, p in ALL_ROUTES
    if p.startswith("/api/admin/")
    or (p.startswith("/api/documents") and m in {"POST", "PATCH", "DELETE"})
    or (p.startswith("/api/announcements") and (m in {"POST", "PATCH"} or p.endswith("/manage")))
    or p == "/api/directory/me"
)


@pytest.mark.parametrize("method,path", STAFF_OR_ADMIN)
def test_students_are_refused_on_every_staff_or_admin_route(login_as, method, path):
    res = login_as(STUDENT_CSE).request(method, concrete(path), json={})
    assert res.status_code == 403, f"{method} {path} -> {res.status_code}"


@pytest.mark.parametrize("method,path", sorted(p for p in STAFF_OR_ADMIN if p[1].startswith("/api/admin/")))
def test_faculty_are_refused_on_every_admin_route(login_as, method, path):
    res = login_as(FACULTY_CSE).request(method, concrete(path), json={})
    assert res.status_code == 403, f"{method} {path} -> {res.status_code}"


# --- Security headers and error responses ---------------------------------------------


def test_security_headers_on_api_responses(client, login_as):
    for res in (client.get("/api/health"), client.get("/api/auth/me")):
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"
        assert res.headers["referrer-policy"] == "no-referrer"
        assert "default-src 'none'" in res.headers["content-security-policy"]
        assert res.headers["cache-control"] == "no-store"


def test_download_keeps_its_own_cache_header(login_as, db):
    doc = db.scalar(select(Document).where(Document.title.like("%Data Structures – 2024%")))
    res = login_as(STUDENT_CSE).get(f"/api/documents/{doc.id}/download")
    assert res.headers["cache-control"] == "private, no-store"


def test_unexpected_errors_return_json_without_details():
    test_app = create_app()

    @test_app.get("/api/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    res = TestClient(test_app, raise_server_exceptions=False).get("/api/boom")
    assert res.status_code == 500
    assert res.headers["content-type"].startswith("application/json")
    assert "secret" not in res.text and "Traceback" not in res.text


# --- Production configuration -----------------------------------------------------------


def test_production_refuses_unsafe_settings():
    with pytest.raises(ConfigurationError) as e:
        create_app(Settings(environment="production", cookie_secure=False))
    assert "CC_COOKIE_SECURE" in str(e.value) and "CC_CORS_ORIGINS" in str(e.value)


def test_production_hides_api_docs():
    prod = create_app(Settings(environment="production", cookie_secure=True, cors_origins="https://campus.example.edu"))
    c = TestClient(prod)
    assert c.get("/docs").status_code == 404
    assert c.get("/openapi.json").status_code == 404
    assert c.get("/api/health").status_code == 200


def test_development_keeps_api_docs(client):
    assert client.get("/docs").status_code == 200


# --- Sessions ------------------------------------------------------------------------------


def test_stale_sessions_are_purged_on_sign_in(login_as, db):
    user = db.scalar(select(User).where(User.email == STUDENT_CSE))
    live = login_as(STUDENT_CSE)
    db.add_all(
        [
            UserSession(user_id=user.id, token_hash="a" * 64, expires_at=utcnow() - timedelta(hours=1)),
            UserSession(user_id=user.id, token_hash="b" * 64, expires_at=utcnow() + timedelta(hours=1), revoked_at=utcnow()),
        ]
    )
    db.commit()
    login_as(ADMIN)  # any sign-in triggers the clean-up
    db.expire_all()
    hashes = set(db.scalars(select(UserSession.token_hash)))
    assert "a" * 64 not in hashes and "b" * 64 not in hashes
    assert live.get("/api/auth/me").status_code == 200  # live sessions untouched
    assert db.scalar(select(func.count()).select_from(UserSession).where(UserSession.revoked_at.is_not(None))) == 0


# --- Uploads: Office files must really be Office files ---------------------------------------


def make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def stored_files():
    return {p for p in UPLOAD_DIR.rglob("*") if p.is_file()}


def upload(c, ids, filename, content):
    return c.post(
        "/api/documents",
        data={"title": "Office check", "category": "notes", "academic_year": "2025-26", "program_id": str(ids.program("BCA"))},
        files={"file": (filename, content, "application/octet-stream")},
    )


@pytest.mark.parametrize(
    "filename,content",
    [
        ("renamed.docx", make_zip({"photo.jpg": b"not office"})),
        ("wrong-kind.docx", make_zip({"[Content_Types].xml": b"<x/>", "xl/workbook.xml": b"<x/>"})),
        ("truncated.pptx", b"PK\x03\x04" + b"\x00" * 100),
    ],
)
def test_fake_office_files_are_rejected_and_removed(login_as, ids, filename, content):
    before = stored_files()
    res = upload(login_as(ADMIN), ids, filename, content)
    assert res.status_code == 422, res.text
    assert stored_files() == before


def test_real_office_file_is_accepted(login_as, ids):
    docx = make_zip({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"<w:document/>"})
    assert upload(login_as(ADMIN), ids, "real.docx", docx).status_code == 201


# --- Search input ----------------------------------------------------------------------------


def test_user_search_treats_wildcards_literally(login_as):
    admin = login_as(ADMIN)
    assert admin.get("/api/admin/users", params={"q": "%"}).json()["total"] == 0
    assert admin.get("/api/admin/users", params={"q": "student_cse"}).json()["total"] == 0  # _ is not "any char"
    assert admin.get("/api/admin/users", params={"q": "student.cse"}).json()["total"] == 1


# --- Deactivated items don't block unrelated edits --------------------------------------------


@pytest.mark.usefixtures("isolated_db")
def test_existing_inactive_values_can_be_kept_but_not_newly_chosen(login_as, isolated_db):
    with isolated_db() as s:
        cse = s.scalar(select(Branch).where(Branch.code == "CSE"))
        student = s.scalar(select(User).where(User.email == STUDENT_CSE))
        btech_id, cse_id, student_id = cse.program_id, cse.id, student.id
        sem4 = next(x.id for x in cse.program.semesters if x.number == 4)
        sem1 = next(x.id for x in cse.program.semesters if x.number == 1)

    admin = login_as(ADMIN)
    fc = login_as(FACULTY_CSE)
    upload_form = {"title": "Before deactivation", "category": "notes", "academic_year": "2025-26",
                   "program_id": str(btech_id), "branch_id": str(cse_id), "semester_id": str(sem1)}
    pdf = {"file": ("a.pdf", make_pdf(["x"]), "application/pdf")}
    doc = fc.post("/api/documents", data=upload_form, files=pdf)
    assert doc.status_code == 201, doc.text
    announcement = fc.post("/api/announcements", json={"title": "CSE notice", "body": "Hi", "program_id": btech_id, "branch_id": cse_id})
    assert announcement.status_code == 201, announcement.text

    assert admin.patch(f"/api/admin/academics/branches/{cse_id}", json={"is_active": False}).status_code == 200

    # The CSE student can still be moved to semester 4 while staying in (inactive) CSE…
    res = admin.patch(f"/api/admin/users/{student_id}", json={"semester_id": sem4})
    assert res.status_code == 200, res.text
    assert res.json()["branch"]["code"] == "CSE" and res.json()["semester"]["number"] == 4

    # …but nobody new can be put into CSE, and the message says why.
    new = {"full_name": "New Person", "email": "new.cse@test.local", "password": "Valid@1234", "role": "student",
           "program_id": btech_id, "branch_id": cse_id, "semester_id": sem1}
    res = admin.post("/api/admin/users", json=new)
    assert res.status_code == 422 and "no longer active" in res.json()["detail"]

    # CSE faculty keep their (now partly inactive) assignment when edited.
    fac = admin.get("/api/admin/users", params={"q": "faculty.cse"}).json()["items"][0]
    keep = [{"program_id": btech_id, "branch_id": cse_id, "semester_id": None}]
    assert admin.patch(f"/api/admin/users/{fac['id']}", json={"full_name": "Farhan K", "assignments": keep}).status_code == 200

    # Content already in CSE can still be edited, including its semester…
    res = fc.patch(f"/api/documents/{doc.json()['id']}", json={"title": "After deactivation", "semester_id": sem4})
    assert res.status_code == 200, res.text
    assert res.json()["branch"]["code"] == "CSE" and res.json()["semester"]["number"] == 4
    res = fc.patch(f"/api/announcements/{announcement.json()['id']}", json={"semester_id": sem4})
    assert res.status_code == 200, res.text

    # …but no new upload can target the inactive branch.
    res = fc.post("/api/documents", data=upload_form, files=pdf)
    assert res.status_code == 422 and "no longer active" in res.json()["detail"]


# --- Demo reset only removes generated upload files --------------------------------------------


def test_reset_demo_only_deletes_storage_key_files(tmp_path):
    from app.reset_demo import _clear_uploads

    key = "ab" + "0" * 30 + ".pdf"
    (tmp_path / "ab").mkdir()
    (tmp_path / "ab" / key).write_bytes(b"x")
    (tmp_path / "ab" / "notes.txt").write_text("keep me")  # not a storage key
    (tmp_path / "cd").mkdir()
    (tmp_path / "cd" / key).write_bytes(b"x")  # key in the wrong fan-out folder: keep
    (tmp_path / "personal").mkdir()
    (tmp_path / "personal" / "photo.jpg").write_bytes(b"x")
    (tmp_path / "readme.md").write_text("keep")

    assert _clear_uploads(tmp_path) == 1
    remaining = sorted(str(p.relative_to(tmp_path)).replace("\\", "/") for p in tmp_path.rglob("*") if p.is_file())
    assert remaining == ["ab/notes.txt", f"cd/{key}", "personal/photo.jpg", "readme.md"]
