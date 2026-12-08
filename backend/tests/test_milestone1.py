from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.models import Branch, BranchMode, Program, Role, Semester, Subject, User
from app.seed import seed_academics
from tests.conftest import STUDENT_CSE, alembic_config


def _counts(db):
    return tuple(db.scalar(select(func.count()).select_from(m)) for m in (Program, Branch, Semester, Subject))


# --- Health -----------------------------------------------------------------


def test_health_reports_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.json()["database"] == "ok"


# --- Migrations -------------------------------------------------------------


def test_migrations_create_schema_and_downgrade_cleanly(tmp_path: Path):
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    cfg = alembic_config(url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    assert {"programs", "branches", "semesters", "subjects", "users", "sessions", "faculty_assignments"} <= tables

    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    engine.dispose()


# --- Seed data --------------------------------------------------------------


def test_seed_is_repeatable_without_duplicates(db):
    before = _counts(db)
    seed_academics(db)
    seed_academics(db)
    db.commit()
    assert _counts(db) == before
    assert before == (3, 8, 18, 24)  # 3 programs, 5+3 branches, 8+4+6 semesters, 13+6+5 subjects


def test_programs_branch_modes(db):
    modes = {p.code: p.branch_mode for p in db.scalars(select(Program))}
    assert modes == {"BTECH": BranchMode.REQUIRED, "MBA": BranchMode.OPTIONAL, "BCA": BranchMode.NONE}


def test_bca_has_no_branches_and_subjects_need_none(db):
    bca = db.scalar(select(Program).where(Program.code == "BCA"))
    assert bca.branches == []
    assert len(bca.semesters) == 6
    subjects = db.scalars(select(Subject).where(Subject.program_id == bca.id)).all()
    assert subjects and all(s.branch_id is None for s in subjects)


def test_bca_student_can_exist_without_branch(db):
    bca = db.scalar(select(Program).where(Program.code == "BCA"))
    sem1 = bca.semesters[0]
    user = User(
        full_name="Test Student",
        email="bca.student@test.local",
        password_hash="not-a-real-hash",
        role=Role.STUDENT,
        program_id=bca.id,
        semester_id=sem1.id,
    )
    db.add(user)
    db.flush()
    assert user.id is not None and user.branch_id is None
    db.rollback()


def test_branch_codes_unique_within_program(db):
    btech = db.scalar(select(Program).where(Program.code == "BTECH"))
    db.add(Branch(program_id=btech.id, code="CSE", name="Duplicate"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_foreign_keys_enforced(db):
    db.add(Branch(program_id=99999, code="X", name="Orphan"))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


# --- Academic structure API ---------------------------------------------------


def test_programs_endpoint_returns_structure(login_as):
    res = login_as(STUDENT_CSE).get("/api/academics/programs")
    assert res.status_code == 200
    by_code = {p["code"]: p for p in res.json()}
    assert set(by_code) == {"BTECH", "MBA", "BCA"}
    assert len(by_code["BTECH"]["branches"]) == 5
    assert by_code["MBA"]["branch_label"] == "Specialization"
    assert by_code["BCA"]["branches"] == []
    assert by_code["BCA"]["branch_mode"] == "none"
    assert [s["number"] for s in by_code["BCA"]["semesters"]] == [1, 2, 3, 4, 5, 6]


def test_subjects_filter_includes_common_subjects(login_as, db):
    btech = db.scalar(select(Program).where(Program.code == "BTECH"))
    cse = next(b for b in btech.branches if b.code == "CSE")
    res = login_as(STUDENT_CSE).get("/api/academics/subjects", params={"program_id": btech.id, "branch_id": cse.id})
    codes = {s["code"] for s in res.json()}
    assert {"BT101", "CS301"} <= codes  # common + CSE-specific
    assert "EC301" not in codes  # other branch excluded
