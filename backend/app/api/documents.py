"""Document library: upload, list, detail, download, edit, archive.

Authorization is checked separately on every route:

* list     – SQL filter from auth.scope.view_filter / manage_filter
* detail   – can_see_document (404 when not visible, so IDs can't be probed)
* download – same check as detail, then the file is streamed by storage key
* upload   – staff only, and can_manage on the requested scope
* edit     – can_manage on the current scope *and* on the new scope
* archive / restore – can_manage
* delete   – admin only, archived documents only
"""

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin, require_staff
from app.auth.scope import can_manage
from app.config import get_settings
from app.db import get_db
from app.models import Document, DocumentCategory, DocumentStatus, User
from app.models.base import utcnow
from app.schemas import DocumentListOut, DocumentMeta, DocumentOptionsOut, DocumentOut, DocumentUpdate
from app.services.documents import (
    DocumentRuleError,
    FILE_TYPE_GROUPS,
    apply_filters,
    can_see_document,
    document_options,
    load_options,
    resolve_target,
    scope_of,
    visible_documents,
)
from app.services.files import (
    ALLOWED_TYPES,
    SNIFF_BYTES,
    FileValidationError,
    check_content,
    check_office_container,
    sanitize_filename,
)
from app.services.storage import FileStorage, FileTooLarge, get_storage

router = APIRouter(prefix="/documents", tags=["documents"])

NOT_FOUND = "Document not found."
NO_MANAGE = "You can only manage documents within your own teaching scope."


def _out(doc: Document, user: User) -> DocumentOut:
    out = DocumentOut.model_validate(doc)
    out.can_manage = can_manage(user, scope_of(doc))
    out.download_url = f"/api/documents/{doc.id}/download"
    return out


def _get_visible(db: Session, doc_id: int, user: User) -> Document:
    doc = db.scalar(select(Document).where(Document.id == doc_id).options(*load_options()))
    # Same response for "doesn't exist" and "not allowed" so IDs can't be probed.
    if doc is None or not can_see_document(user, doc):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return doc


def _get_manageable(db: Session, doc_id: int, user: User) -> Document:
    doc = _get_visible(db, doc_id, user)
    if not can_manage(user, scope_of(doc)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_MANAGE)
    return doc


def _422(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


# --- Read ------------------------------------------------------------------------


@router.get("/options", response_model=DocumentOptionsOut)
def options(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Filter (and upload) choices limited to what this user can access."""
    data = document_options(db, user)
    data["upload"] = {"max_bytes": get_settings().max_upload_mb * 1024 * 1024, "extensions": sorted(ALLOWED_TYPES)}
    return data


@router.get("", response_model=DocumentListOut)
def list_documents(
    q: str | None = Query(default=None, max_length=100),
    category: DocumentCategory | None = None,
    program_id: int | None = None,
    branch_id: int | None = None,
    semester_id: int | None = None,
    subject_id: int | None = None,
    academic_year: str | None = Query(default=None, max_length=9),
    file_type: str | None = Query(default=None, max_length=20),
    doc_status: Literal["published", "archived"] = Query(default="published", alias="status"),
    sort: Literal["newest", "oldest", "title"] = "newest",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if file_type and file_type not in FILE_TYPE_GROUPS:
        raise _422("Unknown file type filter.")

    stmt = apply_filters(
        visible_documents(user, archived=doc_status == "archived"),
        q=q,
        category=category,
        program_id=program_id,
        branch_id=branch_id,
        semester_id=semester_id,
        subject_id=subject_id,
        academic_year=academic_year,
        file_type=file_type,
    )
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    order = {
        "newest": (Document.created_at.desc(), Document.id.desc()),
        "oldest": (Document.created_at.asc(), Document.id.asc()),
        "title": (func.lower(Document.title).asc(), Document.id.asc()),
    }[sort]
    docs = db.scalars(stmt.options(*load_options()).order_by(*order).limit(limit).offset(offset)).all()
    return DocumentListOut(items=[_out(d, user) for d in docs], total=total, limit=limit, offset=offset)


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _out(_get_visible(db, doc_id, user), user)


@router.get("/{doc_id}/download")
def download(
    doc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: FileStorage = Depends(get_storage),
):
    doc = _get_visible(db, doc_id, user)
    if not storage.exists(doc.storage_key):
        raise HTTPException(status.HTTP_410_GONE, "The file for this document is missing. Please tell an administrator.")
    return FileResponse(
        storage.path_for(doc.storage_key),
        media_type=doc.mime_type,
        filename=doc.original_filename,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


# --- Write -----------------------------------------------------------------------


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload(
    title: str = Form(...),
    category: str = Form(...),
    academic_year: str = Form(...),
    program_id: str = Form(...),
    branch_id: str | None = Form(None),
    semester_id: str | None = Form(None),
    subject_id: str | None = Form(None),
    description: str | None = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
    storage: FileStorage = Depends(get_storage),
):
    # 1. Validate metadata (empty optional fields count as "not set").
    raw = {
        "title": title,
        "category": category,
        "academic_year": academic_year,
        "program_id": program_id,
        "branch_id": branch_id or None,
        "semester_id": semester_id or None,
        "subject_id": subject_id or None,
        "description": description,
    }
    try:
        meta = DocumentMeta.model_validate(raw)
    except ValidationError as e:
        err = e.errors()[0]
        raise _422(f"{err['loc'][0]}: {err['msg'].removeprefix('Value error, ')}") from None

    # 2. Validate and authorize the audience scope.
    try:
        scope, subject_id_ = resolve_target(db, meta.program_id, meta.branch_id, meta.semester_id, meta.subject_id)
    except DocumentRuleError as e:
        raise _422(str(e)) from None
    if not can_manage(user, scope):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only upload documents within your own teaching scope.")

    # 3. Validate the file name, type and contents, then store it.
    try:
        display_name, ext = sanitize_filename(file.filename)
        head = file.file.read(SNIFF_BYTES)
        ftype = check_content(ext, head)
    except FileValidationError as e:
        raise _422(str(e)) from None

    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    try:
        stored = storage.save(file.file, ext, max_bytes=max_bytes, prefix=head)
    except FileTooLarge:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"The file is larger than the {get_settings().max_upload_mb} MB limit."
        ) from None
    try:
        check_office_container(storage.path_for(stored.key), ext)
    except FileValidationError as e:
        storage.delete(stored.key)
        raise _422(str(e)) from None

    doc = Document(
        title=meta.title,
        description=meta.description,
        category=meta.category,
        academic_year=meta.academic_year,
        original_filename=display_name,
        storage_key=stored.key,
        file_ext=ext,
        mime_type=ftype.mime,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        program_id=scope.program_id,
        branch_id=scope.branch_id,
        semester_id=scope.semester_id,
        subject_id=subject_id_,
        status=DocumentStatus.PUBLISHED,
        uploaded_by_id=user.id,
    )
    try:
        db.add(doc)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        storage.delete(stored.key)  # don't leave an orphaned file behind
        raise
    return _out(_get_visible(db, doc.id, user), user)


@router.patch("/{doc_id}", response_model=DocumentOut)
def update_document(
    doc_id: int, body: DocumentUpdate, user: User = Depends(require_staff), db: Session = Depends(get_db)
):
    doc = _get_manageable(db, doc_id, user)
    sent = body.model_fields_set

    for field in ("title", "category", "academic_year"):
        if field in sent:
            value = getattr(body, field)
            if value is None:
                raise _422(f"{field.replace('_', ' ').capitalize()} can't be empty.")
            setattr(doc, field, value)
    if "description" in sent:
        doc.description = body.description or None

    scope_fields = {"program_id", "branch_id", "semester_id", "subject_id"}
    if sent & scope_fields:
        pick = lambda f: getattr(body, f) if f in sent else getattr(doc, f)  # noqa: E731
        try:
            scope, subject_id = resolve_target(
                db, pick("program_id"), pick("branch_id"), pick("semester_id"), pick("subject_id"), existing=doc
            )
        except DocumentRuleError as e:
            raise _422(str(e)) from None
        # Moving a document requires rights over the destination too.
        if not can_manage(user, scope):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't move a document outside your teaching scope.")
        doc.program_id, doc.branch_id, doc.semester_id = scope.program_id, scope.branch_id, scope.semester_id
        doc.subject_id = subject_id

    doc.updated_by_id = user.id
    doc.updated_at = utcnow()
    db.commit()
    db.expire_all()
    return _out(_get_visible(db, doc.id, user), user)


@router.post("/{doc_id}/archive", response_model=DocumentOut)
def archive(doc_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    doc = _get_manageable(db, doc_id, user)
    if doc.status != DocumentStatus.ARCHIVED:
        doc.status = DocumentStatus.ARCHIVED
        doc.archived_at = utcnow()
        doc.archived_by_id = user.id
        db.commit()
        db.expire_all()
    return _out(_get_visible(db, doc.id, user), user)


@router.post("/{doc_id}/restore", response_model=DocumentOut)
def restore(doc_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    doc = _get_manageable(db, doc_id, user)
    if doc.status != DocumentStatus.PUBLISHED:
        doc.status = DocumentStatus.PUBLISHED
        doc.archived_at = None
        doc.archived_by_id = None
        doc.updated_by_id = user.id
        db.commit()
        db.expire_all()
    return _out(_get_visible(db, doc.id, user), user)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_permanently(
    doc_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: FileStorage = Depends(get_storage),
):
    doc = _get_visible(db, doc_id, user)
    if doc.status != DocumentStatus.ARCHIVED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Archive the document before deleting it permanently.")
    key = doc.storage_key
    db.delete(doc)
    db.commit()
    storage.delete(key)
