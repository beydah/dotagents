"""Settings, choices and step memory of speaker_build.py (offline)."""
import shutil
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import speaker_build as sb  # noqa: E402

pytestmark = pytest.mark.static


@pytest.fixture
def job(tmp_path):
    (tmp_path / "clip.mp4").write_bytes(b"0" * 100)
    for n in ("brand", "event"):
        shutil.copy(ROOT / f"templates/{n}.toon", tmp_path / f"{n}.toon")
    r = sb.new_job(tmp_path / "north-school", tmp_path / "clip.mp4", tmp_path / "brand.toon", tmp_path / "event.toon")
    assert r["status"] == "ok"
    return Path(r["job"])


def test_selftest():
    assert sb.selftest()["status"] == "ok"


def test_new_job_is_readable_and_never_overwritten(job, tmp_path):
    d = sb.read(job)
    assert d["slug"] == "north-school" and d["video"] == "../clip.mp4" and d["event"] == "../event.toon"
    assert sb.new_job(job.parent, tmp_path / "clip.mp4", None, None)["status"] == "error"


def test_new_job_takes_names_and_folders(tmp_path):
    (tmp_path / "clip.mp4").write_bytes(b"0")
    r = sb.new_job(tmp_path / "north-tr_261231/work", tmp_path / "clip.mp4", None, None, "north", "../out", "../../tmp/north")
    d = sb.read(Path(r["job"]))
    assert (d["slug"], d["output"], d["work"]) == ("north", "../out", "../../tmp/north") and len(d["date"]) == 6


def test_job_reads_brand_and_event(job):
    j = sb.Job(job)
    assert j.has_end and j.event["city"] == "Ankara" and j.music["name"] == "warm" and j.mp4.name == f"north-school_video_{sb.time.strftime('%y%m%d')}.mp4"


def test_caption_text_fills_its_measured_box(tmp_path):
    head, os2 = bytearray(54), bytearray(96)
    struct.pack_into(">H", head, 18, 1000)
    struct.pack_into(">HH", os2, 74, 934, 288)
    f = tmp_path / "font.ttf"
    f.write_bytes(struct.pack(">IHHHH", 0x10000, 2, 0, 0, 0) + b"OS/2" + struct.pack(">III", 0, 44, 96) + b"head" + struct.pack(">III", 0, 140, 54) + os2 + head)
    assert sb.ass_scale(f) == pytest.approx(1.222)
    f.write_bytes(b"not a font")
    assert sb.ass_scale(f) == sb.ass_scale(tmp_path / "gone.ttf") == 1.0


def test_words_start_in_order_inside_the_sentence():
    o = sb.onsets(dict(start=2.0, spoken=5.0, line1="one two three", line2="four"))
    assert o[0] == 2.0 and o == sorted(o) and len(set(o)) == 4 and o[-1] < 5.0


def test_designs_rotate_and_a_rebuild_keeps_its_design(job):
    j = sb.Job(job)
    seen = []
    for slug in "abcdefg":
        j.slug = slug
        name = j.end_design
        j.remember(endcard=name)
        seen.append(name)
        assert j.end_design == name
    assert len(set(seen[:6])) == 6 and seen[6] == seen[0]


def test_wrong_design_is_refused(job):
    j = sb.Job(job)
    j.d["endcard"]["design"] = "sparkle"
    with pytest.raises(sb.BuildError, match="ticket"):
        _ = j.end_design


def test_event_change_touches_the_end_card_only(job):
    j = sb.Job(job)
    j.state["source"] = dict(stamp=sb.stamp(j.video), width=1080, height=1920, hdr=False, sound=True)
    key = lambda step: sb.digest(getattr(j, f"step_{step}")()[0])
    before = {s: key(s) for s in ("captions", "body", "voice", "cover", "endcard")}
    j.event["address"] = ["New Street 5", "06100 Ankara"]
    after = {s: key(s) for s in before}
    assert {s for s in before if before[s] != after[s]} == {"endcard"}


def test_role_change_leaves_cover_and_end_card(job):
    j = sb.Job(job)
    j.state["source"] = dict(stamp=sb.stamp(j.video), width=1080, height=1920, hdr=False, sound=True)
    key = lambda step: sb.digest(getattr(j, f"step_{step}")()[0])
    before = {s: key(s) for s in ("captions", "voice", "cover", "endcard")}
    j.d["role"] = "Head of Admissions"
    assert [s for s in before if key(s) != before[s]] == ["captions"]


def test_landscape_and_hdr_sources_are_recognised(job):
    j = sb.Job(job)
    s = dict(stamp=sb.stamp(j.video), width=1920, height=1080, hdr=False, sound=True)
    j.state["source"], j.state["window"] = s, [600, 100, 800, 820]
    assert j.panel and "crop=800:820:600:100" in j.filter() and "overlay" in j.filter()
    j.state["source"] = dict(s, width=1080, height=1920, hdr=True)
    assert not j.panel and "tonemap" in j.filter() and j.filter().endswith("format=yuv420p")


def test_a_missing_video_is_named(job):
    t = job.read_text(encoding="utf-8").replace("../clip.mp4", "../gone.mp4")
    job.write_text(t, encoding="utf-8")
    with pytest.raises(sb.BuildError, match="gone.mp4"):
        sb.Job(job)
