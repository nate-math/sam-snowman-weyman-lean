"""Build and test an offline Lean ZIP for the Littlewood complexes project."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
LEAN = ROOT / "lean"
WORK = ROOT / ".alignerr"
OUTPUT = WORK / "sam-snowman-weyman-lean.zip"
LIMIT = 500_000_000  # Decimal MB, including the ZIP directory and headers.
SKIP = {".git", ".lake", "node_modules", "build", "__pycache__", ".."}
ARCHIVES = {".zip", ".whl", ".jar", ".tar", ".gz", ".tgz", ".bz2", ".xz",
            ".zst", ".lz4", ".ltar", ".7z", ".rar", ".a"}
CONFIG = ("lean-toolchain", "lakefile.toml", "lake-manifest.json")
# Local filename, HTTPS source and expected SHA-256. Pin arXiv revisions.
PAPERS = {
    "1209.3509v2.pdf": ("https://arxiv.org/pdf/1209.3509v2",
                        "fd57e5282afa0c1749feff06e75f44fbd60a18deb5974affd821275be7289ccd"),
    "1302.5859v2.pdf": ("https://arxiv.org/pdf/1302.5859v2",
                        "7d0bcd29e5dc64b304675d4e441d75e563df1bf285956a274f4497f70ffa8841"),
    "1101.5887v1.pdf": ("https://arxiv.org/pdf/1101.5887v1",
                        "cdc5ff21e8d08bc0cbc645baddd0a2fb3de21a525d10063a604e79f51fef22ec"),
    "1303.0546v3.pdf": ("https://arxiv.org/pdf/1303.0546v3",
                        "f2668d86c30e9deabfe837fd5803bb17fead010865b472c8c8f8bea1418f9638"),
    "jpw-1981.pdf": ("https://www.numdam.org/article/AST_1981__87-88__109_0.pdf",
                     "92b7cad2f056c438dd25952d029640e4a3df6238a0cabc079bca61da8e34cd26"),
    "howe.pdf": ("https://marcin-kotowski.github.io/research/howe.pdf",
                 "884088a9e3afab5b0a857a41a338f891e96d9ee58c5dc2cba57996d42beddc71"),
}
# Keep the offline import selection separate from the user's Lean sources.
IMPORTS = (
    "Mathlib.LinearAlgebra.Matrix.Adjugate",
    "Mathlib.Data.Sym.Sym2",
    "Mathlib.Data.Sym.Card",
    "Mathlib.Algebra.MvPolynomial.Eval",
    "Mathlib.LinearAlgebra.Quotient.Basic",
    "Mathlib.Tactic.Ring",
    "Mathlib.Basic.Complex.Basic",
    "Mathlib.Combinatorics.Young.YoungDiagram",
    "Mathlib.RingTheory.MvPolynomial.Groebner",
    "Mathlib.RingTheory.Regular.RegularSequence",
    "Mathlib.LinearAlgebra.ExteriorPower.Basic",
    "Mathlib.Algebra.Homology.HomologicalComplex",
    "Mathlib.Tactic.Linarith",
)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_name(name):
    path = PurePosixPath(name)
    if (not path.parts or path.is_absolute() or path.as_posix() != name or "\\" in name
            or path.suffix.lower() in ARCHIVES or {p.lower() for p in path.parts} & SKIP):
        raise ValueError(f"Disallowed ZIP path: {name}")


def check_size(size):
    if size > LIMIT:
        raise ValueError(f"ZIP is {size:,} bytes, over the {LIMIT:,}-byte upload limit. "
                         "Remove optional books or reduce IMPORTS and rebuild.")


def tracked(folder):
    output = subprocess.check_output(["git", "ls-files", "-z"], cwd=folder)
    return sorted(output.decode().split("\0")[:-1])


def references():
    folder = WORK / "references"
    folder.mkdir(exist_ok=True)
    for paper, (url, expected) in PAPERS.items():
        path = folder / paper
        if path.is_file() and digest(path) == expected:
            continue
        print(f"Downloading {url}", flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            pdf = Path(temp) / path.name
            subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3",
                            "--connect-timeout", "20", "--max-time", "120",
                            "--output", pdf, url], check=True)
            if not pdf.read_bytes().startswith(b"%PDF-") or digest(pdf) != expected:
                raise ValueError(f"PDF or SHA-256 check failed for {url}")
            pdf.replace(path)
    return folder


def local_books():
    folder = WORK / "books"
    if not folder.is_dir() or folder.resolve() != folder:
        raise ValueError(f"Create a real directory for --books at {folder}")
    books = []
    for path in sorted(folder.iterdir()):
        if path.name.startswith(".") or path.suffix.lower() not in {".pdf", ".djvu"}:
            continue
        check_name(f"references/books/{path.name}")
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular book file: {path}")
        with path.open("rb") as f:
            magic = b"%PDF-" if path.suffix.lower() == ".pdf" else b"AT&TFORM"
            if f.read(len(magic)) != magic:
                raise ValueError(f"Unexpected file format for {path}")
        books.append(path)
    if not books:
        raise ValueError(f"No PDF or DjVu files found in {folder}")
    return books


def prepare(targets):
    # Use the checkout's pinned toolchain and Lake workspace. A full local cache
    # is fine: only the transitive imports reported by Lake enter the archive.
    env = dict(os.environ, MATHLIB_NO_CACHE_ON_UPDATE="1", GIT_TERMINAL_PROMPT="0")
    env.setdefault("LEAN_NUM_THREADS", "4")

    def run(*args, capture=False):
        return subprocess.run(args, cwd=LEAN, env=env, check=True, text=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    pin = (LEAN / "lean-toolchain").read_text().strip()
    if pin != "leanprover/lean4:v4.36.0" or run("lean", "-V", capture=True).strip() != "4.36.0":
        raise ValueError("This offline module format requires the project's Lean 4.36.0.")
    toolchain = Path(run("lean", "--print-prefix", capture=True).strip()).resolve()
    manifest = (LEAN / "lake-manifest.json").read_bytes()
    packages = {p["name"]: p["rev"] for p in json.loads(manifest)["packages"]}
    run("lake", "exe", "cache", "get", *IMPORTS)
    run("lake", "build")
    modules = set()
    with tempfile.NamedTemporaryFile(mode="w", prefix="Bundle", suffix=".lean", dir=LEAN) as f:
        f.write("module\n" + "".join(f"import {m}\n" for m in IMPORTS))
        f.flush()
        files = [Path(f.name).name, *targets]
        for name in files:
            setup = json.loads(run("lake", "setup-file", name, capture=True))
            for obj, _ in setup["importArts"].values():
                path = (LEAN / obj[0]).resolve()
                if path.is_relative_to(LEAN / ".lake/packages"):
                    modules.add(path)
        # Keep all the IR for the imported modules. Dropping IR wholesale
        # breaks the Lean interpreter even when the public interface exists.
        names = run("lake", "env", "lean", "--run", TOOLS / "Imports.lean", *files,
                    capture=True).splitlines()
        core = toolchain / "lib/lean"
        for name in names:
            obj = core / (name.replace(".", "/") + ".olean")
            if obj.is_file():
                modules.add(obj)
    if (LEAN / "lake-manifest.json").read_bytes() != manifest:
        raise ValueError("Lake changed the lockfile. Review the dependency revisions and rerun.")
    for name, rev in packages.items():
        repo = LEAN / ".lake/packages" / name
        head = run("git", "-C", repo, "rev-parse", "HEAD", capture=True).strip()
        if head != rev or run("git", "-C", repo, "status", "--porcelain", "-uno", capture=True):
            raise ValueError(f"Expected a clean pinned checkout of {name} at {rev}")
    return toolchain, packages, modules


def vendor_files(toolchain, packages, modules):
    for name in ("LICENSE", "LICENSES", "bin/lean"):
        yield "vendor/lean/" + name, toolchain / name
    core = toolchain / "lib/lean"
    for path in sorted(core.glob("*.so")):
        if path.name.startswith(("libInit_shared", "libleanshared")):
            yield "vendor/lean/lib/lean/" + path.name, path
    for path in sorted((toolchain / "src/lean").rglob("*.lean")):
        if path.relative_to(toolchain / "src/lean").parts[0] != "lake":
            yield "vendor/lean/" + path.relative_to(toolchain).as_posix(), path
    for name in sorted(packages):
        repo = LEAN / ".lake/packages" / name
        for rel in tracked(repo):
            if (rel in {"LICENSE", "NOTICE", "LICENSES", *CONFIG} or
                    rel.endswith(".lean") and not rel.startswith((".", "scripts/"))):
                yield f"vendor/sources/{name}/{rel}", repo / rel

    # Flatten module names: preserve names like Lake.Build.Trace without
    # introducing a Build directory that the desktop upload filter would drop.
    for obj in sorted(modules):
        if obj.is_relative_to(core):
            lib = core
        else:
            package = obj.relative_to(LEAN / ".lake/packages").parts[0]
            lib = LEAN / ".lake/packages" / package / ".lake/build/lib/lean"
        for suffix in (".olean", ".ir.sig", ".ir"):
            part = obj.with_suffix(suffix)
            if part.is_file():
                yield "vendor/modules/" + ".".join(part.relative_to(lib).parts), part


def write_zip(path, targets, papers, toolchain, packages, modules, *, books=()):
    dependencies = {}
    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=8) as z:
        def add(name, src, *, dependency=False):
            check_name(name)
            if name in z.NameToInfo:
                raise ValueError(f"Duplicate ZIP member: {name}")
            if not src.is_file() or src.resolve() != src:
                raise ValueError(f"Expected a regular file without symlinks: {src}")
            z.write(src, name)
            if dependency:
                dependencies[name] = digest(src)

        for name in [*CONFIG, *targets]:
            add("lean/" + name, LEAN / name)
        add("offline.py", TOOLS / "offline.py")
        add("README.md", TOOLS / "WORKSPACE.md")
        for paper in PAPERS:
            add(f"references/{paper}", papers / paper, dependency=True)
        for book in books:
            add(f"references/books/{book.name}", book, dependency=True)
        print(f"Packing Lean and {len(modules):,} dependency modules...", flush=True)
        for name, src in vendor_files(toolchain, packages, modules):
            add(name, src, dependency=True)
        info = dict(targets=targets, imports=IMPORTS, packages=packages,
                    references=[url for url, _ in PAPERS.values()],
                    books=[book.name for book in books])
        z.writestr("bundle.json", json.dumps(info, indent=2) + "\n")
        z.writestr("dependencies.json", json.dumps(dependencies, sort_keys=True) + "\n")


def verify(path, temp):
    size = path.stat().st_size
    print(f"Testing a fresh extraction of {size:,} bytes", flush=True)
    check_size(size)
    folder = temp / "workspace"
    with ZipFile(path) as z:
        for name in z.namelist():
            check_name(name)
        z.extractall(folder)
    # Exercise every preload even when the project itself has no imports yet.
    probe = folder / "lean/BundleTest.lean"
    if probe.exists():
        raise ValueError(f"Reserved test path already in use: {probe}")
    probe.write_text("module\n" + "".join(f"import {m}\n" for m in IMPORTS))
    # A pyenv shim on PATH can lose its selected version in the clean environment.
    python = sys.executable
    env = dict(HOME=str(temp), PATH="/usr/bin:/bin", LANG="C.UTF-8")
    # A read-only bind of / alone leaves devices inaccessible to Lean.
    for prefix in (["bwrap", "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev",
                    "--bind", str(temp), str(temp)],
                   ["unshare", "--user", "--map-root-user", "--net"]):
        if shutil.which(prefix[0]) and subprocess.run([*prefix, "/bin/true"], env=env,
                                                     stderr=subprocess.DEVNULL).returncode == 0:
            print(f"Verifying with networking disabled via {prefix[0]}", flush=True)
            break
    else:
        prefix = []
        print("Network isolation unavailable. Testing with an empty HOME and clean PATH.",
              file=sys.stderr)
    for args in (["check"], ["lean", probe.name]):
        subprocess.run([*prefix, python, "-I", "offline.py", *args],
                       cwd=folder, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="show the inputs without downloading")
    parser.add_argument("--books", action="store_true",
                        help="include local PDF and DjVu files from .alignerr/books/")
    args = parser.parse_args()
    targets = [name for name in tracked(LEAN) if name.endswith(".lean")]
    if "Research.lean" not in targets:
        sys.exit("Expected a tracked lean/Research.lean")
    print("Lean sources:", *targets)
    print("References:", *(url for url, _ in PAPERS.values()), sep="\n  ")
    books = local_books() if args.books else []
    if books:
        size = sum(book.stat().st_size for book in books)
        print(f"Local books ({len(books)}, {size:,} bytes):", *(b.name for b in books), sep="\n  ")
    print("Output:", OUTPUT, f"(maximum {LIMIT:,} bytes)", flush=True)
    if args.plan:
        print("Mathlib preloads:", *IMPORTS, sep="\n  ")
        return
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        sys.exit("Build on x86-64 Linux.")
    if WORK.is_symlink():
        sys.exit("Use a real directory for .alignerr.")
    WORK.mkdir(exist_ok=True)
    papers = references()
    inputs = prepare(targets)
    with tempfile.TemporaryDirectory(dir=WORK) as td:
        temp = Path(td)
        candidate = temp / "candidate.zip"
        write_zip(candidate, targets, papers, *inputs, books=books)
        verify(candidate, temp)
        checksum = digest(candidate)
        candidate.replace(OUTPUT)
    OUTPUT.with_suffix(".zip.sha256").write_text(f"{checksum}  {OUTPUT.name}\n")
    print(f"Verified {OUTPUT}\nSHA-256 {checksum}")


if __name__ == "__main__":
    main()
