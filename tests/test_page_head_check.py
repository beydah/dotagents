import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "page_head_check.py"


def load():
    spec = importlib.util.spec_from_file_location("page_head_check", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout
GOOD = """<!doctype html><html lang="en"><head>
<title>Complete Guide to Home Composting</title>
<meta name="description" content="Learn how to start a compost bin at home with simple steps, the right materials and common fixes.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="https://example.com/composting">
<meta property="og:title" content="Guide"><meta property="og:description" content="d"><meta property="og:image" content="https://example.com/i.png">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Article","headline":"Composting"}</script>
</head><body><h1>Home Composting Guide</h1></body></html>"""


def test_good_page_passes():
    mod = load()
    res = mod.analyze(GOOD, "https://example.com/composting")
    assert [p for p in res["problems"] if p["level"] != "warn"] == []
    assert res["problems"] == [] and res["jsonld"][0]["types"] == ["Article"]


def test_missing_basics_reported():
    mod = load()
    res = mod.analyze("<html><body><h1>A</h1><h1>B</h1></body></html>")
    msgs = " | ".join(p["message"] for p in res["problems"])
    assert "missing <title>" in msgs and "meta description" in msgs and "canonical" in msgs and "2 <h1>" in msgs


def test_canonical_other_host_warns():
    mod = load()
    res = mod.analyze(GOOD, "https://other.org/composting")
    assert any("another host" in p["message"] for p in res["problems"])


@pytest.mark.parametrize("block,issue", [
    ('// <![CDATA[\n{"@type":"Article","headline":"x"}\n// ]]>', "cdata"),
    ('{"@type":"Article","headline":"<p>x</p>"} <p>', "html"),
    ('{&quot;@type&quot;:&quot;Article&quot;}', "entities"),
    ('{"@type":"Article","headline":“x”}', "smart-quotes"),
    ('{"@type":"Article","headline":"x",}', "trailing-comma"),
    ('{"@type": ', "invalid"),
])
def test_jsonld_diagnosis_codes(block, issue):
    mod = load()
    assert mod.diagnose_jsonld(block)["issue"] == issue


def test_jsonld_required_properties_and_cdata_fix():
    mod = load()
    assert mod.diagnose_jsonld('{"@type":"FAQPage"}')["missing"] == ["FAQPage.mainEntity"]
    assert mod.diagnose_jsonld('// <![CDATA[\n{"@type":"Person","name":"A"}\n// ]]>')["fix"] == "strip-cdata"


def test_run_local_files_and_cli(tmp_path):
    f = tmp_path / "page.html"
    f.write_text(GOOD, encoding="utf-8")
    bad = tmp_path / "bad.html"
    bad.write_text("<html><head></head><body></body></html>", encoding="utf-8")
    code, out = cli(f, "--json")
    assert code == 0 and json.loads(out)["status"] == "pass"
    code, out = cli(bad, tmp_path / "missing.html", "--json")
    data = json.loads(out)
    assert code == 1 and data["status"] == "fail" and data["checked"] == 2
