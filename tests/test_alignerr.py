"""Exercise the ZIP limits and the reference download policy without a network."""
import hashlib
from pathlib import Path
import runpy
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
    monkeypatch.setitem(refs.__globals__, "PAPERS", {"1234.5678v1": expected})
    calls = []

    def download(cmd, check):
        calls.append(cmd[-1])
        Path(cmd[cmd.index("--output") + 1]).write_bytes(good if len(calls) == 1 else b"bad")

    monkeypatch.setattr("subprocess.run", download)
    pdf = refs() / "1234.5678v1.pdf"
    assert pdf.read_bytes() == good
    refs()
    assert calls == ["https://arxiv.org/pdf/1234.5678v1"]
    pdf.write_bytes(b"damaged")
    with pytest.raises(ValueError, match="PDF"):
        refs()


def test_bad_zip_rejected_before_extraction(tmp_path):
    path = tmp_path / "bad.zip"
    with ZipFile(path, "w") as z:
        z.writestr("vendor/runtime.tar.gz", b"bad")
    with pytest.raises(ValueError):
        package["verify"](path, tmp_path)
    assert not (tmp_path / "workspace").exists()
