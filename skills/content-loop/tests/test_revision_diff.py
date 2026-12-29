import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
S = Path(__file__).resolve().parents[1] / "scripts"


def run(script, *args):
    p = subprocess.run([sys.executable, str(S / script), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    rc, out = run("revision_diff.py", "--selftest")
    assert rc == 0 and out["status"] == "ok"

def test_detects_added_heading(tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_text("# T\n\nBody text here.\n", encoding="utf-8")
    b.write_text("# T\n\nBody text here.\n\n## FAQ\n\nMore.\n", encoding="utf-8")
    rc, out = run("revision_diff.py", "--old", str(a), "--new", str(b))
    assert rc == 0 and "h2: FAQ" in out["headings_added"]


def test_missing_files_fail(tmp_path):
    rc, out = run("revision_diff.py", "--old", str(tmp_path / "x"), "--new", str(tmp_path / "y"))
    assert rc == 1 and out["status"] == "fail"


def test_facts_finds_unsourced_number_and_lost_condition(tmp_path):
    a, extra, b = tmp_path / "a.md", tmp_path / "extra.md", tmp_path / "b.md"
    a.write_text("Kurs \u00fccreti haftal\u0131k 250 EUR'dan ba\u015flar, kay\u0131t \u00fccreti hari\u00e7. S\u0131n\u0131f en fazla 12 ki\u015fidir.\n", encoding="utf-8")
    extra.write_text("Okulda 14 s\u0131n\u0131f vard\u0131r.\n", encoding="utf-8")
    b.write_text("Kurs \u00fccreti 250 EUR'dur. S\u0131n\u0131f en fazla 12 ki\u015fidir. Okulda 14 s\u0131n\u0131f ve 30 \u00f6\u011fretmen vard\u0131r.\n", encoding="utf-8")
    rc, out = run("revision_diff.py", "--old", str(a), str(extra), "--new", str(b), "--facts")
    assert rc == 0 and out["status"] == "warn"
    assert [x["number"] for x in out["unsourced_numbers"]] == ["30"]
    assert out["conditions_lost"][0]["number"] == "250" and "per_week" in out["conditions_lost"][0]["missing"]


def test_claims_table_needs_support_and_covers_every_number(tmp_path):
    import datetime
    today = datetime.date.today()
    row = {"iddia": "Vize \u00fccreti yeti\u015fkinler i\u00e7in 90 avrodur", "kaynak": "Kurum", "adres": "https://a.test/",
           "okundu": today.isoformat(), "kapsam": "12 ya\u015f \u00fcst\u00fc", "destek": "tam"}
    draft, table = tmp_path / "d.html", tmp_path / "c.json"
    draft.write_text("<p>\u00dccret 90 avrodur.</p>", encoding="utf-8")
    table.write_text(json.dumps([row]), encoding="utf-8")
    assert run("revision_diff.py", "--claims", str(table), "--new", str(draft))[1]["status"] == "ok"
    old = {**row, "okundu": (today - datetime.timedelta(days=90)).isoformat(), "destek": "yok", "kapsam": ""}
    draft.write_text("<p>\u00dccret 90 avro, hizmet bedeli 35 avrodur.</p>", encoding="utf-8")
    table.write_text(json.dumps([row, old]), encoding="utf-8")
    rc, out = run("revision_diff.py", "--claims", str(table), "--new", str(draft))
    assert rc == 1 and out["numbers_without_claim"] == ["35"]
    assert [p["issue"] for p in out["problems"]] == ["missing_fields", "unsupported", "read_too_long_ago"]
