import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "robots_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


def test_ai_bot_status(tmp_path):
    f = tmp_path / "robots.txt"
    f.write_text("User-agent: *\nAllow: /\nUser-agent: CCBot\nDisallow: /\nSitemap: https://a.test/sitemap.xml\n", encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["ai_bots"]["CCBot"] == "blocked" and out["sitemaps"] == ["https://a.test/sitemap.xml"]


def test_root_disallow_fails(tmp_path):
    f = tmp_path / "robots.txt"
    f.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["status"] == "fail" and code == 1


def test_crawler_tiers_distinguish_search_vs_training(tmp_path):
    f = tmp_path / "robots.txt"
    f.write_text(
        "User-agent: *\nAllow: /\n"
        "User-agent: GPTBot\nDisallow: /\n"
        "User-agent: OAI-SearchBot\nAllow: /\n"
        "User-agent: PerplexityBot\nDisallow: /\n"
        "Sitemap: https://a.test/sitemap.xml\n",
        encoding="utf-8",
    )
    code, out = run("--source", str(f))
    assert code == 0
    assert out["crawler_tiers"]["training"]["GPTBot"] == "blocked"
    assert out["crawler_tiers"]["search_retrieval"]["OAI-SearchBot"] == "allowed"
    assert out["crawler_tiers"]["search_retrieval"]["PerplexityBot"] == "blocked"
    assert any("ai_search_retrieval_blocked:PerplexityBot" in i for i in out["issues"])
