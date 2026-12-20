# sam-snowman-weyman-lean

Start with [the current status](notes/STATUS.md) and use the
[research index](notes/README.md) to find the mathematical notes.
Read [the contributor guidance](AGENTS.md) for research practices.
Use the project forum for strategy, collaboration, and the history of attempts.

## Local setup

```sh
uv sync --locked
uv run --locked pytest
(cd lean && lake exe cache get && lake build)
```

A new copy needs `uv lock` before its first `uv sync --locked`. Commit
`uv.lock` and `.copier-answers.yml`.

## Run an experiment

```sh
uv run --locked research run squares --config experiments/squares.toml
uv run --locked research list --experiment squares
uv run --locked research show RUN_ID
```

Add an experiment in `src/sam_snowman_weyman_lean/experiments.py`, register
its function in `EXPERIMENTS`, and add a TOML file in `experiments/` with a
`[parameters]` table. Give every input an explicit value in that table, use
JSON-compatible values, and document what the output columns mean. The
function receives a fresh output directory and can report progress on stdout.
Put small files you want in the GitHub artifact under `preview/` within the
output directory.

The run directory `artifacts/runs/RUN_ID/` contains data and `manifest.json`.
Record the run ID in the notes when discussing its data. The manifest records
parameters, code and lockfile revisions, status, and output checksums. From
a clean checkout of the recorded commit, `uv run --locked research replay
RUN_ID` uses the saved parameters and creates a fresh run ID. Use `--remote`
to read the original manifest from Garage when it is absent locally.

## Runner and Garage

Configure a Linux self-hosted GitHub runner labeled `math-research`. The
runner needs network access to the Garage endpoint and to GitHub. Set
`GARAGE_ENDPOINT` and `GARAGE_BUCKET` as GitHub Actions repository variables.
Set `GARAGE_REGION` if Garage uses a region other than `garage`. Set
`GARAGE_ACCESS_KEY_ID` and `GARAGE_SECRET_ACCESS_KEY` as Actions secrets for a
key with read and write access to this project's bucket.

Anyone launching remote runs needs permission to dispatch GitHub Actions in
this repository. Set up an authenticated GitHub CLI (`gh`) or an equivalent
tool that can dispatch workflows for the repository.

Use `gh` to launch and watch an experiment.

```sh
gh workflow run run-experiment.yml -f experiment=squares -f config=experiments/squares.toml
gh run watch ACTIONS_RUN_ID
gh run download ACTIONS_RUN_ID
```

The research run ID has the form `gha-ACTIONS_RUN_ID-ATTEMPT`. Fetch a
specific result later using the export workflow:

```sh
gh workflow run export-results.yml -f run_id=RESEARCH_RUN_ID -f file=squares.csv
gh run watch EXPORT_ACTIONS_RUN_ID
gh run download EXPORT_ACTIONS_RUN_ID
```

Use `file=manifest.json` to list the run's outputs. Each export verifies the
data checksum. The dataset remains in Garage after the GitHub artifact
expires. From a machine with direct access to Garage, set the same
`GARAGE_*` connection variables and standard AWS credentials, then use
`uv run --locked research fetch RESEARCH_RUN_ID` to retrieve the whole run.
