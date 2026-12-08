"""Milestone 3: document library authorization, filtering and file safety."""

import itertools
from pathlib import Path

import pytest
from sqlalchemy import select

from app.auth.scope import can_manage, can_view
from app.config import get_settings
from app.demo_documents import make_pdf
from app.models import Document, DocumentStatus, User
from app.services.documents import scope_of
from app.services.storage import LocalFileStorage, StorageError
from tests.conftest import (
    ADMIN,
    FACULTY_CSE,
    FACULTY_MBA,
    STUDENT_BCA,
    STUDENT_CSE,
    STUDENT_ECE,
    STUDENT_MBA,
    UPLOAD_DIR,
)

PDF = make_pdf(["test file"])
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
_n = itertools.count()


def stored_files() -> set[Path]:
    return {p for p in UPLOAD_DIR.rglob("*") if p.is_file()} if UPLOAD_DIR.exists() else set()


def upload(client, *, filename="notes.pdf", content=PDF, **meta):
    data = {"title": f"Test document {next(_n)}", "category": "notes", "academic_year": "2025-26"} | {
        k: str(v) for k, v in meta.items() if v is not None
    }
    return client.post("/api/documents", data=data, files={"file": (filename, content, "application/octet-stream")})


def doc_by_title(db, title: str) -> Document:
    return db.scalar(select(Document).where(Document.title == title))


def listed_ids(client, **params) -> list[int]:
    res = client.get("/api/documents", params={"limit": 100} | params)
    assert res.status_code == 200, res.text
    return [d["id"] for d in res.json()["items"]]


DS_PYQ = "[Demo] Data Structures – 2024 question paper"
DS_ASSIGN = "[Demo] Digital Logic Design – assignment 2"
DATESHEET = "[Demo] B.Tech end-semester datesheet"
ECE_PYQ = "[Demo] Signals and Systems – 2024 question paper"
DBMS = "[Demo] DBMS syllabus"
ARCHIVED = "[Demo] Data Structures – old notes (archived)"
MBA_FIN = "[Demo] Investment Analysis – case study assignment"
BCA_PYQ = "[Demo] Programming in C – 2024 question paper"


# --- Upload permissions ------------------------------------------------------------


def test_unauthenticated_upload_is_rejected(client, ids):
    assert upload(client, program_id=ids.program("BCA")).status_code == 401


@pytest.mark.parametrize("email", [STUDENT_CSE, STUDENT_BCA])
def test_students_cannot_upload_and_nothing_is_stored(login_as, ids, email):
    before = stored_files()
    res = upload(login_as(email), program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE"))
    assert res.status_code == 403
    assert stored_files() == before


def test_faculty_uploads_within_scope(login_as, ids, db):
    res = upload(
        login_as(FACULTY_CSE),
        filename="Linked lists.pdf",
        program_id=ids.program("BTECH"),
        branch_id=ids.branch("BTECH", "CSE"),
        semester_id=ids.sem("BTECH", 3),
        description="Week 4",
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["original_filename"] == "Linked lists.pdf"
    assert body["uploaded_by"]["full_name"] == "Farhan CSE Faculty"
    assert body["can_manage"] is True and body["size_bytes"] == len(PDF) and body["mime_type"] == "application/pdf"
    assert "storage_key" not in body  # filesystem details are never exposed

    doc = db.get(Document, body["id"])
    path = LocalFileStorage(UPLOAD_DIR).path_for(doc.storage_key)
    assert path.read_bytes() == PDF
    assert "Linked" not in path.name  # stored under a generated name


@pytest.mark.parametrize(
    "scope",
    [
        {"program": "BTECH"},  # program-wide: not covered by a CSE-only assignment
        {"program": "BTECH", "branch": "ECE"},
        {"program": "MBA"},
    ],
)
def test_faculty_cannot_upload_outside_scope(login_as, ids, scope):
    before = stored_files()
    res = upload(
        login_as(FACULTY_CSE),
        program_id=ids.program(scope["program"]),
        branch_id=ids.branch(scope["program"], scope["branch"]) if "branch" in scope else None,
    )
    assert res.status_code == 403
    assert stored_files() == before


def test_admin_can_upload_anywhere(login_as, ids):
    admin = login_as(ADMIN)
    assert upload(admin, program_id=ids.program("MBA")).status_code == 201
    assert upload(admin, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "ME")).status_code == 201


def test_subject_fills_in_branch_and_semester(login_as, db, ids):
    from app.models import Subject

    cs301 = db.scalar(select(Subject).where(Subject.code == "CS301"))
    res = upload(login_as(FACULTY_CSE), program_id=ids.program("BTECH"), subject_id=cs301.id)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["branch"]["code"] == "CSE" and body["semester"]["number"] == 3 and body["subject"]["code"] == "CS301"


def test_subject_must_match_scope(login_as, db, ids):
    from app.models import Subject

    cs301 = db.scalar(select(Subject).where(Subject.code == "CS301"))
    admin = login_as(ADMIN)
    wrong_sem = upload(admin, program_id=ids.program("BTECH"), semester_id=ids.sem("BTECH", 4), subject_id=cs301.id)
    assert wrong_sem.status_code == 422
    wrong_program = upload(admin, program_id=ids.program("BCA"), subject_id=cs301.id)
    assert wrong_program.status_code == 422


@pytest.mark.parametrize(
    "meta,message",
    [
        ({"academic_year": "2025-27"}, "academic_year"),
        ({"academic_year": "25-26"}, "academic_year"),
        ({"category": "secret"}, "category"),
        ({"title": "x"}, "title"),
    ],
)
def test_invalid_metadata_is_rejected(login_as, ids, meta, message):
    res = upload(login_as(ADMIN), program_id=ids.program("BCA"), **meta)
    assert res.status_code == 422
    assert message in res.json()["detail"]


# --- File safety ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "filename",
    [
        "../../etc/passwd.pdf",
        "..\\..\\windows\\win.pdf",
        "/absolute/path.pdf",
        "..",
        "noextension",
        "virus.exe",
        "report.pdf.exe",
        "script.html",
        "CON.pdf",
    ],
)
def test_unsafe_filenames_are_rejected_and_nothing_is_stored(login_as, ids, filename):
    before = stored_files()
    res = upload(login_as(ADMIN), filename=filename, program_id=ids.program("BCA"))
    assert res.status_code == 422, res.text
    assert stored_files() == before


# HTTP clients percent-encode or strip some characters before they reach the
# server, so these are checked directly against the sanitizer.
@pytest.mark.parametrize(
    "raw",
    ["C:\\temp\\x.pdf", "evil\x00.pdf", "a/b.pdf", "..\\x.pdf", ".", "  ", "", None, "nul.txt", "file.PHP", "x."],
)
def test_sanitizer_rejects_unsafe_names(raw):
    from app.services.files import FileValidationError, sanitize_filename

    with pytest.raises(FileValidationError):
        sanitize_filename(raw)


@pytest.mark.parametrize(
    "raw,clean,ext",
    [
        ('Unit 1: "Intro" <final>.PDF', "Unit 1_ _Intro_ _final_.PDF", "pdf"),
        ("  spaced   out .docx ", "spaced out .docx", "docx"),
        ("tab\there.txt", "tabhere.txt", "txt"),
        ("Notes..v2.pdf", "Notes..v2.pdf", "pdf"),
        ("a" * 300 + ".pdf", "a" * 196 + ".pdf", "pdf"),
    ],
)
def test_sanitizer_cleans_harmless_names(raw, clean, ext):
    from app.services.files import sanitize_filename

    assert sanitize_filename(raw) == (clean, ext)


@pytest.mark.parametrize(
    "filename,content",
    [
        ("fake.pdf", PNG),  # PNG pretending to be a PDF
        ("fake.png", PDF),
        ("fake.docx", PDF),
        ("binary.txt", b"hello\x00world"),
        ("latin1.txt", "café".encode("latin-1") + b" more text here"),
        ("empty.pdf", b""),
    ],
)
def test_content_must_match_the_extension(login_as, ids, filename, content):
    before = stored_files()
    res = upload(login_as(ADMIN), filename=filename, content=content, program_id=ids.program("BCA"))
    assert res.status_code == 422, res.text
    assert stored_files() == before


def test_odd_but_harmless_names_are_cleaned(login_as, ids):
    res = upload(login_as(ADMIN), filename="Unit 1: <final>.PDF", program_id=ids.program("BCA"))
    assert res.status_code == 201, res.text
    assert res.json()["original_filename"] == "Unit 1_ _final_.PDF"
    assert res.json()["file_ext"] == "pdf"

    res = upload(login_as(ADMIN), filename="नोट्स.txt", content="नमस्ते".encode(), program_id=ids.program("BCA"))
    assert res.status_code == 201, res.text


def test_oversized_upload_is_rejected(login_as, ids):
    settings = get_settings()
    original = settings.max_upload_mb
    settings.max_upload_mb = 1
    try:
        before = stored_files()
        big = PDF + b"0" * (2 * 1024 * 1024)
        res = upload(login_as(ADMIN), content=big, program_id=ids.program("BCA"))
        assert res.status_code == 413
        assert stored_files() == before
    finally:
        settings.max_upload_mb = original


def test_storage_enforces_size_while_streaming_and_cleans_up(tmp_path):
    import io

    from app.services.storage import FileTooLarge

    storage = LocalFileStorage(tmp_path)
    with pytest.raises(FileTooLarge):
        storage.save(io.BytesIO(b"x" * 5000), "txt", max_bytes=1000)
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


@pytest.mark.parametrize("key", ["../../secret.txt", "..\\x.pdf", "abc.pdf", "0" * 32 + ".pdf/../../x", ""])
def test_storage_rejects_crafted_keys(tmp_path, key):
    with pytest.raises(StorageError):
        LocalFileStorage(tmp_path).path_for(key)


# --- Listing and visibility ------------------------------------------------------------


ALL_USERS = [ADMIN, FACULTY_CSE, FACULTY_MBA, STUDENT_CSE, STUDENT_ECE, STUDENT_MBA, STUDENT_BCA]


@pytest.mark.parametrize("email", ALL_USERS)
def test_listing_matches_the_central_scope_rules(login_as, db, email):
    """The SQL list filter must agree exactly with can_view / can_manage."""
    user = db.scalar(select(User).where(User.email == email))
    docs = db.scalars(select(Document)).all()
    c = login_as(email)

    expected_published = {d.id for d in docs if d.status == DocumentStatus.PUBLISHED and can_view(user, scope_of(d))}
    assert set(listed_ids(c)) == expected_published

    expected_archived = {d.id for d in docs if d.status == DocumentStatus.ARCHIVED and can_manage(user, scope_of(d))}
    assert set(listed_ids(c, status="archived")) == expected_archived


def test_cse_student_sees_their_material_only(login_as, db):
    ids = set(listed_ids(login_as(STUDENT_CSE)))
    assert {doc_by_title(db, DS_PYQ).id, doc_by_title(db, DATESHEET).id} <= ids
    for hidden in (ECE_PYQ, DBMS, ARCHIVED, MBA_FIN, BCA_PYQ):
        assert doc_by_title(db, hidden).id not in ids


def test_bca_student_sees_only_bca(login_as, db, ids):
    docs = login_as(STUDENT_BCA).get("/api/documents", params={"limit": 100}).json()["items"]
    assert docs and all(d["program"]["code"] == "BCA" for d in docs)
    assert all(d["can_manage"] is False for d in docs)


def test_students_cannot_list_archived(login_as):
    assert listed_ids(login_as(STUDENT_CSE), status="archived") == []


def test_search_and_filters_combine(login_as, db, ids):
    c = login_as(STUDENT_CSE)
    assert listed_ids(c, q="data structures", category="pyq") == [doc_by_title(db, DS_PYQ).id]
    assert listed_ids(c, q="DATA", academic_year="2024-25") == [doc_by_title(db, DS_PYQ).id]
    assert listed_ids(c, q="cs302") == [doc_by_title(db, DS_ASSIGN).id]  # subject code
    assert listed_ids(c, category="datesheet", semester_id=ids.sem("BTECH", 3)) == []  # datesheet is all-semester
    # Filtering for something outside your scope returns nothing rather than leaking it.
    assert listed_ids(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "ECE")) == []
    assert listed_ids(c, program_id=ids.program("MBA")) == []


def test_file_type_filter_and_like_wildcards(login_as):
    c = login_as(ADMIN)
    text_docs = c.get("/api/documents", params={"file_type": "text", "limit": 100}).json()["items"]
    assert text_docs and all(d["file_ext"] == "txt" for d in text_docs)
    # % and _ are matched literally: as wildcards, "d%a" would match "Data Structures".
    assert listed_ids(c, q="d%a") == []
    assert listed_ids(c, q="d_ta") == []
    assert c.get("/api/documents", params={"file_type": "exe"}).status_code == 422


def test_sorting_and_pagination(login_as):
    c = login_as(ADMIN)
    newest = listed_ids(c, sort="newest")
    oldest = listed_ids(c, sort="oldest")
    assert newest == list(reversed(oldest))
    titles = [d["title"].lower() for d in c.get("/api/documents", params={"sort": "title", "limit": 100}).json()["items"]]
    assert titles == sorted(titles)

    page = c.get("/api/documents", params={"limit": 2, "offset": 2}).json()
    assert page["total"] == len(newest) and [d["id"] for d in page["items"]] == newest[2:4]


# --- Detail and download: guessed IDs don't bypass authorization ----------------------------


def test_guessed_ids_return_404_like_missing_documents(login_as, db):
    c = login_as(STUDENT_CSE)
    hidden = doc_by_title(db, ECE_PYQ).id
    missing = c.get("/api/documents/999999")
    for path in (f"/api/documents/{hidden}", f"/api/documents/{hidden}/download"):
        res = c.get(path)
        assert res.status_code == 404
        assert res.json() == missing.json()


def test_archived_documents_hidden_from_students_but_not_managers(login_as, db):
    archived = doc_by_title(db, ARCHIVED).id
    assert login_as(STUDENT_CSE).get(f"/api/documents/{archived}").status_code == 404
    assert login_as(STUDENT_CSE).get(f"/api/documents/{archived}/download").status_code == 404
    assert login_as(FACULTY_CSE).get(f"/api/documents/{archived}").status_code == 200


def test_authorized_download(login_as, db):
    doc = doc_by_title(db, DS_PYQ)
    res = login_as(STUDENT_CSE).get(f"/api/documents/{doc.id}/download")
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF-")
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["content-disposition"].startswith("attachment;")
    assert doc.original_filename in res.headers["content-disposition"]
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in res.headers["cache-control"]


def test_download_requires_sign_in(client, db):
    assert client.get(f"/api/documents/{doc_by_title(db, DS_PYQ).id}/download").status_code == 401


def test_download_of_missing_file_is_reported(login_as, ids, db):
    admin = login_as(ADMIN)
    body = upload(admin, program_id=ids.program("BCA")).json()
    LocalFileStorage(UPLOAD_DIR).delete(db.get(Document, body["id"]).storage_key)
    assert admin.get(f"/api/documents/{body['id']}/download").status_code == 410


# --- Edit, archive, restore, delete --------------------------------------------------------


@pytest.mark.parametrize(
    "method,suffix,payload",
    [("PATCH", "", {"title": "Hacked title"}), ("POST", "/archive", None), ("POST", "/restore", None), ("DELETE", "", None)],
)
def test_students_cannot_change_documents(login_as, db, method, suffix, payload):
    doc = doc_by_title(db, DS_PYQ)
    res = login_as(STUDENT_CSE).request(method, f"/api/documents/{doc.id}{suffix}", json=payload)
    assert res.status_code == 403
    db.refresh(doc)
    assert doc.title == DS_PYQ and doc.status == DocumentStatus.PUBLISHED


def test_faculty_manage_own_scope(login_as, db, ids):
    c = login_as(FACULTY_CSE)
    doc_id = upload(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE"), semester_id=ids.sem("BTECH", 3)).json()["id"]

    res = c.patch(f"/api/documents/{doc_id}", json={"title": "Renamed notes", "semester_id": ids.sem("BTECH", 4)})
    assert res.status_code == 200, res.text
    assert res.json()["title"] == "Renamed notes" and res.json()["semester"]["number"] == 4
    assert res.json()["updated_by"]["full_name"] == "Farhan CSE Faculty"

    archived = c.post(f"/api/documents/{doc_id}/archive")
    assert archived.status_code == 200 and archived.json()["status"] == "archived"
    assert doc_id not in listed_ids(login_as(STUDENT_CSE))
    assert c.post(f"/api/documents/{doc_id}/restore").json()["status"] == "published"


def test_faculty_cannot_manage_out_of_scope_documents(login_as, db, ids):
    c = login_as(FACULTY_CSE)
    datesheet = doc_by_title(db, DATESHEET).id  # visible (program-wide) but not manageable
    assert c.get(f"/api/documents/{datesheet}").json()["can_manage"] is False
    assert c.patch(f"/api/documents/{datesheet}", json={"title": "Changed title"}).status_code == 403
    assert c.post(f"/api/documents/{datesheet}/archive").status_code == 403

    ece = doc_by_title(db, ECE_PYQ).id  # not even visible
    assert c.patch(f"/api/documents/{ece}", json={"title": "Changed title"}).status_code == 404
    assert c.post(f"/api/documents/{ece}/archive").status_code == 404

    mba = doc_by_title(db, MBA_FIN).id
    assert login_as(FACULTY_MBA).post(f"/api/documents/{mba}/archive").status_code == 200
    assert login_as(FACULTY_MBA).post(f"/api/documents/{mba}/restore").status_code == 200
    assert c.post(f"/api/documents/{mba}/archive").status_code == 404


def test_faculty_cannot_move_a_document_out_of_scope(login_as, ids):
    c = login_as(FACULTY_CSE)
    doc_id = upload(c, program_id=ids.program("BTECH"), branch_id=ids.branch("BTECH", "CSE")).json()["id"]
    assert c.patch(f"/api/documents/{doc_id}", json={"branch_id": ids.branch("BTECH", "ECE")}).status_code == 403
    assert c.patch(f"/api/documents/{doc_id}", json={"branch_id": None}).status_code == 403  # program-wide
    assert c.get(f"/api/documents/{doc_id}").json()["branch"]["code"] == "CSE"


def test_protected_fields_cannot_be_edited(login_as, db):
    doc = doc_by_title(db, DS_PYQ)
    c = login_as(ADMIN)
    for payload in ({"storage_key": "x"}, {"status": "archived"}, {"uploaded_by_id": 1}, {"size_bytes": 1}):
        assert c.patch(f"/api/documents/{doc.id}", json=payload).status_code == 422
    assert c.patch(f"/api/documents/{doc.id}", json={"title": None}).status_code == 422


def test_admin_delete_requires_archive_and_removes_file(login_as, ids, db):
    admin = login_as(ADMIN)
    doc_id = upload(admin, program_id=ids.program("BCA")).json()["id"]
    path = LocalFileStorage(UPLOAD_DIR).path_for(db.get(Document, doc_id).storage_key)

    assert login_as(FACULTY_CSE).delete(f"/api/documents/{doc_id}").status_code == 403
    assert admin.delete(f"/api/documents/{doc_id}").status_code == 409
    admin.post(f"/api/documents/{doc_id}/archive")
    assert admin.delete(f"/api/documents/{doc_id}").status_code == 204
    assert not path.exists()
    assert admin.get(f"/api/documents/{doc_id}").status_code == 404


# --- Filter options ------------------------------------------------------------------------


def test_options_are_limited_to_the_users_scope(login_as):
    student = login_as(STUDENT_CSE).get("/api/documents/options").json()
    assert [p["code"] for p in student["programs"]] == ["BTECH"]
    assert [b["code"] for b in student["programs"][0]["branches"]] == ["CSE"]
    assert [s["number"] for s in student["programs"][0]["semesters"]] == [3]
    assert {s["code"] for s in student["subjects"]} == {"CS301", "CS302"}
    assert "2024-25" in student["academic_years"] and "2023-24" not in student["academic_years"]  # archived-only year

    faculty = login_as(FACULTY_CSE).get("/api/documents/options").json()
    assert [p["code"] for p in faculty["programs"]] == ["BTECH"]
    assert [b["code"] for b in faculty["programs"][0]["branches"]] == ["CSE"]
    assert len(faculty["programs"][0]["semesters"]) == 8
    assert faculty["programs"][0]["manage_all_branches"] is False  # CSE only
    assert faculty["programs"][0]["manage_all_semesters"] is True
    mba = login_as(FACULTY_MBA).get("/api/documents/options").json()["programs"][0]
    assert mba["manage_all_branches"] is True and mba["manage_all_semesters"] is True
    assert student["programs"][0]["manage_all_branches"] is False

    admin = login_as(ADMIN).get("/api/documents/options").json()
    assert {p["code"] for p in admin["programs"]} == {"BTECH", "MBA", "BCA"}
    assert admin["upload"]["max_bytes"] == get_settings().max_upload_mb * 1024 * 1024
    assert "pdf" in admin["upload"]["extensions"] and "exe" not in admin["upload"]["extensions"]


def test_timestamps_are_returned_as_utc_with_timezone(login_as):
    """SQLite drops timezones; the API must still send unambiguous UTC times."""
    from datetime import datetime, timezone

    doc = login_as(ADMIN).get("/api/documents", params={"limit": 1}).json()["items"][0]
    for field in ("created_at", "updated_at"):
        assert doc[field].endswith("Z") or doc[field].endswith("+00:00"), doc[field]
        assert datetime.fromisoformat(doc[field]).tzinfo is not None
    user = login_as(ADMIN).get("/api/auth/me").json()
    assert datetime.fromisoformat(user["created_at"]).utcoffset() == timezone.utc.utcoffset(None)
