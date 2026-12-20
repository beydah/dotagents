import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "log_redact.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_has_status():
    _, out = run("--selftest")
    assert "status" in out


def test_masks_secrets(tmp_path):
    log = tmp_path / "a.log"
    log.write_text("password=hunter2 Authorization: Bearer abc.def.ghi\n", encoding="utf-8")
    out_f = tmp_path / "a.redacted"
    code, out = run(str(log), "--out", str(out_f), "--write")
    clean = out_f.read_text(encoding="utf-8")
    assert code == 0 and out["total_redactions"] >= 1 and "hunter2" not in clean


def test_missing_file_errors(tmp_path):
    code, out = run(str(tmp_path / "nope.log"))
    assert code == 1 and out["status"] == "error"
