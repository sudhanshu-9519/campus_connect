"""Clearly labelled sample documents for local demos.

Every title starts with "[Demo]" and every file says "DEMO SAMPLE" so nobody
mistakes them for real academic material. Files are generated here (tiny
PDFs and text files) and stored through the normal storage service.
"""

import io
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Branch, Document, DocumentCategory, DocumentStatus, Program, Semester, Subject, User
from app.models.base import utcnow
from app.services.files import ALLOWED_TYPES
from app.services.storage import get_storage


def make_pdf(lines: list[str]) -> bytes:
    """Build a minimal, valid one-page PDF showing ``lines``."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    text = "BT /F1 14 Tf 72 760 Td 18 TL " + " ".join(f"({esc(line)}) Tj T*" for line in lines) + " ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text.encode("latin-1")),
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n%s\nendobj\n" % (i, body))
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref))
    return out.getvalue()


@dataclass(frozen=True)
class DemoDoc:
    title: str
    category: DocumentCategory
    year: str
    program: str
    branch: str | None
    semester: int | None
    subject: str | None
    uploader: str
    ext: str = "pdf"
    description: str | None = None
    archived: bool = False


DEMO_DOCS: list[DemoDoc] = [
    DemoDoc("[Demo] B.Tech end-semester datesheet", DocumentCategory.DATESHEET, "2025-26", "BTECH", None, None, None,
            "admin@campus.local", description="Exam dates for all B.Tech branches and semesters."),
    DemoDoc("[Demo] Engineering Mathematics I – unit 1 notes", DocumentCategory.NOTES, "2025-26", "BTECH", None, 1, "BT101",
            "admin@campus.local"),
    DemoDoc("[Demo] Data Structures – 2024 question paper", DocumentCategory.PYQ, "2024-25", "BTECH", "CSE", 3, "CS301",
            "faculty.cse@campus.local", description="End-semester paper, December 2024."),
    DemoDoc("[Demo] Data Structures – linked lists notes", DocumentCategory.NOTES, "2025-26", "BTECH", "CSE", 3, "CS301",
            "faculty.cse@campus.local", ext="txt"),
    DemoDoc("[Demo] Digital Logic Design – assignment 2", DocumentCategory.ASSIGNMENT, "2025-26", "BTECH", "CSE", 3, "CS302",
            "faculty.cse@campus.local"),
    DemoDoc("[Demo] DBMS syllabus", DocumentCategory.SYLLABUS, "2025-26", "BTECH", "CSE", 4, "CS401",
            "faculty.cse@campus.local"),
    DemoDoc("[Demo] Signals and Systems – 2024 question paper", DocumentCategory.PYQ, "2024-25", "BTECH", "ECE", 3, "EC301",
            "admin@campus.local"),
    DemoDoc("[Demo] Data Structures – old notes (archived)", DocumentCategory.NOTES, "2023-24", "BTECH", "CSE", 3, "CS301",
            "faculty.cse@campus.local", archived=True),
    DemoDoc("[Demo] MBA orientation notice", DocumentCategory.NOTICE, "2025-26", "MBA", None, None, None,
            "faculty.mba@campus.local"),
    DemoDoc("[Demo] Investment Analysis – case study assignment", DocumentCategory.ASSIGNMENT, "2025-26", "MBA", "FIN", 3, "MBA301",
            "faculty.mba@campus.local"),
    DemoDoc("[Demo] Consumer Behaviour – lecture notes", DocumentCategory.NOTES, "2025-26", "MBA", "MKT", 3, "MBA302",
            "faculty.mba@campus.local", ext="txt"),
    DemoDoc("[Demo] BCA programme syllabus", DocumentCategory.SYLLABUS, "2025-26", "BCA", None, None, None,
            "admin@campus.local"),
    DemoDoc("[Demo] Programming in C – 2024 question paper", DocumentCategory.PYQ, "2024-25", "BCA", None, 1, "BCA102",
            "admin@campus.local"),
]


def _content(d: DemoDoc) -> bytes:
    lines = ["DEMO SAMPLE - not real academic material", "", d.title, f"Academic year {d.year}"]
    if d.ext == "pdf":
        return make_pdf([line.replace("–", "-") for line in lines])
    return ("\n".join(lines) + "\n").encode("utf-8")


def seed_demo_documents(db: Session) -> int:
    if get_settings().environment.lower() == "production":
        raise RuntimeError("Refusing to create demo documents in production.")
    storage = get_storage()
    created = 0
    for d in DEMO_DOCS:
        program = db.scalar(select(Program).where(Program.code == d.program))
        uploader = db.scalar(select(User).where(User.email == d.uploader))
        if program is None or uploader is None:
            raise RuntimeError("Run the academic and demo-user seeds first.")
        branch_id = (
            db.scalar(select(Branch.id).where(Branch.program_id == program.id, Branch.code == d.branch)) if d.branch else None
        )
        semester_id = (
            db.scalar(select(Semester.id).where(Semester.program_id == program.id, Semester.number == d.semester))
            if d.semester
            else None
        )
        subject_id = (
            db.scalar(select(Subject.id).where(Subject.program_id == program.id, Subject.code == d.subject))
            if d.subject
            else None
        )

        doc = db.scalar(select(Document).where(Document.title == d.title, Document.program_id == program.id))
        if doc is not None and storage.exists(doc.storage_key):
            continue  # already seeded

        data = _content(d)
        stored = storage.save(io.BytesIO(data), d.ext, max_bytes=len(data))
        if doc is None:
            doc = Document(title=d.title, program_id=program.id)
            db.add(doc)
            created += 1
        else:
            storage.delete(doc.storage_key)
        filename = d.title.removeprefix("[Demo] ").replace("–", "-").replace(" ", "_") + f".{d.ext}"
        doc.description = d.description
        doc.category = d.category
        doc.academic_year = d.year
        doc.original_filename = filename
        doc.storage_key = stored.key
        doc.file_ext = d.ext
        doc.mime_type = ALLOWED_TYPES[d.ext].mime
        doc.size_bytes = stored.size_bytes
        doc.sha256 = stored.sha256
        doc.branch_id, doc.semester_id, doc.subject_id = branch_id, semester_id, subject_id
        doc.uploaded_by_id = uploader.id
        doc.status = DocumentStatus.ARCHIVED if d.archived else DocumentStatus.PUBLISHED
        doc.archived_at = utcnow() if d.archived else None
        doc.archived_by_id = uploader.id if d.archived else None
        db.flush()
    return created
