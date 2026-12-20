import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "jsonld_extract.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


def test_extracts_types(tmp_path):
    f = tmp_path / "p.html"
    f.write_text('<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization",'
                 '"name":"A","url":"https://a.test/"}</script>', encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["blocks"] == 1 and "Organization" in out["types"]


def test_broken_jsonld_fails(tmp_path):
    f = tmp_path / "p.html"
    f.write_text('<script type="application/ld+json">{bad</script>', encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["status"] == "fail" and code == 1
