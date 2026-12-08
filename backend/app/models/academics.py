"""Academic structure: programs, branches/specializations, semesters, subjects."""

import enum

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.base import TimestampMixin


class BranchMode(str, enum.Enum):
    """Whether a program's users/documents are divided into branches.

    * ``required`` – every student belongs to one branch (e.g. B.Tech).
    * ``optional`` – branches (specializations) exist but are not mandatory (e.g. MBA).
    * ``none``     – the program has no branches at all (e.g. BCA).
    """

    REQUIRED = "required"
    OPTIONAL = "optional"
    NONE = "none"


class Program(TimestampMixin, Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    branch_mode: Mapped[BranchMode] = mapped_column(
        Enum(BranchMode, native_enum=False, length=10, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=BranchMode.NONE,
    )
    # Display label for the subdivision: "Branch" for B.Tech, "Specialization" for MBA.
    branch_label: Mapped[str | None] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    branches: Mapped[list["Branch"]] = relationship(back_populates="program", order_by="Branch.code")
    semesters: Mapped[list["Semester"]] = relationship(back_populates="program", order_by="Semester.number")
    subjects: Mapped[list["Subject"]] = relationship(back_populates="program")


class Branch(TimestampMixin, Base):
    """A branch (B.Tech) or specialization (MBA) inside a program."""

    __tablename__ = "branches"
    __table_args__ = (UniqueConstraint("program_id", "code", name="uq_branches_program_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    program: Mapped[Program] = relationship(back_populates="branches")


class Semester(TimestampMixin, Base):
    """Semesters belong to a program and are shared by all its branches."""

    __tablename__ = "semesters"
    __table_args__ = (UniqueConstraint("program_id", "number", name="uq_semesters_program_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    program: Mapped[Program] = relationship(back_populates="semesters")


class Subject(TimestampMixin, Base):
    """A subject taught in one semester of a program.

    ``branch_id`` is NULL for subjects common to every branch of the program.
    """

    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("program_id", "code", name="uq_subjects_program_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    semester_id: Mapped[int] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    program: Mapped[Program] = relationship(back_populates="subjects")
    branch: Mapped[Branch | None] = relationship()
    semester: Mapped[Semester] = relationship()
