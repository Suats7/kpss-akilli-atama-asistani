from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Announcement, OfficialSource, QualificationCode


def test_seeded_models_mark_demo_data_explicitly(db_session: Session) -> None:
    sources = list(db_session.scalars(select(OfficialSource)).all())
    assert len(sources) == 7

    codes = list(db_session.scalars(select(QualificationCode)).all())
    code_ids = {c.code for c in codes}
    assert {"2001", "2023", "3249", "4001", "4611", "6225", "6551"}.issubset(code_ids)

    anns = list(db_session.scalars(select(Announcement)).all())
    assert len(anns) == 10
    assert all(a.is_demo is True and a.verification_status == "DEMO_SAMPLE" for a in anns)
    assert all(a.source_url.startswith("https://") for a in anns)


def test_alembic_upgrade_head_runs_cleanly(tmp_path: Path) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "alembic_check.db"
    env = dict(**__import__("os").environ)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"

    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backend_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert db_path.exists()
