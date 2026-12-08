"""Users, roles, sessions and faculty teaching assignments."""

import enum
from datetime import datetime

from sqlalchemy import Boolean, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.academics import Branch, Program, Semester
from app.models.base import TimestampMixin, UTCDateTime, utcnow


class Role(str, enum.Enum):
    ADMIN = "admin"
    FACULTY = "faculty"
    STUDENT = "student"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    # Only ever a password *hash* (Argon2), never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False, length=10, values_callable=lambda e: [m.value for m in e]),
        index=True,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Student academic scope. Admin and faculty leave these empty: admins see
    # everything, and faculty scopes live in FacultyAssignment.
    program_id: Mapped[int | None] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"), index=True)

    program: Mapped[Program | None] = relationship()
    branch: Mapped[Branch | None] = relationship()
    semester: Mapped[Semester | None] = relationship()
    assignments: Mapped[list["FacultyAssignment"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", order_by="FacultyAssignment.id"
    )


class FacultyAssignment(TimestampMixin, Base):
    """One teaching scope for a faculty member.

    ``branch_id``/``semester_id`` = NULL means "every branch/semester of the program".
    """

    __tablename__ = "faculty_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"), index=True)

    user: Mapped[User] = relationship(back_populates="assignments")
    program: Mapped[Program] = relationship()
    branch: Mapped[Branch | None] = relationship()
    semester: Mapped[Semester | None] = relationship()


class UserSession(Base):
    """A server-side login session. The raw token is never stored."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    user: Mapped[User] = relationship()
