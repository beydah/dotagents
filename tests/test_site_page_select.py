import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "site_page_select.py"


def load():
    spec = importlib.util.spec_from_file_location("site_page_select", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout
def sitemap(urls):
    body = "".join(f"<url><loc>{u}</loc></url>" if isinstance(u, str) else
                   f"<url><loc>{u[0]}</loc><lastmod>{u[1]}</lastmod></url>" for u in urls)
    return f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


BASE = "https://example.com"
URLS = [BASE + "/", BASE + "/about", BASE + "/contact", BASE + "/blog/a", BASE + "/blog/b", BASE + "/blog/c",
        BASE + "/services/x", BASE + "/services/y/deep", BASE + "/tag/news", BASE + "/feed/",
        BASE + "/blog/page/2", BASE + "/img/logo.png", BASE + "/search?q=1", BASE + "/about/"]


def test_parse_sitemap_and_index():
    mod = load()
    entries, children = mod.parse_sitemap(sitemap([(BASE + "/a", "2026-01-02")]))
    assert entries[0]["lastmod"] == "2026-01-02" and children == []
    idx = '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://example.com/s1.xml</loc></sitemap></sitemapindex>'
    assert mod.parse_sitemap(idx) == ([], ["https://example.com/s1.xml"])


def test_noise_excluded_and_duplicates_removed():
    mod = load()
    res = mod.select([{"url": u, "lastmod": "", "priority": 0.5} for u in URLS], limit=50)
    urls = [s["url"] for s in res["selected"]]
    assert urls[0] == BASE + "/"
    assert not any(x in u for u in urls for x in ("/tag/", "/feed", "/page/2", ".png", "?q="))
    assert len(urls) == len(set(u.rstrip("/") for u in urls)) and res["excluded"] == 5


def test_limit_and_section_round_robin():
    mod = load()
    res = mod.select([{"url": u, "lastmod": "", "priority": 0.5} for u in URLS], limit=5)
    assert res["status"] == "pass" and len(res["selected"]) == 5
    sections = {s["section"] for s in res["selected"]}
    assert {"blog", "services"} <= sections


def test_newer_lastmod_wins_within_same_depth():
    mod = load()
    entries = [{"url": BASE + "/old", "lastmod": "2020-01-01", "priority": 0.5},
               {"url": BASE + "/new", "lastmod": "2026-05-01", "priority": 0.5}]
    res = mod.select(entries, limit=1)
    assert res["selected"][0]["url"] == BASE + "/new"


def test_cli_local_sitemap_with_index_and_warn_when_few(tmp_path):
    (tmp_path / "s1.xml").write_text(sitemap([BASE + "/", BASE + "/p"]), encoding="utf-8")
    idx = tmp_path / "index.xml"
    idx.write_text(f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>{tmp_path / "s1.xml"}</loc></sitemap></sitemapindex>', encoding="utf-8")
    code, out = cli(idx, "--limit", "10", "--json")
    data = json.loads(out)
    assert code == 0 and data["status"] == "warn" and len(data["selected"]) == 2


def test_cli_bad_input_fails(tmp_path):
    code, out = cli(tmp_path / "missing.xml", "--json")
    assert code == 1 and json.loads(out)["status"] == "fail"
