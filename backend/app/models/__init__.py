"""ORM models. Import everything here so Alembic sees the full metadata."""

from app.models.academics import Branch, BranchMode, Program, Semester, Subject
from app.models.announcement import Announcement, AnnouncementStatus
from app.models.directory import FacultyProfile
from app.models.document import Document, DocumentCategory, DocumentStatus
from app.models.user import FacultyAssignment, Role, User, UserSession

__all__ = [
    "Announcement",
    "AnnouncementStatus",
    "Branch",
    "BranchMode",
    "Program",
    "Semester",
    "Subject",
    "Document",
    "DocumentCategory",
    "DocumentStatus",
    "FacultyAssignment",
    "FacultyProfile",
    "Role",
    "User",
    "UserSession",
]
