"""Smoke-test the generated research command and its run records."""

import hashlib
import json
import subprocess
from pathlib import Path


CONFIG = Path(__file__).resolve().parents[1] / "experiments/squares.toml"


def test_experiment_records_data_and_checksum(tmp_path):
    subprocess.run(
        ["research", "run", "squares", "--config", str(CONFIG), "--run-id", "test-run"],
        cwd=tmp_path,
        check=True,
    )
    directory = tmp_path / "artifacts/runs/test-run"
    record = json.loads((directory / "manifest.json").read_text())
    assert record["status"] == "completed"
    assert record["parameters"] == {"start": 0, "stop": 100}
    output = next(item for item in record["outputs"] if item["path"] == "squares.csv")
    expected = hashlib.sha256((directory / "squares.csv").read_bytes()).hexdigest()
    assert output["sha256"] == expected
    assert (directory / "squares.csv").read_text().splitlines()[-1] == "99,9801"


def test_failed_experiment_leaves_a_record(tmp_path):
    config = tmp_path / "invalid.toml"
    config.write_text("[parameters]\nstart = 5\nstop = 4\n")
    run = subprocess.run(
        ["research", "run", "squares", "--config", str(config), "--run-id", "failed-run"],
        cwd=tmp_path,
    )
    assert run.returncode != 0
    record_file = tmp_path / "artifacts/runs/failed-run/manifest.json"
    record = json.loads(record_file.read_text())
    assert record["status"] == "failed"
    assert "integer bounds" in record["error"]
