"""Demo accounts for local development. NOT for production.

The passwords below are public (they're in the README), so this refuses to
run when CC_ENVIRONMENT=production.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.config import get_settings
from app.models import Branch, Program, Role, Semester, User
from app.schemas import AssignmentIn
from app.services.users import apply_role_and_scope


@dataclass(frozen=True)
class DemoUser:
    email: str
    full_name: str
    password: str
    role: Role
    # (program code, branch code or None, semester number or None)
    scope: tuple[str, str | None, int | None] | None = None
    assignments: tuple[tuple[str, str | None, int | None], ...] = ()


DEMO_USERS: list[DemoUser] = [
    DemoUser("admin@campus.local", "Asha Admin", "Admin@1234", Role.ADMIN),
    DemoUser(
        "faculty.cse@campus.local", "Farhan CSE Faculty", "Faculty@1234", Role.FACULTY,
        assignments=(("BTECH", "CSE", None),),
    ),
    DemoUser(
        "faculty.mba@campus.local", "Meera MBA Faculty", "Faculty@1234", Role.FACULTY,
        assignments=(("MBA", None, None),),
    ),
    DemoUser(
        "faculty.maths@campus.local", "Dr. Priya Raman", "Faculty@1234", Role.FACULTY,
        assignments=(("BTECH", None, 1), ("BTECH", None, 2)),
    ),
    DemoUser(
        "faculty.bca@campus.local", "Prof. Arjun Mehta", "Faculty@1234", Role.FACULTY,
        assignments=(("BCA", None, None),),
    ),
    DemoUser("student.cse@campus.local", "Sahil CSE Student", "Student@1234", Role.STUDENT, scope=("BTECH", "CSE", 3)),
    DemoUser("student.ece@campus.local", "Esha ECE Student", "Student@1234", Role.STUDENT, scope=("BTECH", "ECE", 3)),
    DemoUser("student.mba@campus.local", "Manav MBA Student", "Student@1234", Role.STUDENT, scope=("MBA", "FIN", 3)),
    DemoUser("student.bca@campus.local", "Bina BCA Student", "Student@1234", Role.STUDENT, scope=("BCA", None, 1)),
]


def _resolve(db: Session, program_code: str, branch_code: str | None, semester_no: int | None):
    program = db.scalar(select(Program).where(Program.code == program_code))
    if program is None:
        raise RuntimeError(f"Program {program_code} not found – run the academic seed first.")
    branch_id = semester_id = None
    if branch_code:
        branch_id = db.scalar(select(Branch.id).where(Branch.program_id == program.id, Branch.code == branch_code))
    if semester_no:
        semester_id = db.scalar(
            select(Semester.id).where(Semester.program_id == program.id, Semester.number == semester_no)
        )
    return program.id, branch_id, semester_id


def seed_demo_users(db: Session) -> list[User]:
    if get_settings().environment.lower() == "production":
        raise RuntimeError("Refusing to create demo accounts with public passwords in production.")

    users = []
    for d in DEMO_USERS:
        user = db.scalar(select(User).where(User.email == d.email))
        if user is None:
            user = User(email=d.email)  # added to the session once role/scope are set
        user.full_name = d.full_name
        user.password_hash = hash_password(d.password)
        user.is_active = True
        program_id, branch_id, semester_id = _resolve(db, *d.scope) if d.scope else (None, None, None)
        assignments = [AssignmentIn.model_validate(dict(zip(("program_id", "branch_id", "semester_id"), _resolve(db, *a))))
                       for a in d.assignments]
        apply_role_and_scope(
            db, user, role=d.role, program_id=program_id, branch_id=branch_id, semester_id=semester_id,
            assignments=assignments,
        )
        db.add(user)
        db.flush()
        users.append(user)
    return users


# Directory profiles for the demo faculty. One shares a phone number and one
# keeps it private, to show that private numbers never leave the server.
DEMO_PROFILES: dict[str, dict] = {
    "faculty.cse@campus.local": {
        "designation": "Associate Professor",
        "department": "Department of Computer Science and Engineering",
        "office_location": "Block A, Room 214",
        "office_hours": "Mon & Wed, 2:00–4:00 pm",
        "bio": "Teaches data structures and digital logic. Happy to discuss projects and internships.",
        "phone": "+91 98765 43210",
        "show_phone": True,
    },
    "faculty.mba@campus.local": {
        "designation": "Professor",
        "department": "School of Management",
        "office_location": "Management Block, Room 3",
        "office_hours": "Tue & Thu, 11:00 am–1:00 pm",
        "bio": "Finance and investment analysis. Faculty advisor for case-study competitions.",
        "phone": "+91 91234 56789",
        "show_phone": False,
    },
    "faculty.maths@campus.local": {
        "designation": "Assistant Professor",
        "department": "Department of Mathematics",
        "office_location": "Science Block, Room 105",
        "office_hours": "Daily, 3:00–4:00 pm",
        "bio": "Engineering Mathematics I and II for all first-year B.Tech branches.",
        "phone": None,
        "show_phone": False,
    },
    "faculty.bca@campus.local": {
        "designation": "Assistant Professor",
        "department": "Department of Computer Applications",
        "office_location": "Block C, Room 12",
        "office_hours": "Fri, 10:00 am–12:00 pm",
        "bio": None,
        "phone": None,
        "show_phone": False,
    },
}


def seed_demo_profiles(db: Session) -> int:
    from app.models import FacultyProfile

    count = 0
    for email, fields in DEMO_PROFILES.items():
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            continue
        profile = db.get(FacultyProfile, user.id) or FacultyProfile(user_id=user.id)
        for k, v in fields.items():
            setattr(profile, k, v)
        db.add(profile)
        count += 1
    db.flush()
    return count
