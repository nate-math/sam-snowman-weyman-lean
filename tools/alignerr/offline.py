"""Run the extracted Lean workspace on Linux without Lake or network access."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT / "lean"
VENDOR = ROOT / "vendor"
LEAN = VENDOR / "lean/bin/lean"


def verify():
    files = json.loads((ROOT / "dependencies.json").read_text())
    for name, expected in files.items():
        with (ROOT / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                sys.exit(f"Damaged dependency: {name}. Extract a fresh copy.")
    print(f"Verified {len(files):,} dependency files.", flush=True)


def compile_files(targets, out):
    # Lean's --setup accepts only the public interfaces and IR needed here.
    # Leave imports unspecified so Lean reads the edited header each time.
    paths = [PROJECT, VENDOR / "lean/src/lean", *sorted((VENDOR / "sources").iterdir())]
    env = dict(os.environ, LEAN_SRC_PATH=os.pathsep.join(map(str, paths)), LEAN_PATH=str(out))
    for key in ("LEAN_SYSROOT", "LEAN_GITHASH", "LEAN_PREFIX"):
        env.pop(key, None)
    env.setdefault("LEAN_NUM_THREADS", "4")
    arts = {}
    for obj in (VENDOR / "modules").glob("*.olean"):
        ir = [str(f) for f in (obj.with_suffix(".ir.sig"), obj.with_suffix(".ir")) if f.is_file()]
        arts[obj.stem] = [[str(obj)], ir]
    setup = out / "setup.json"
    active, done = set(), set()

    def visit(src):
        if src in done:
            return
        if src in active:
            sys.exit(f"Circular Lean import at {src}")
        if not src.is_relative_to(PROJECT) or src.suffix != ".lean" or not src.is_file():
            sys.exit(f"Expected a Lean source under lean/: {src}")
        active.add(src)
        rel = src.relative_to(PROJECT)
        deps = subprocess.check_output([LEAN, "--src-deps", rel], cwd=PROJECT, env=env, text=True)
        for line in deps.splitlines():
            dep = (PROJECT / line).resolve()
            if dep.is_relative_to(PROJECT):
                visit(dep)
        name = ".".join(rel.with_suffix("").parts)
        if name in arts:
            sys.exit(f"Project module shadows a dependency: {name}")
        setup.write_text(json.dumps(dict(name=name, isModule=True, importArts=arts,
                                        dynlibs=[], plugins=[], options={})))
        obj = out / rel.with_suffix(".olean")
        obj.parent.mkdir(parents=True, exist_ok=True)
        print(f"Checking {rel}", flush=True)
        subprocess.run([LEAN, f"--setup={setup}", "-o", obj, rel], cwd=PROJECT, env=env, check=True)
        done.add(src)
        active.remove(src)

    for target in targets:
        visit((PROJECT / target).resolve())


def main():
    args = sys.argv[1:] or ["check"]
    if args == ["check"]:
        verify()
        targets = json.loads((ROOT / "bundle.json").read_text())["targets"]
    elif len(args) > 1 and args[0] == "lean":
        targets = args[1:]
    else:
        sys.exit("Use python3 offline.py check or python3 offline.py lean FILE.lean ...")
    # Some ZIP extractors strip the executable bit.
    LEAN.chmod(LEAN.stat().st_mode | 0o100)
    subprocess.run([LEAN, "--version"], check=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as out:
        compile_files(targets, Path(out))
    print("Lean checks passed.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
