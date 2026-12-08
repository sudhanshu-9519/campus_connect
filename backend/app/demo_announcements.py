"""Clearly labelled sample announcements for local demos (titles start with "[Demo]")."""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Announcement, AnnouncementStatus, Branch, Program, Semester, User
from app.models.base import utcnow


@dataclass(frozen=True)
class DemoAnnouncement:
    title: str
    body: str
    author: str
    program: str | None = None
    branch: str | None = None
    semester: int | None = None
    status: AnnouncementStatus = AnnouncementStatus.PUBLISHED
    publish_in_days: int | None = None  # relative to seeding time; None = now
    expires_in_days: int | None = None


DEMO_ANNOUNCEMENTS = [
    DemoAnnouncement(
        "[Demo] Library open late during exam weeks",
        "The central library will stay open until 10 pm from Monday to Saturday during exam weeks.\n\nCarry your ID card.",
        "admin@campus.local",
    ),
    DemoAnnouncement(
        "[Demo] B.Tech mid-semester exams begin next week",
        "Mid-semester exams for all B.Tech branches start next Monday. The datesheet is in the document library.",
        "admin@campus.local",
        program="BTECH",
        expires_in_days=21,
    ),
    DemoAnnouncement(
        "[Demo] Data Structures lab moved to Lab 3",
        "From this week the Data Structures lab for CSE semester 3 meets in Lab 3 (second floor).",
        "faculty.cse@campus.local",
        program="BTECH",
        branch="CSE",
        semester=3,
    ),
    DemoAnnouncement(
        "[Demo] Draft: CSE hackathon details",
        "Team size, dates and prizes to be confirmed.",
        "faculty.cse@campus.local",
        program="BTECH",
        branch="CSE",
        status=AnnouncementStatus.DRAFT,
    ),
    DemoAnnouncement(
        "[Demo] MBA guest lecture on fintech",
        "A guest lecture on fintech and digital payments is open to all MBA students on Thursday at 3 pm in the seminar hall.",
        "faculty.mba@campus.local",
        program="MBA",
    ),
    DemoAnnouncement(
        "[Demo] BCA orientation for first-semester students",
        "Welcome! Orientation is on Monday at 10 am in Room 101.",
        "admin@campus.local",
        program="BCA",
        semester=1,
    ),
    DemoAnnouncement(
        "[Demo] Results will be announced soon",
        "End-semester results will be published on the portal.",
        "admin@campus.local",
        publish_in_days=7,
    ),
    DemoAnnouncement(
        "[Demo] Fee payment deadline (expired example)",
        "This notice has expired and only shows in the management view.",
        "admin@campus.local",
        publish_in_days=-30,
        expires_in_days=-1,
    ),
]


def seed_demo_announcements(db: Session) -> int:
    if get_settings().environment.lower() == "production":
        raise RuntimeError("Refusing to create demo announcements in production.")
    now = utcnow()
    created = 0
    for d in DEMO_ANNOUNCEMENTS:
        if db.scalar(select(Announcement.id).where(Announcement.title == d.title)):
            continue
        author = db.scalar(select(User).where(User.email == d.author))
        if author is None:
            raise RuntimeError("Run the demo-user seed first.")
        program_id = branch_id = semester_id = None
        if d.program:
            program_id = db.scalar(select(Program.id).where(Program.code == d.program))
            if d.branch:
                branch_id = db.scalar(select(Branch.id).where(Branch.program_id == program_id, Branch.code == d.branch))
            if d.semester:
                semester_id = db.scalar(
                    select(Semester.id).where(Semester.program_id == program_id, Semester.number == d.semester)
                )
        db.add(
            Announcement(
                title=d.title,
                body=d.body,
                author_id=author.id,
                program_id=program_id,
                branch_id=branch_id,
                semester_id=semester_id,
                status=d.status,
                publish_at=now + timedelta(days=d.publish_in_days or 0) if d.status == AnnouncementStatus.PUBLISHED else None,
                expires_at=now + timedelta(days=d.expires_in_days) if d.expires_in_days is not None else None,
            )
        )
        created += 1
    db.flush()
    return created
