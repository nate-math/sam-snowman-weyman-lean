# sam-snowman-weyman-lean

Start with [the current status](notes/STATUS.md) and use the
[research index](notes/README.md) to find the mathematical notes.
Read [the contributor guidance](AGENTS.md) for research practices.
Use the project forum for strategy, collaboration, and the history of attempts.

## Build the offline Lean ZIP

Run on an internet-connected x86-64 Linux machine with Python 3.11 or newer,
Git, curl and [Elan](https://github.com/leanprover/elan) on PATH. The project
pins Lean and Mathlib to 4.36.0. Allow about 15 GB of temporary disk space
on a fresh installation. This step does not require the Python experiment tools.

```sh
python3 tools/alignerr/package.py --plan
python3 tools/alignerr/package.py
(cd .alignerr && sha256sum -c sam-snowman-weyman-lean.zip.sha256)
```

The first command previews the inputs. The second downloads the references,
prepares the Lean dependencies and tests the actual ZIP after extraction.
Use **`.alignerr/sam-snowman-weyman-lean.zip`** after a successful run.
A failed run leaves the previous verified ZIP in place. The builder never
uploads anything. It uses Bubblewrap or unshare to disable networking for
the test when supported and prints a warning if neither is available.

- The ZIP contains the working copies of Git-tracked Lean sources under
  `lean/`, the Lake configuration, an offline proof checker, dependency
  sources, licenses and precompiled public modules. Stage new Lean files
  with Git before packaging. The initial entry point contains no proofs.
- The builder downloads six [papers](tools/alignerr/WORKSPACE.md#references)
  to `.alignerr/references/`. It verifies SHA-256 hashes before including
  them in `references/` and reuses verified copies on subsequent builds.
- The final ZIP may be at most 500,000,000 bytes. Files are stored directly.
  Nested archives and directories named `.git`, `.lake`, `build` or
  `node_modules` are rejected. The experiment runner and private notes
  are left out.
- Edit `IMPORTS` in [the builder](tools/alignerr/package.py) to change the
  precompiled selection. Every preload is tested independently of which
  modules the project already imports. [Imports.lean](tools/alignerr/Imports.lean)
  identifies the Lean core modules required by these preloads and the
  project's sources. A large selection may exceed the cap.

On the offline desktop extract the ZIP and run `python3 offline.py check`.
See [the bundled instructions](tools/alignerr/WORKSPACE.md) for editing
and checking proofs without Lake.

### Optional local references

Put just the PDF and DjVu files you want to share in `.alignerr/books/`.
Git ignores this directory. The builder only includes these files when you
pass `--books`. It lists the filenames and total input size in the preview.

```sh
mkdir -p .alignerr/books
cp -- "$HOME"/Downloads/books1/*.pdf "$HOME"/Downloads/books1/*.djvu .alignerr/books/
python3 tools/alignerr/package.py --books --plan
python3 tools/alignerr/package.py --books
```

The files go into `references/books/` unchanged with their hashes in
`dependencies.json`. Only visible files directly in the directory are
included. A local copy of [Koike–Terada](https://doi.org/10.1016/0021-8693%2887%2990099-8)
can go here too. Check the final size if you add further references.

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
