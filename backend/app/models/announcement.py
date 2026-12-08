"""Announcements: short notices targeted at an audience scope."""

import enum
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.academics import Branch, Program, Semester
from app.models.base import TimestampMixin, UTCDateTime
from app.models.user import User


class AnnouncementStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Announcement(TimestampMixin, Base):
    """Audience: ``program_id`` NULL = everyone (admins only); NULL branch /
    semester = whole program / every semester, as for documents.

    A published announcement is shown from ``publish_at`` until ``expires_at``
    (if set). Whether it's scheduled, active or expired is derived, not stored.
    """

    __tablename__ = "announcements"
    __table_args__ = (
        Index("ix_announcements_scope", "program_id", "branch_id", "semester_id"),
        Index("ix_announcements_feed", "status", "publish_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)  # plain text, never rendered as HTML

    program_id: Mapped[int | None] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"))
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"))
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"))

    status: Mapped[AnnouncementStatus] = mapped_column(
        Enum(AnnouncementStatus, native_enum=False, length=12, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=AnnouncementStatus.DRAFT,
    )
    publish_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    program: Mapped[Program | None] = relationship()
    branch: Mapped[Branch | None] = relationship()
    semester: Mapped[Semester | None] = relationship()
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    updated_by: Mapped[User | None] = relationship(foreign_keys=[updated_by_id])
