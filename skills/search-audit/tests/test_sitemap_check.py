import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sitemap_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


SITEMAP = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           '<url><loc>https://a.test/</loc><lastmod>2026-01-01</lastmod></url>'
           '<url><loc>https://a.test/b</loc><lastmod>2026-01-02</lastmod></url></urlset>')


def test_counts_entries(tmp_path):
    f = tmp_path / "sitemap.xml"
    f.write_text(SITEMAP, encoding="utf-8")
    code, out = run("--source", str(f))
    assert code == 0 and out["entries"] == 2


def test_duplicates_flagged(tmp_path):
    f = tmp_path / "sitemap.xml"
    f.write_text(SITEMAP.replace("/b<", "/<"), encoding="utf-8")
    code, out = run("--source", str(f))
    assert "duplicate_urls" in out["issues"]
