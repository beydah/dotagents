import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "incident_new.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_has_status():
    _, out = run("--selftest")
    assert "status" in out


def test_dry_run_does_not_write(tmp_path):
    code, out = run("Disk full on web", "--dir", str(tmp_path), "--date", "2026-12-20")
    assert code == 0 and out["written"] is False
    assert out["path"].endswith("261220_disk-full-on-web.toon") and not list(tmp_path.iterdir())


def test_write_fills_placeholders(tmp_path):
    code, out = run("TLS expired", "--dir", str(tmp_path), "--system", "web", "--write")
    body = Path(out["path"]).read_text(encoding="utf-8")
    assert code == 0 and "{{" not in body and "web" in body


def test_missing_title_errors():
    code, out = run()
    assert code == 1 and out["status"] == "error"
