from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Branch, Program, Semester


class Ids:
    """Look up seeded academic IDs by code: ids.program("BTECH"), ids.branch("BTECH","CSE"), ids.sem("BTECH",3)."""

    def __init__(self, db: Session):
        self.db = db

    def program(self, code: str) -> int:
        return self.db.scalar(select(Program.id).where(Program.code == code))

    def branch(self, program: str, code: str) -> int:
        return self.db.scalar(
            select(Branch.id).join(Program).where(Program.code == program, Branch.code == code)
        )

    def sem(self, program: str, number: int) -> int:
        return self.db.scalar(
            select(Semester.id).join(Program).where(Program.code == program, Semester.number == number)
        )
