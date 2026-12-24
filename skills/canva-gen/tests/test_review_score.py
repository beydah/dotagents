import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]


def run(script, *args):
    p = subprocess.run([sys.executable, str(SKILL / "scripts" / script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


NAMES = ("text_accuracy", "turkish_and_fonts", "hierarchy_and_layout", "contrast_and_legibility", "imagery_and_brand")


def score(tmp_path, points=17, **changes):
    review = {"round": 1, "pages": 1, "viewed_images": ["p1.png"], "scores": dict.fromkeys(NAMES, points), "hard_fails": [], **changes}
    return run("review_score.py", "--input", write(tmp_path / "r.json", review), "--json")


def test_selftest():
    assert run("review_score.py", "--selftest") == (0, {"status": "ok"})


def test_pass(tmp_path):
    code, out = score(tmp_path)
    assert code == 0 and out["next"] == "deliver" and out["total"] == 85


def test_unviewed_page_never_passes(tmp_path):
    code, out = score(tmp_path, points=20, pages=3, viewed_images=["p1.png", "p1.png"])
    assert code == 1 and out["next"] == "look_at_pages" and out["viewed"] == 1


def test_font_defect_is_regenerated_and_text_defect_repaired(tmp_path):
    assert score(tmp_path, hard_fails=["missing_glyph"])[1]["next"] == "regenerate"
    assert score(tmp_path, hard_fails=["missing_glyph"], font_editable=True)[1]["next"] == "repair"
    assert score(tmp_path, hard_fails=["wrong_format"], font_editable=True)[1]["next"] == "regenerate"
    assert score(tmp_path, hard_fails=["wrong_fact"])[1]["next"] == "repair"


def test_existing_design_and_round_limit(tmp_path):
    assert score(tmp_path, points=14, existing_design=True)[1]["next"] == "ask_user"
    assert score(tmp_path, points=14, round=3)[1]["next"] == "hand_over"


def test_every_rubric_rule_is_known(tmp_path):
    sys.path.insert(0, str(SKILL / "scripts"))
    import font_check
    import review_score
    rubric = font_check.load_table(SKILL / "references" / "quality-rubric.toon")
    assert {r["dimension"] for r in rubric["scores"]} == set(review_score.DIMENSIONS)
    listed = (SKILL / "references" / "quality-rubric.toon").read_text(encoding="utf-8")
    assert all(f"  {rule}," in listed for rule in review_score.KNOWN)
    assert score(tmp_path, hard_fails=["typo_rule"])[1]["status"] == "fail"


def test_page_drift_is_a_repairable_hard_fail_for_sets_only(tmp_path):
    seen = ["p1.png", "p2.png"]
    assert score(tmp_path, pages=2, viewed_images=seen, hard_fails=["page_drift"])[1]["next"] == "repair"
    code, out = score(tmp_path, hard_fails=["page_drift"])
    assert code == 1 and "page_drift" in out["error"]


def options_score(tmp_path, *totals, **changes):
    rows = [{"page": i, **dict.fromkeys(NAMES, t)} for i, t in enumerate(totals, 1)]
    seen = [f"p{i}.png" for i in range(1, len(totals) + 1)]
    return score(tmp_path, pages=len(totals), viewed_images=seen, separate_options=True, page_scores=rows, **changes)


def test_the_weakest_option_decides(tmp_path):
    code, out = options_score(tmp_path, 18, 14, 19)
    assert code == 1 and out["next"] == "repair" and out["weakest"] == 2 and out["total"] == 70
    assert options_score(tmp_path, 18, 17)[1]["next"] == "deliver"


def test_separate_options_need_a_score_per_page(tmp_path):
    code, out = score(tmp_path, pages=2, viewed_images=["p1.png", "p2.png"], separate_options=True)
    assert code == 1 and "page_scores" in out["error"]
    rows = [{"page": 1, **dict.fromkeys(NAMES, 18)}]
    assert "page 2" in score(tmp_path, pages=2, separate_options=True, page_scores=rows)[1]["error"]


def test_old_scores_do_not_pass_after_a_change(tmp_path):
    code, out = score(tmp_path, round=2, scores_round=1)
    assert code == 1 and out["next"] == "score_again"
    assert score(tmp_path, round=2, scores_round=2)[1]["next"] == "deliver"
