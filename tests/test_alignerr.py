"""Exercise the ZIP limits and the reference download policy without a network."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import pytest

BUILDER = Path(__file__).resolve().parents[1] / "tools/alignerr/package.py"
package = runpy.run_path(str(BUILDER))


@pytest.mark.parametrize("name", [
    "runtime.tar.gz", "a/b.TGZ", "nested.ZIP", "x.whl", "other.tar.zst",
    ".git/HEAD", "a/BuiLD/data", "node_modules/lib/x", "lean/.lake/config",
    "../secret", "a/../b", "/absolute", r"bad\name",
])
def test_reject_filtered_paths(name):
    with pytest.raises(ValueError):
        package["check_name"](name)


def test_valid_paths_and_decimal_limit():
    for name in ("vendor/modules/Lake.Build.Trace.olean", "references/1209.3509v2.pdf"):
        package["check_name"](name)
    package["check_size"](500_000_000)
    with pytest.raises(ValueError):
        package["check_size"](500_000_001)


def test_reference_cache_revalidates_files(tmp_path, monkeypatch):
    refs = package["references"]
    good = b"%PDF-1.4\nreference"
    expected = hashlib.sha256(good).hexdigest()
    monkeypatch.setitem(refs.__globals__, "WORK", tmp_path)
    url = "https://example.com/article/paper.pdf"
    monkeypatch.setitem(refs.__globals__, "PAPERS", {"1234.5678v1.pdf": (url, expected)})
    calls = []

    def download(cmd, check):
        calls.append(cmd[-1])
        Path(cmd[cmd.index("--output") + 1]).write_bytes(good if len(calls) == 1 else b"bad")

    monkeypatch.setattr("subprocess.run", download)
    pdf = refs() / "1234.5678v1.pdf"
    assert pdf.read_bytes() == good
    refs()
    assert calls == [url]
    pdf.write_bytes(b"damaged")
    with pytest.raises(ValueError, match="PDF"):
        refs()


@pytest.mark.parametrize("name", [
    "references/books/algebra.pdf", "references/books/1209.3509v2.pdf",
    "references/howe.pdf", "references/jpw-1981.pdf", "references/extra.txt",
    "vendor/notes.PDF", "textbook.DjVu",
])
def test_zip_rejects_unlisted_references(name):
    with pytest.raises(ValueError, match="Unexpected reference"):
        package["check_name"](name)


def test_zip_includes_only_pinned_arxiv_papers(tmp_path, monkeypatch):
    scope = package["write_zip"].__globals__
    monkeypatch.setitem(scope, "WORK", tmp_path)
    monkeypatch.setitem(scope, "LEAN", tmp_path)
    monkeypatch.setitem(scope, "CONFIG", ())
    monkeypatch.setitem(scope, "vendor_files", lambda *_: ())
    books = tmp_path / "books"
    books.mkdir()
    (books / "algebra.pdf").write_bytes(b"%PDF-1.4")
    (books / "representation.djvu").write_bytes(b"AT&TFORM")
    cache = tmp_path / "references"
    cache.mkdir()
    (cache / "howe.pdf").write_bytes(b"%PDF-1.4")
    (cache / "jpw-1981.pdf").write_bytes(b"%PDF-1.4")
    ids = {"1209.3509v2", "1302.5859v2", "1101.5887v1", "1303.0546v3"}
    expected = {f"references/{paper}.pdf" for paper in ids}
    for paper in ids:
        (cache / f"{paper}.pdf").write_bytes(b"%PDF-1.4")
    output = tmp_path / "test.zip"
    package["write_zip"](output, [], cache, tmp_path, {}, set())
    with ZipFile(output) as z:
        assert {n for n in z.namelist() if n.startswith("references/")} == expected
        assert set(json.loads(z.read("dependencies.json"))) == expected
        manifest = json.loads(z.read("bundle.json"))
        assert "books" not in manifest
        assert set(manifest["references"]) == {f"https://arxiv.org/pdf/{p}" for p in ids}


def test_old_books_option_is_rejected(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["package.py", "--books"])
    with pytest.raises(SystemExit) as exc:
        package["main"]()
    assert exc.value.code == 2


def test_verify_uses_running_interpreter_despite_pyenv_shim(tmp_path, monkeypatch):
    shim = tmp_path / "python3.12"
    shim.write_text("#!/bin/sh\nexit 127\n")
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    path = tmp_path / "test.zip"
    with ZipFile(path, "w") as z:
        z.writestr("lean/Research.lean", "module\n")
        z.writestr("offline.py", (
            "import sys\n"
            "from pathlib import Path\n"
            "Path(sys.argv[1] + '.txt').write_text(sys.executable)\n"
        ))
    package["verify"](path, tmp_path)
    for step in ("check", "lean"):
        assert (tmp_path / "workspace" / f"{step}.txt").read_text() == sys.executable


def test_bad_zip_rejected_before_extraction(tmp_path):
    path = tmp_path / "bad.zip"
    with ZipFile(path, "w") as z:
        z.writestr("vendor/runtime.tar.gz", b"bad")
    with pytest.raises(ValueError):
        package["verify"](path, tmp_path)
    assert not (tmp_path / "workspace").exists()
