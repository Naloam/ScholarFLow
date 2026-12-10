from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import uvicorn


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = PROJECT_ROOT / "backend"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("SCHOLARFLOW_OFFLINE_LLM", "1")
os.environ.setdefault(
    "DATABASE_URL",
    f"sqlite+pysqlite:///{(PROJECT_ROOT / '.tmp' / 'e2e' / 'backend.sqlite3').resolve()}",
)
os.environ.setdefault("DATA_DIR", str((PROJECT_ROOT / ".tmp" / "e2e" / "data").resolve()))

from config.db import engine  # noqa: E402
from services.research_harness.pipeline import ALL_STEPS  # noqa: E402
from main import app  # noqa: E402
import models  # noqa: F401, E402
from models.base import Base  # noqa: E402


def _sqlite_path(db_url: str) -> Path | None:
    if db_url.startswith("sqlite:///"):
        return Path(db_url.removeprefix("sqlite:///"))
    if db_url.startswith("sqlite+pysqlite:///"):
        return Path(db_url.removeprefix("sqlite+pysqlite:///"))
    return None


def _reset_e2e_state(*, data_dir: Path, db_url: str) -> None:
    if os.getenv("SCHOLARFLOW_E2E_RESET", "1") != "1":
        return
    if data_dir.exists():
        shutil.rmtree(data_dir)
    db_path = _sqlite_path(db_url)
    if db_path is None:
        return
    for candidate in (
        db_path,
        db_path.with_name(f"{db_path.name}-shm"),
        db_path.with_name(f"{db_path.name}-wal"),
    ):
        if candidate.exists():
            candidate.unlink()


def _seed_fixture_workspace(data_dir: Path) -> None:
    """Seed a synthetic, offline fixture; never copy private experiment output."""
    dest = data_dir / "research_workspace" / "e2e_negative_fixture"
    stamp = "2026-01-01T00:00:00Z"
    artifacts = {
        "project.json": json.dumps({
            "project_id": dest.name,
            "idea": "Synthetic CI fixture",
            "status": "done",
            "created_at": stamp,
            "updated_at": stamp,
        }),
        "timeline.jsonl": "".join(
            json.dumps({"step": step, "status": "done", "ts": stamp, "output_files": []}) + "\n"
            for step in ALL_STEPS
        ),
        "artifacts/metrics.json": json.dumps({
            "execution_status": "success",
            "baseline_comparison": {"overall_beats_baseline": False},
        }),
        "research_report.md": "# Synthetic CI fixture\n\nNEGATIVE RESULT: no improvement.\n",
        "reviews/review_round_1.json": json.dumps({
            "weaknesses": [{"severity": "major", "issue": "Synthetic baseline not improved"}],
        }),
        "paper/draft.md": "# Synthetic Evidence-Aware Retrieval\n\n[UNVERIFIED] Improved every dataset.\n",
        "ledger/claim_audit.json": json.dumps({
            "gate": False,
            "total_claims": 1,
            "unverified_count": 1,
            "claims": [{
                "claim_id": "C1",
                "claim": "Improved every dataset.",
                "category": "result",
                "verdict": "unverified",
            }],
        }),
    }
    for name, content in artifacts.items():
        file = dest / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")


def main() -> None:
    data_dir = Path(os.environ["DATA_DIR"])
    db_url = os.environ["DATABASE_URL"]
    db_path = _sqlite_path(db_url)

    _reset_e2e_state(data_dir=data_dir, db_url=db_url)

    data_dir.mkdir(parents=True, exist_ok=True)
    if db_path is not None:
        db_path.parent.mkdir(parents=True, exist_ok=True)

    _seed_fixture_workspace(data_dir)

    Base.metadata.create_all(engine)
    uvicorn.run(
        app,
        host=os.getenv("SCHOLARFLOW_E2E_HOST", "127.0.0.1"),
        port=int(os.getenv("SCHOLARFLOW_E2E_BACKEND_PORT", "8000")),
        log_level=os.getenv("SCHOLARFLOW_E2E_LOG_LEVEL", "warning"),
    )


if __name__ == "__main__":
    main()
