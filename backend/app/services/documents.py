"""Document rules: target-scope validation, listing queries and filter options."""

from collections import defaultdict

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.auth.scope import (
    Scope,
    ScopeError,
    can_manage,
    can_view,
    manage_filter,
    validate_assignment_scope,
    view_filter,
)
from app.models import Document, DocumentCategory, DocumentStatus, Program, Role, Subject, User
from app.services.files import ALLOWED_TYPES

CATEGORY_LABELS: dict[DocumentCategory, str] = {
    DocumentCategory.PYQ: "Previous year papers",
    DocumentCategory.DATESHEET: "Datesheets",
    DocumentCategory.SYLLABUS: "Syllabus",
    DocumentCategory.NOTES: "Notes",
    DocumentCategory.ASSIGNMENT: "Assignments",
    DocumentCategory.NOTICE: "Notices",
    DocumentCategory.OTHER: "Other",
}

# File-type filter groups (label → extensions).
FILE_TYPE_GROUPS: dict[str, tuple[str, list[str]]] = {
    "pdf": ("PDF", ["pdf"]),
    "word": ("Word", ["doc", "docx"]),
    "powerpoint": ("PowerPoint", ["ppt", "pptx"]),
    "excel": ("Excel / CSV", ["xls", "xlsx", "csv"]),
    "image": ("Images", ["png", "jpg", "jpeg"]),
    "text": ("Text", ["txt"]),
}
assert {e for _, exts in FILE_TYPE_GROUPS.values() for e in exts} == set(ALLOWED_TYPES)


class DocumentRuleError(ValueError):
    """Invalid document data; the message is safe to show."""


def resolve_target(
    db: Session,
    program_id: int | None,
    branch_id: int | None,
    semester_id: int | None,
    subject_id: int | None,
    *,
    existing: Document | None = None,
) -> tuple[Scope, int | None]:
    """Validate a document's audience scope and subject.

    If a subject is chosen and the branch/semester are left empty, they are
    filled in from the subject so the document reaches the right students.
    When editing (``existing``), values the document already has may stay even
    if they've since been deactivated. Returns (scope, subject_id).
    """
    if subject_id is not None:
        subject = db.get(Subject, subject_id)
        if subject is None or subject.program_id != program_id:
            raise DocumentRuleError("That subject doesn't belong to the chosen program.")
        if not subject.is_active and (existing is None or existing.subject_id != subject_id):
            raise DocumentRuleError(f"{subject.name} is no longer active.")
        if semester_id is None:
            semester_id = subject.semester_id
        elif semester_id != subject.semester_id:
            raise DocumentRuleError(f"{subject.name} is taught in a different semester.")
        if subject.branch_id is not None:
            if branch_id is None:
                branch_id = subject.branch_id
            elif branch_id != subject.branch_id:
                raise DocumentRuleError(f"{subject.name} belongs to a different branch.")
    try:
        scope = validate_assignment_scope(
            db, program_id, branch_id, semester_id, existing=scope_of(existing) if existing else None
        )
    except ScopeError as e:
        raise DocumentRuleError(str(e)) from e
    return scope, subject_id


def scope_of(doc: Document) -> Scope:
    return Scope(doc.program_id, doc.branch_id, doc.semester_id)


def load_options():
    return (
        selectinload(Document.program),
        selectinload(Document.branch),
        selectinload(Document.semester),
        selectinload(Document.subject),
        selectinload(Document.uploaded_by),
        selectinload(Document.updated_by),
        selectinload(Document.archived_by),
    )


def visible_documents(user: User, *, archived: bool = False) -> Select:
    """Base query for documents the user may see.

    Published documents follow the view rules. Archived documents are only
    listed for people who can manage them (so they can restore them).
    """
    if archived:
        return select(Document).where(Document.status == DocumentStatus.ARCHIVED, manage_filter(user, Document))
    return select(Document).where(Document.status == DocumentStatus.PUBLISHED, view_filter(user, Document))


def can_see_document(user: User, doc: Document) -> bool:
    if doc.status == DocumentStatus.ARCHIVED:
        return can_manage(user, scope_of(doc))
    return can_view(user, scope_of(doc))


def escape_like(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def apply_filters(
    stmt: Select,
    *,
    q: str | None,
    category: DocumentCategory | None,
    program_id: int | None,
    branch_id: int | None,
    semester_id: int | None,
    subject_id: int | None,
    academic_year: str | None,
    file_type: str | None,
) -> Select:
    if q:
        terms = [t for t in q.lower().split() if t][:8]
        stmt = stmt.outerjoin(Subject, Subject.id == Document.subject_id)
        for term in terms:
            like = f"%{escape_like(term)}%"
            stmt = stmt.where(
                or_(
                    func.lower(Document.title).like(like, escape="\\"),
                    func.lower(func.coalesce(Document.description, "")).like(like, escape="\\"),
                    func.lower(Document.original_filename).like(like, escape="\\"),
                    func.lower(func.coalesce(Subject.name, "")).like(like, escape="\\"),
                    func.lower(func.coalesce(Subject.code, "")).like(like, escape="\\"),
                )
            )
    if category is not None:
        stmt = stmt.where(Document.category == category)
    if program_id is not None:
        stmt = stmt.where(Document.program_id == program_id)
    if branch_id is not None:
        stmt = stmt.where(Document.branch_id == branch_id)
    if semester_id is not None:
        stmt = stmt.where(Document.semester_id == semester_id)
    if subject_id is not None:
        stmt = stmt.where(Document.subject_id == subject_id)
    if academic_year:
        stmt = stmt.where(Document.academic_year == academic_year)
    if file_type:
        exts = FILE_TYPE_GROUPS.get(file_type, ("", []))[1]
        stmt = stmt.where(Document.file_ext.in_(exts))
    return stmt


# --- Filter / upload options -----------------------------------------------------


def _allowed_structure(db: Session, user: User) -> dict[int, tuple[set[int] | None, set[int] | None]]:
    """program_id → (allowed branch ids or None=all, allowed semester ids or None=all)."""
    if user.role == Role.ADMIN:
        return {pid: (None, None) for pid in db.scalars(select(Program.id).where(Program.is_active.is_(True)))}
    if user.role == Role.STUDENT:
        if user.program_id is None:
            return {}
        branches = {user.branch_id} if user.branch_id else set()
        semesters = {user.semester_id} if user.semester_id else set()
        return {user.program_id: (branches, semesters)}

    out: dict[int, list] = defaultdict(lambda: [set(), set()])
    for a in user.assignments:
        b, s = out[a.program_id]
        out[a.program_id][0] = None if (b is None or a.branch_id is None) else b | {a.branch_id}
        out[a.program_id][1] = None if (s is None or a.semester_id is None) else s | {a.semester_id}
    return {pid: (b, s) for pid, (b, s) in out.items()}


def document_options(db: Session, user: User) -> dict:
    allowed = _allowed_structure(db, user)
    programs = db.scalars(
        select(Program)
        .where(Program.id.in_(allowed.keys()), Program.is_active.is_(True))
        .options(selectinload(Program.branches), selectinload(Program.semesters))
        .order_by(Program.code)
    ).all()

    out_programs = []
    subject_conditions = []
    for p in programs:
        b_ok, s_ok = allowed[p.id]
        branches = [b for b in p.branches if b.is_active and (b_ok is None or b.id in b_ok)]
        semesters = [s for s in p.semesters if s.is_active and (s_ok is None or s.id in s_ok)]
        if user.role == Role.ADMIN:
            all_branches = all_semesters = True
        elif user.role == Role.FACULTY:
            mine = [a for a in user.assignments if a.program_id == p.id]
            all_branches = any(a.branch_id is None for a in mine)
            all_semesters = any(a.semester_id is None for a in mine)
        else:
            all_branches = all_semesters = False
        out_programs.append(
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "branch_mode": p.branch_mode,
                "branch_label": p.branch_label,
                "branches": branches,
                "semesters": semesters,
                "manage_all_branches": all_branches,
                "manage_all_semesters": all_semesters,
            }
        )
        branch_cond = Subject.branch_id.is_(None)
        if branches:
            branch_cond = or_(branch_cond, Subject.branch_id.in_([b.id for b in branches]))
        subject_conditions.append(
            and_(Subject.program_id == p.id, branch_cond, Subject.semester_id.in_([s.id for s in semesters]))
        )

    subjects = (
        db.scalars(
            select(Subject).where(Subject.is_active.is_(True), or_(*subject_conditions)).order_by(Subject.code)
        ).all()
        if subject_conditions
        else []
    )

    visible = visible_documents(user).subquery()
    years = db.scalars(select(visible.c.academic_year).distinct().order_by(visible.c.academic_year.desc())).all()

    return {
        "programs": out_programs,
        "subjects": subjects,
        "categories": [{"value": c.value, "label": label} for c, label in CATEGORY_LABELS.items()],
        "file_types": [{"value": k, "label": label} for k, (label, _) in FILE_TYPE_GROUPS.items()],
        "academic_years": list(years),
    }

