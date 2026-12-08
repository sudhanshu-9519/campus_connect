"""Faculty directory profiles (one per faculty user, created on first edit)."""

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.base import TimestampMixin
from app.models.user import User


class FacultyProfile(TimestampMixin, Base):
    __tablename__ = "faculty_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    designation: Mapped[str | None] = mapped_column(String(80))  # e.g. "Assistant Professor"
    # Free text on purpose: departments don't map 1:1 onto branches (a maths
    # department teaches every B.Tech branch). What someone teaches comes from
    # their teaching assignments, so nothing is duplicated.
    department: Mapped[str | None] = mapped_column(String(120), index=True)
    office_location: Mapped[str | None] = mapped_column(String(120))
    office_hours: Mapped[str | None] = mapped_column(String(300))
    bio: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(30))
    # Phone numbers are private unless the faculty member opts in. The API
    # omits the number entirely when this is false.
    show_phone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[User] = relationship()
