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


def test_local_books_are_opt_in_and_byte_identical(tmp_path, monkeypatch):
    scope = package["local_books"].__globals__
    monkeypatch.setitem(scope, "WORK", tmp_path)
    monkeypatch.setitem(scope, "LEAN", tmp_path)
    monkeypatch.setitem(scope, "CONFIG", ())
    monkeypatch.setitem(scope, "PAPERS", {})
    monkeypatch.setitem(scope, "vendor_files", lambda *_: ())
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "Björner & Brenti.pdf").write_bytes(b"%PDF-1.4\nexample")
    (folder / "Fulton Harris.djvu").write_bytes(b"AT&TFORM\x00\x00")
    (folder / ".hidden.pdf").write_bytes(b"%PDF-private")
    (folder / "other.zip").write_bytes(b"unrelated")
    books = package["local_books"]()
    assert [p.name for p in books] == ["Björner & Brenti.pdf", "Fulton Harris.djvu"]
    output = tmp_path / "test.zip"
    args = (output, [], tmp_path, tmp_path, {}, set())
    package["write_zip"](*args)
    with ZipFile(output) as z:
        assert not any("books/" in name for name in z.namelist())
    package["write_zip"](*args, books=books)
    with ZipFile(output) as z:
        assert json.loads(z.read("bundle.json"))["books"] == [b.name for b in books]
        hashes = json.loads(z.read("dependencies.json"))
        for book in books:
            path = f"references/books/{book.name}"
            assert z.read(path) == book.read_bytes()
            assert hashes[path] == package["digest"](book)


def test_empty_symlink_and_mislabeled_books_rejected(tmp_path, monkeypatch):
    books = package["local_books"]
    monkeypatch.setitem(books.__globals__, "WORK", tmp_path)
    folder = tmp_path / "books"
    folder.mkdir()
    with pytest.raises(ValueError, match="No PDF"):
        books()
    bad = folder / "book.pdf"
    bad.symlink_to(__file__)
    with pytest.raises(ValueError, match="regular"):
        books()
    bad.unlink()
    bad.write_bytes(b"PK\x03\x04")
    with pytest.raises(ValueError, match="format"):
        books()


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
