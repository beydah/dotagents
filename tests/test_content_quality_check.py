import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "content_quality_check.py"


def load():
    spec = importlib.util.spec_from_file_location("content_quality_check", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout
GOOD = """# 7 Proven Ways to Start Composting at Home

Composting turns kitchen scraps into soil in 8 weeks. Start with a bin and a mix of greens and browns.

## What can you compost?

- Fruit and vegetable scraps
- Coffee grounds and tea bags
- 3 parts browns to 1 part greens

Read the [EPA composting guide](https://www.epa.gov/recycle/composting-home) for details on composting.

## How long does composting take?

Most piles finish in 2 to 12 months depending on turning and moisture.

## FAQ

### Is composting smelly?

Not when the pile has enough browns and air.

## Final steps for composting

Keep the pile damp like a wrung sponge and turn it every week or two for steady results.
""" + "\n" + "\n\n".join(f"Composting tip number {i} adds useful detail about moisture, airflow and the right mix of materials for your bin." for i in range(1, 25))


def test_good_content_scores_high():
    mod = load()
    r = mod.evaluate(GOOD, keyword="composting")
    assert r["leaks"] == [] and r["words"] > 300
    assert r["scores"]["AEO"] >= 80 and r["scores"]["TRUST"] >= 80 and r["scores"]["FISHING"] >= 80


def test_leaks_detected_and_fail_status(tmp_path):
    mod = load()
    f = tmp_path / "draft.md"
    f.write_text("# Title here for a page\n\nLorem ipsum {{ name }} TODO fix. As an AI language model I cannot.\n", encoding="utf-8")
    res = mod.run([f], None, 80, False)
    kinds = {l["type"] for l in res["results"][0]["leaks"]}
    assert res["status"] == "fail" and {"placeholder", "template-braces", "ai-boilerplate"} <= kinds


def test_low_scores_warn_and_strict_fails(tmp_path):
    mod = load()
    f = tmp_path / "thin.md"
    f.write_text("# Hi\n\nShort page.\n", encoding="utf-8")
    assert mod.run([f], None, 80, False)["status"] == "warn"
    assert mod.run([f], None, 80, True)["status"] == "fail"


def test_html_input_and_keyword_density():
    mod = load()
    html = "<html><body><h1>Composting basics for beginners today</h1><p>Composting is easy.</p><ul><li>one 1</li></ul></body></html>"
    r = mod.evaluate(html, is_html=True, keyword="composting")
    assert r["keyword_density"] > 0 and "keyword missing from H1" not in r["findings"]


def test_flesch_prefers_simple_text():
    mod = load()
    simple = mod.evaluate("# T\n\nThe cat sat. The dog ran. We all had fun.")["flesch"]
    hard = mod.evaluate("# T\n\nInstitutional interoperability necessitates comprehensive standardization considerations.")["flesch"]
    assert simple > hard


def test_cli_directory_and_no_files(tmp_path):
    (tmp_path / "a.md").write_text(GOOD, encoding="utf-8")
    code, out = cli(tmp_path, "--keyword", "composting", "--json")
    assert json.loads(out)["checked"] == 1
    code, out = cli(tmp_path / "empty", "--json")
    assert code == 1 and json.loads(out)["status"] == "fail"
