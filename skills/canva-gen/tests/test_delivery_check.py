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


def deliver(tmp_path, **data):
    code, out = run("delivery_check.py", "--input", write(tmp_path / "d.json", data), "--json")
    return code, out, [f["rule"] for f in out["findings"]]


def png(path, w, h):
    sys.path.insert(0, str(SKILL / "scripts"))
    import delivery_check
    delivery_check._png(path, w, h)


def test_selftest():
    assert run("delivery_check.py", "--selftest") == (0, {"status": "ok"})


def test_file_checks(tmp_path):
    png(tmp_path / "ok.png", 108, 135)
    png(tmp_path / "square.png", 120, 120)
    (tmp_path / "fake.png").write_bytes(b"<html>login</html>")
    code, _, rules = deliver(tmp_path, width=108, height=135, files=[{"path": n} for n in ("ok.png", "square.png", "fake.png", "none.png")])
    assert code == 1 and rules == ["wrong_ratio", "file_type", "file_missing"]


def test_jpg_size():
    sys.path.insert(0, str(SKILL / "scripts"))
    import delivery_check
    data = b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x11\x08\x05\x46\x04\x38\x03" + b"\0" * 12
    assert delivery_check.image_size(data) == ("jpg", 1080, 1350)


def test_pro_content_rules(tmp_path):
    photo = {"name": "foto", "licence": "pro", "unedited": True, "pixels": 2_000_000}
    assert deliver(tmp_path, uses=["social"], elements=[photo])[0] == 0
    assert deliver(tmp_path, uses=["standalone"], elements=[photo])[2] == ["pro_standalone"]
    assert deliver(tmp_path, uses=["website"], elements=[photo])[2] == ["pro_web_size"]
    assert deliver(tmp_path, uses=["website"], elements=[{**photo, "pixels": 480_000}])[0] == 0


def test_logo_editorial_and_unknown(tmp_path):
    code, _, rules = deliver(tmp_path, uses=["logo", "ad"], elements=[{"name": "a", "licence": "free"}, {"name": "b", "licence": "editorial"}, {"name": "c"}])
    assert code == 1 and rules == ["trademark", "editorial_only", "trademark", "licence_unknown"]


def test_image_origin_is_recorded(tmp_path):
    photo = {"name": "foto", "licence": "ai"}
    assert deliver(tmp_path, uses=["social"], elements=[photo])[2] == ["origin_missing"]
    assert deliver(tmp_path, uses=["social"], elements=[{**photo, "origin": "Canva generate-image, 2026-12-23"}])[2] == []
    assert deliver(tmp_path, uses=["social"], elements=[{"name": "logo", "licence": "own"}])[2] == []
