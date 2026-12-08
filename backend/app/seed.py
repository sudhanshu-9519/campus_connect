"""Deterministic development seed data for the academic structure.

Run with:  python -m app.seed

Safe to run repeatedly: rows are looked up by their natural keys (program code,
branch code within program, semester number within program, subject code
within program) and updated in place instead of duplicated.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Branch, BranchMode, Program, Semester, Subject


@dataclass(frozen=True)
class SubjectSeed:
    code: str
    name: str
    semester: int
    branch: str | None = None  # None = common to all branches


@dataclass(frozen=True)
class ProgramSeed:
    code: str
    name: str
    branch_mode: BranchMode
    branch_label: str | None
    semesters: int
    branches: list[tuple[str, str]] = field(default_factory=list)
    subjects: list[SubjectSeed] = field(default_factory=list)


PROGRAMS: list[ProgramSeed] = [
    ProgramSeed(
        code="BTECH",
        name="Bachelor of Technology",
        branch_mode=BranchMode.REQUIRED,
        branch_label="Branch",
        semesters=8,
        branches=[
            ("CSE", "Computer Science and Engineering"),
            ("ECE", "Electronics and Communication Engineering"),
            ("ME", "Mechanical Engineering"),
            ("CE", "Civil Engineering"),
            ("EE", "Electrical Engineering"),
        ],
        subjects=[
            SubjectSeed("BT101", "Engineering Mathematics I", 1),
            SubjectSeed("BT102", "Engineering Physics", 1),
            SubjectSeed("BT103", "Programming for Problem Solving", 1),
            SubjectSeed("BT201", "Engineering Mathematics II", 2),
            SubjectSeed("CS301", "Data Structures", 3, "CSE"),
            SubjectSeed("CS302", "Digital Logic Design", 3, "CSE"),
            SubjectSeed("CS401", "Database Management Systems", 4, "CSE"),
            SubjectSeed("CS402", "Operating Systems", 4, "CSE"),
            SubjectSeed("EC301", "Signals and Systems", 3, "ECE"),
            SubjectSeed("EC302", "Analog Electronics", 3, "ECE"),
            SubjectSeed("ME301", "Thermodynamics", 3, "ME"),
            SubjectSeed("CE301", "Structural Analysis", 3, "CE"),
            SubjectSeed("EE301", "Electrical Machines", 3, "EE"),
        ],
    ),
    ProgramSeed(
        code="MBA",
        name="Master of Business Administration",
        branch_mode=BranchMode.OPTIONAL,
        branch_label="Specialization",
        semesters=4,
        branches=[
            ("FIN", "Finance"),
            ("MKT", "Marketing"),
            ("HR", "Human Resource Management"),
        ],
        subjects=[
            SubjectSeed("MBA101", "Principles of Management", 1),
            SubjectSeed("MBA102", "Managerial Economics", 1),
            SubjectSeed("MBA201", "Financial Management", 2),
            SubjectSeed("MBA301", "Investment Analysis", 3, "FIN"),
            SubjectSeed("MBA302", "Consumer Behaviour", 3, "MKT"),
            SubjectSeed("MBA303", "Talent Management", 3, "HR"),
        ],
    ),
    ProgramSeed(
        code="BCA",
        name="Bachelor of Computer Applications",
        branch_mode=BranchMode.NONE,
        branch_label=None,
        semesters=6,
        subjects=[
            SubjectSeed("BCA101", "Fundamentals of Computers", 1),
            SubjectSeed("BCA102", "Programming in C", 1),
            SubjectSeed("BCA201", "Data Structures using C", 2),
            SubjectSeed("BCA301", "Object Oriented Programming with Java", 3),
            SubjectSeed("BCA401", "Web Technologies", 4),
        ],
    ),
]


def _upsert_program(db: Session, seed: ProgramSeed) -> Program:
    program = db.scalar(select(Program).where(Program.code == seed.code))
    if program is None:
        program = Program(code=seed.code)
        db.add(program)
    program.name = seed.name
    program.branch_mode = seed.branch_mode
    program.branch_label = seed.branch_label
    db.flush()
    return program


def _upsert_branch(db: Session, program: Program, code: str, name: str) -> Branch:
    branch = db.scalar(select(Branch).where(Branch.program_id == program.id, Branch.code == code))
    if branch is None:
        branch = Branch(program_id=program.id, code=code)
        db.add(branch)
    branch.name = name
    db.flush()
    return branch


def _upsert_semester(db: Session, program: Program, number: int) -> Semester:
    semester = db.scalar(select(Semester).where(Semester.program_id == program.id, Semester.number == number))
    if semester is None:
        semester = Semester(program_id=program.id, number=number)
        db.add(semester)
        db.flush()
    return semester


def _upsert_subject(
    db: Session, program: Program, seed: SubjectSeed, branches: dict[str, Branch], semesters: dict[int, Semester]
) -> Subject:
    if seed.branch is not None and program.branch_mode == BranchMode.NONE:
        raise ValueError(f"{program.code} has no branches but subject {seed.code} names one")
    subject = db.scalar(select(Subject).where(Subject.program_id == program.id, Subject.code == seed.code))
    if subject is None:
        subject = Subject(program_id=program.id, code=seed.code)
        db.add(subject)
    subject.name = seed.name
    subject.semester_id = semesters[seed.semester].id
    subject.branch_id = branches[seed.branch].id if seed.branch else None
    db.flush()
    return subject


def seed_academics(db: Session) -> None:
    for p in PROGRAMS:
        program = _upsert_program(db, p)
        branches = {code: _upsert_branch(db, program, code, name) for code, name in p.branches}
        semesters = {n: _upsert_semester(db, program, n) for n in range(1, p.semesters + 1)}
        for s in p.subjects:
            _upsert_subject(db, program, s, branches, semesters)


def run(argv: list[str] | None = None) -> None:
    import argparse

    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description="Seed Campus Connection development data.")
    parser.add_argument(
        "--demo-users",
        action="store_true",
        help="also create/reset demo accounts with the public passwords listed in the README (not for production)",
    )
    parser.add_argument(
        "--demo-docs",
        action="store_true",
        help="also add clearly labelled sample documents and announcements (implies --demo-users)",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        seed_academics(db)
        if args.demo_users or args.demo_docs:
            from app.demo_users import seed_demo_users

            created = seed_demo_users(db)
            print(f"Demo accounts ready: {len(created)} (see README → Demo accounts)")
            from app.demo_users import seed_demo_profiles

            print(f"Demo directory profiles ready: {seed_demo_profiles(db)}")
        if args.demo_docs:
            from app.demo_documents import DEMO_DOCS, seed_demo_documents

            added = seed_demo_documents(db)
            print(f"Demo documents ready: {len(DEMO_DOCS)} ({added} newly added)")

            from app.demo_announcements import DEMO_ANNOUNCEMENTS, seed_demo_announcements

            added = seed_demo_announcements(db)
            print(f"Demo announcements ready: {len(DEMO_ANNOUNCEMENTS)} ({added} newly added)")
        db.commit()
        counts = {
            "programs": db.query(Program).count(),
            "branches": db.query(Branch).count(),
            "semesters": db.query(Semester).count(),
            "subjects": db.query(Subject).count(),
        }
    print("Seed complete:", ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    run()
