"""Local run records and integrity checks."""

import hashlib
import json
import os
import platform
import re
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from .experiments import EXPERIMENTS

RUNS = Path("artifacts/runs")
MANIFEST = "manifest.json"


def now() -> str:
    return datetime.now(UTC).isoformat()


def run_path(run_id: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", run_id):
        raise ValueError(f"invalid run ID: {run_id!r}")
    return RUNS / run_id


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], text=True, stderr=subprocess.DEVNULL
    ).strip()


def revision() -> tuple[str | None, bool]:
    try:
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except subprocess.CalledProcessError:
        return None, True


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_manifest(directory: Path, record: dict[str, Any]) -> None:
    temporary = directory / ".manifest.tmp"
    temporary.write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    temporary.replace(directory / MANIFEST)


def read_manifest(directory: Path) -> dict[str, Any]:
    return json.loads((directory / MANIFEST).read_text(encoding="utf-8"))


def execute(
    experiment: str,
    parameters: dict[str, Any],
    *,
    run_id: str | None = None,
    replay_of: str | None = None,
) -> dict[str, Any]:
    measure = EXPERIMENTS[experiment]
    run_id = run_id or uuid4().hex
    directory = run_path(run_id)
    commit, dirty = revision()
    lockfile = Path("uv.lock")
    record = {
        "schema_version": 1,
        "run_id": run_id,
        "experiment": experiment,
        "parameters": parameters,
        "git_commit": commit,
        "git_dirty": dirty,
        "uv_lock_sha256": sha256(lockfile) if lockfile.is_file() else None,
        "python": platform.python_version(),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "replay_of": replay_of,
        "started_at": now(),
        "status": "running",
        "outputs": [],
    }
    json.dumps(parameters, allow_nan=False)
    directory.mkdir(parents=True)
    write_manifest(directory, record)
    print(f"Research run {run_id}", flush=True)
    try:
        measure(directory, **parameters)
        record["status"] = "completed"
    except KeyboardInterrupt:
        record["status"] = "interrupted"
        raise
    except Exception as error:
        record["status"] = "failed"
        record["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        record["finished_at"] = now()
        record["outputs"] = [
            {
                "path": path.relative_to(directory).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in sorted(directory.rglob("*"))
            if path.is_file() and path != directory / MANIFEST
        ]
        write_manifest(directory, record)
    return record


def read_parameters(config: Path) -> dict[str, Any]:
    with config.open("rb") as stream:
        parameters = tomllib.load(stream).get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("experiment config must contain a [parameters] table")
    return parameters
