"""Pydantic request/response models.

Input models use ``extra="forbid"`` so unexpected fields (e.g. ``role`` sent
to a profile update) are rejected with 422 instead of being silently ignored.
No response model ever includes ``password_hash``.
"""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from app.models import AnnouncementStatus, BranchMode, DocumentCategory, DocumentStatus, Role

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(v: str) -> str:
    v = v.strip().lower()
    if len(v) > 254 or not _EMAIL_RE.match(v):
        raise ValueError("Enter a valid email address.")
    return v


def _check_password_strength(v: str) -> str:
    if len(v) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if not (re.search(r"[A-Za-z]", v) and re.search(r"\d", v)):
        raise ValueError("Password must contain at least one letter and one number.")
    return v


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Password = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
NewPassword = Field(max_length=MAX_PASSWORD_LENGTH)
FullName = Field(min_length=2, max_length=120)


# --- Health -----------------------------------------------------------------


class HealthOut(BaseModel):
    status: str
    database: str
    version: str


# --- Academics ----------------------------------------------------------------


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    is_active: bool


class SemesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    is_active: bool


class ProgramOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    branch_mode: BranchMode
    branch_label: str | None
    is_active: bool
    branches: list[BranchOut]
    semesters: list[SemesterOut]


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    program_id: int
    branch_id: int | None
    semester_id: int
    is_active: bool


# --- Users --------------------------------------------------------------------


class ProgramRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    branch_label: str | None


class BranchRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str


class SemesterRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    number: int


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    program: ProgramRef
    branch: BranchRef | None
    semester: SemesterRef | None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: Role
    is_active: bool
    program: ProgramRef | None
    branch: BranchRef | None
    semester: SemesterRef | None
    assignments: list[AssignmentOut]
    created_at: datetime
    updated_at: datetime


class UserListOut(BaseModel):
    items: list[UserOut]
    total: int


class AssignmentIn(InputModel):
    program_id: int
    branch_id: int | None = None
    semester_id: int | None = None


class LoginIn(InputModel):
    email: str = Field(max_length=254)
    password: str = Password

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class ProfileUpdate(InputModel):
    """What a user may change about themselves. Role/scope are deliberately absent."""

    full_name: str = FullName


class PasswordChange(InputModel):
    current_password: str = Password
    new_password: str = NewPassword

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        return _check_password_strength(v)


class AdminUserCreate(InputModel):
    full_name: str = FullName
    email: str
    password: str = NewPassword
    role: Role
    is_active: bool = True
    program_id: int | None = None
    branch_id: int | None = None
    semester_id: int | None = None
    assignments: list[AssignmentIn] = Field(default_factory=list, max_length=50)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _normalize_email(v)

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password_strength(v)


class AdminUserUpdate(InputModel):
    """Partial update; only fields that are sent are changed."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = None
    password: str | None = Field(default=None, max_length=MAX_PASSWORD_LENGTH)
    role: Role | None = None
    is_active: bool | None = None
    program_id: int | None = None
    branch_id: int | None = None
    semester_id: int | None = None
    assignments: list[AssignmentIn] | None = Field(default=None, max_length=50)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        return None if v is None else _normalize_email(v)

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str | None) -> str | None:
        return None if v is None else _check_password_strength(v)


# --- Documents ------------------------------------------------------------------

_ACADEMIC_YEAR_RE = re.compile(r"^(\d{4})-(\d{2})$")


def _check_academic_year(v: str) -> str:
    v = v.strip()
    m = _ACADEMIC_YEAR_RE.match(v)
    if not m or not (2000 <= int(m.group(1)) <= 2100) or int(m.group(2)) != (int(m.group(1)) + 1) % 100:
        raise ValueError("Use the format 2025-26 (two consecutive years).")
    return v


class SubjectRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    category: DocumentCategory
    academic_year: str
    original_filename: str
    file_ext: str
    mime_type: str
    size_bytes: int
    program: ProgramRef
    branch: BranchRef | None
    semester: SemesterRef | None
    subject: SubjectRef | None
    status: DocumentStatus
    uploaded_by: UserRef
    updated_by: UserRef | None
    archived_by: UserRef | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_manage: bool = False
    download_url: str = ""


class DocumentListOut(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int


class DocumentMeta(InputModel):
    """Metadata for a new document (sent as multipart form fields with the file)."""

    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    category: DocumentCategory
    academic_year: str
    program_id: int
    branch_id: int | None = None
    semester_id: int | None = None
    subject_id: int | None = None

    @field_validator("academic_year")
    @classmethod
    def _year(cls, v: str) -> str:
        return _check_academic_year(v)

    @field_validator("description")
    @classmethod
    def _desc(cls, v: str | None) -> str | None:
        return v or None


class DocumentUpdate(InputModel):
    """Partial metadata update; only fields that are sent are changed."""

    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    category: DocumentCategory | None = None
    academic_year: str | None = None
    program_id: int | None = None
    branch_id: int | None = None
    semester_id: int | None = None
    subject_id: int | None = None

    @field_validator("academic_year")
    @classmethod
    def _year(cls, v: str | None) -> str | None:
        return None if v is None else _check_academic_year(v)


class Option(BaseModel):
    value: str
    label: str


class OptionProgram(BaseModel):
    id: int
    code: str
    name: str
    branch_mode: BranchMode
    branch_label: str | None
    branches: list[BranchRef]
    semesters: list[SemesterRef]
    # UI hints for the upload form: may this user target "all branches" /
    # "all semesters" of the program? The API still checks every upload.
    manage_all_branches: bool = False
    manage_all_semesters: bool = False


class OptionSubject(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    program_id: int
    branch_id: int | None
    semester_id: int


class UploadRules(BaseModel):
    max_bytes: int
    extensions: list[str]


class DocumentOptionsOut(BaseModel):
    programs: list[OptionProgram]
    subjects: list[OptionSubject]
    categories: list[Option]
    file_types: list[Option]
    academic_years: list[str]
    upload: UploadRules


# --- Announcements -------------------------------------------------------------------

AnnouncementState = Literal["draft", "scheduled", "active", "expired", "archived"]


def _aware(v: datetime | None) -> datetime | None:
    if v is not None and v.tzinfo is None:
        raise ValueError("Include a timezone (e.g. 2026-01-31T09:00:00Z).")
    return v


class AnnouncementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    program: ProgramRef | None
    branch: BranchRef | None
    semester: SemesterRef | None
    status: AnnouncementStatus
    state: AnnouncementState = "draft"
    publish_at: datetime | None
    expires_at: datetime | None
    author: UserRef
    updated_by: UserRef | None
    created_at: datetime
    updated_at: datetime
    can_manage: bool = False


class AnnouncementListOut(BaseModel):
    items: list[AnnouncementOut]
    total: int
    limit: int
    offset: int


class AnnouncementCreate(InputModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=10000)
    program_id: int | None = None  # None = everyone (admins only)
    branch_id: int | None = None
    semester_id: int | None = None
    status: Literal["draft", "published"] = "published"
    publish_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("publish_at", "expires_at")
    @classmethod
    def _tz(cls, v: datetime | None) -> datetime | None:
        return _aware(v)


class AnnouncementUpdate(InputModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=10000)
    program_id: int | None = None
    branch_id: int | None = None
    semester_id: int | None = None
    status: AnnouncementStatus | None = None
    publish_at: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("publish_at", "expires_at")
    @classmethod
    def _tz(cls, v: datetime | None) -> datetime | None:
        return _aware(v)


# --- Academic structure administration ------------------------------------------------

Code = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class ProgramCreate(InputModel):
    code: str = Code
    name: str = Field(min_length=2, max_length=120)
    branch_mode: BranchMode
    branch_label: str | None = Field(default=None, max_length=40)
    semesters: int = Field(default=8, ge=1, le=12)

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class ProgramUpdate(InputModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    branch_mode: BranchMode | None = None
    branch_label: str | None = Field(default=None, max_length=40)
    is_active: bool | None = None


class BranchCreate(InputModel):
    code: str = Code
    name: str = Field(min_length=2, max_length=120)

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class BranchUpdate(InputModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None


class SemesterUpdate(InputModel):
    is_active: bool


class SubjectCreate(InputModel):
    program_id: int
    branch_id: int | None = None
    semester_id: int
    code: str = Code
    name: str = Field(min_length=2, max_length=160)

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class SubjectUpdate(InputModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    is_active: bool | None = None


# --- Faculty directory -------------------------------------------------------------------

_PHONE_RE = re.compile(r"^\+?[0-9][0-9 ()\-]{5,19}$")


def _blank_to_none(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


class TeachingRef(BaseModel):
    """One teaching assignment as shown in the directory."""

    model_config = ConfigDict(from_attributes=True)
    program: ProgramRef
    branch: BranchRef | None
    semester: SemesterRef | None


class FacultyCardOut(BaseModel):
    id: int
    full_name: str
    email: str
    designation: str | None = None
    department: str | None = None
    office_location: str | None = None
    office_hours: str | None = None
    bio: str | None = None
    # Only present when the faculty member chose to share it.
    phone: str | None = None
    teaches: list[TeachingRef] = []


class DirectoryListOut(BaseModel):
    items: list[FacultyCardOut]
    total: int
    limit: int
    offset: int


class DirectoryProfileOut(BaseModel):
    """The editable profile (owner or admin only), including a private phone."""

    user_id: int
    full_name: str
    email: str
    designation: str | None = None
    department: str | None = None
    office_location: str | None = None
    office_hours: str | None = None
    bio: str | None = None
    phone: str | None = None
    show_phone: bool = False


class DirectoryProfileIn(InputModel):
    designation: str | None = Field(default=None, max_length=80)
    department: str | None = Field(default=None, max_length=120)
    office_location: str | None = Field(default=None, max_length=120)
    office_hours: str | None = Field(default=None, max_length=300)
    bio: str | None = Field(default=None, max_length=1000)
    phone: str | None = Field(default=None, max_length=30)
    show_phone: bool = False

    @field_validator("designation", "department", "office_location", "office_hours", "bio")
    @classmethod
    def _blank(cls, v: str | None) -> str | None:
        return _blank_to_none(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        v = _blank_to_none(v)
        if v is not None and not _PHONE_RE.match(v):
            raise ValueError("Enter a phone number using digits, spaces, +, - or brackets.")
        return v

    @model_validator(mode="after")
    def _shared_phone_needs_number(self):
        if self.show_phone and not self.phone:
            raise ValueError("Add a phone number before choosing to share it.")
        return self
