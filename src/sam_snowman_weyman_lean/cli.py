"""Run and retrieve reproducible research experiments."""

import json
from pathlib import Path

from cyclopts import App

from .garage import Garage
from .runs import (
    MANIFEST,
    RUNS,
    execute,
    read_manifest,
    read_parameters,
    revision,
    run_path,
)

app = App(name="research")


@app.command
def run(experiment: str, *, config: Path, run_id: str | None = None) -> None:
    """Run a registered experiment with parameters from a TOML file."""
    execute(experiment, read_parameters(config), run_id=run_id)


@app.command(name="list")
def list_runs(*, experiment: str | None = None) -> None:
    """List local run records, optionally filtered by experiment name."""
    records = [read_manifest(path.parent) for path in RUNS.glob(f"*/{MANIFEST}")]
    for record in sorted(records, key=lambda value: value["started_at"], reverse=True):
        if experiment is None or experiment == record["experiment"]:
            print(record["run_id"], record["status"], record["experiment"])


@app.command
def show(run_id: str, *, remote: bool = False) -> None:
    """Print the run manifest."""
    record = Garage().manifest(run_id) if remote else read_manifest(run_path(run_id))
    print(json.dumps(record, indent=2))


@app.command
def replay(run_id: str, *, remote: bool = False) -> None:
    """Repeat a saved run from a clean checkout of its recorded commit."""
    record = Garage().manifest(run_id) if remote else read_manifest(run_path(run_id))
    if record["git_dirty"] or not record["git_commit"]:
        raise ValueError("the original run did not record a clean Git commit")
    if revision() != (record["git_commit"], False):
        raise ValueError(f"replay from a clean checkout of {record['git_commit']}")
    execute(record["experiment"], record["parameters"], replay_of=run_id)


@app.command
def publish(run_id: str) -> None:
    """Upload a local run and its final manifest to Garage."""
    Garage().publish(run_id)


@app.command
def fetch(
    run_id: str,
    *,
    file: str | None = None,
    destination: Path | None = None,
) -> None:
    """Retrieve and verify a run or one named output from Garage."""
    local = run_path(run_id)
    Garage().fetch(run_id, destination or RUNS.parent / "fetched" / local.name, file)
