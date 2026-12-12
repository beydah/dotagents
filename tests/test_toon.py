"""Static tests for the stdlib TOON codec (tools/_toon.py) and its vendored copies."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import _toon  # noqa: E402


@pytest.mark.parametrize("value", [
    {"a": 1, "b": "x", "c": True, "d": None, "e": -0.5},
    {"tags": ["a", "b c", ""], "empty": [], "obj": {}},
    {"rows": [{"id": 1, "t": "a,b"}, {"id": 2, "t": "#c"}]},
    {"mixed": ["x", {"k": "v", "l": [{"a": 1}, {"a": 2}]}, [1, 2], []]},
    {"quoted": ["true", "05", "-x", "a: b", "[x]", 'say "hi"', "line\nbreak"]},
    {"nested": {"deep": {"deeper": [{"x": {"y": 1}, "z": [1, 2]}]}}},
    {"long": ["word " * 30, "second"]},
])
def test_round_trip(value):
    assert _toon.loads(_toon.dumps(value)) == value


def test_spec_examples_decode():
    doc = "# comment\nusers[2]{id,name,role}:\n  1,Alice,admin\n  2,Bob,user\ntags[3]: a,b,c\nempty: []\n"
    assert _toon.loads(doc) == {"users": [{"id": 1, "name": "Alice", "role": "admin"},
                                          {"id": 2, "name": "Bob", "role": "user"}],
                                "tags": ["a", "b", "c"], "empty": []}


def test_numbers_follow_json_grammar():
    assert _toon.loads("a: 05\nb: 1.50\nc: -1E+03\nd: 1e400x") == {"a": "05", "b": 1.5, "c": -1000, "d": "1e400x"}


@pytest.mark.parametrize("bad", [
    "rows[2]{a,b}:\n  1,2\n",          # declared 2 rows, found 1
    "tags[2]: a,b,c",                    # count mismatch
    "a:\n   b: 1",                       # odd indentation
    'a: "unterminated',
    "a: 1\na: 2",                        # duplicate key
    "rows[1]{a,b}:\n  1\n",              # cell count mismatch
])
def test_strict_errors(bad):
    with pytest.raises(_toon.ToonError):
        _toon.loads(bad)


def test_encoder_has_no_trailing_newline_or_blank_lines():
    out = _toon.dumps({"a": {"b": 1}, "c": [{"x": 1}]})
    assert not out.endswith("\n") and "\n\n" not in out and all(l == l.rstrip() for l in out.splitlines())


def test_all_kit_toon_files_decode_and_round_trip():
    files = sorted(ROOT.glob("flows/*.toon")) + sorted(ROOT.glob("roles/*/*.toon"))
    assert files
    for f in files:
        v = _toon.load(f)
        assert _toon.loads(_toon.dumps(v)) == v, f


def test_vendored_codec_copies_match():
    canon = (ROOT / "tools" / "_toon.py").read_bytes()
    copies = sorted(ROOT.glob("skills/*/scripts/_toon.py"))
    assert copies and all(c.read_bytes() == canon for c in copies)
