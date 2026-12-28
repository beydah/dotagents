import contextlib, io, json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
BUTTON = "export default function Dugme({ tur, ...d }) { return <button className={`dugme ${tur}`} {...d} />; }\n"
CSS = """:root { --marka: #1f294f; --kose: 10px; }
.dugme { height: 40px; padding: 0 16px; border-radius: var(--kose); background: var(--marka); }
.alan { height: 40px; padding: 0 12px; border: 1px solid var(--cizgi); border-radius: var(--kose); }
"""
OLD = "export const A = () => <div><Dugme>ok</Dugme><button style={{ background: '#0054fe', borderRadius: 20 }}>eski</button></div>;\n"


def cli(*args):
    """Real process, once per file; the other tests call main() directly and stay fast."""
    p = subprocess.run([sys.executable, str(SCRIPTS / "ui_consistency.py"), *map(str, args), "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def run(*args):
    sys.path.insert(0, str(SCRIPTS))
    try:
        import ui_consistency as tool
    finally:
        sys.path.pop(0)
    out, argv = io.StringIO(), sys.argv
    sys.argv = ["ui_consistency.py", *map(str, args), "--json"]
    try:
        with contextlib.redirect_stdout(out):
            code = tool.main()
    finally:
        sys.argv = argv
    return code, json.loads(out.getvalue())


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "app"
    for name, text in {"src/ortak/Dugme.jsx": BUTTON, "src/global.css": CSS, "src/A.jsx": OLD}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    code, out = run("baseline", "--root", root, "--out", tmp_path / "o", "--write", "--date", "2026-01-01")
    assert code == 0 and out["written"] == ["ui-baseline.toon", "ui-registry.toon"]
    return root, tmp_path / "o"


def page(project, body):
    root, out = project
    (root / "src/B.jsx").write_text(f"export const B = () => <div>{body}</div>;\n", encoding="utf-8")
    code, res = run("check", "--root", root, "--out", out)
    return code, res, {e["rule"] for e in res.get("errors", [])}


def test_selftest():
    code, out = cli("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_finds_turkish_shared_component(project):
    code, out = run("scan", "--root", project[0], "--out", project[1])
    b = out["families"]["button"]
    assert b["component"] == "Dugme" and b["css_class"] == "dugme" and b["shared_uses"] == 1 and b["raw"] == 1


def test_old_drift_warns_and_shared_use_is_clean(project):
    code, out, rules = page(project, "<Dugme>yeni</Dugme>")
    assert code == 0 and out["status"] == "warn" and out["new_errors"] == 0 and out["old_warnings"] > 0


@pytest.mark.parametrize("body,rule", [
    ("<button style={{ background: '#ff0000', borderRadius: 4 }}>x</button>", "bypass"),
    ("<button style={{ background: '#ff0000', borderRadius: 4 }}>x</button>", "extra-recipe"),
    ("<p style={{ color: '#123456' }}>x</p>", "hardcoded-color"),
    ("<select className='alan'><option>a</option></select>", "native-widget"),
    ("<input type='date' className='alan' />", "native-widget"),
    ("<input />", "browser-default"),
    ("<Dugme onClick={() => confirm('Silinsin mi?')}>Sil</Dugme>", "browser-default"),
    ("<p className='text-[13px]'>x</p>", "arbitrary-value"),
])
def test_new_drift_is_an_error(project, body, rule):
    code, out, rules = page(project, body)
    assert code == 1 and out["status"] == "fail" and rule in rules, out


def test_exception_needs_a_reason(project):
    el = "<button className='satir' onClick={ac}>x</button>"
    code, out, rules = page(project, "{/* ui-exception: butun satir tiklanir, dugme gibi gorunmez */}\n" + el)
    assert code == 0 and out["new_errors"] == 0 and out["exceptions"][0]["reason"].startswith("butun satir")
    code, out, rules = page(project, "{/* ui-exception: ok */}\n" + el)
    assert code == 1 and "exception-no-reason" in rules


def test_exception_covers_one_element_only(project):
    el = "<button style={{ background: '#ff0000', borderRadius: 4 }}>x</button>"
    code, out, rules = page(project, f"{{/* ui-exception: yilbasi kampanya dugmesi */}}\n{el}\n{el}")
    assert code == 1 and "bypass" in rules


def test_same_exception_three_times_asks_for_a_variant(project):
    el = "{/* ui-exception: butun satir tiklanir */}\n<button className='satir' onClick={ac}>x</button>\n"
    assert page(project, el * 3)[1]["promote_to_variant"]


def test_moving_old_drift_is_not_new(project):
    root, out = project
    (root / "src/A.jsx").rename(root / "src/C.jsx")
    code, res = run("check", "--root", root, "--out", out)
    assert code == 0 and res["new_errors"] == 0


def test_baseline_cannot_hide_new_drift(project):
    root, out = project
    page(project, "<button style={{ background: '#ff0000', borderRadius: 4 }}>x</button>")
    code, res = run("baseline", "--root", root, "--out", out, "--write")
    assert code == 1 and res["status"] == "fail"
    code, res = run("baseline", "--root", root, "--out", out, "--write", "--accept", "kullanici kampanya sayfasini onayladi")
    assert code == 0 and run("check", "--root", root, "--out", out)[1]["new_errors"] == 0


def test_registry_change_is_reported(project):
    root, out = project
    reg = out / "ui-registry.toon"
    reg.write_text(reg.read_text(encoding="utf-8").replace("status: draft", "status: approved"), encoding="utf-8")
    assert run("check", "--root", root, "--out", out)[1]["registry_changed"] is True


def test_token_definitions_mail_and_svg_are_not_drift(project):
    root, out = project
    (root / "src/tema.css").write_text(":root { --yeni: #abcdef; }\n", encoding="utf-8")
    (root / "src/mail").mkdir()
    (root / "src/mail/x.html").write_text("<p style='color:#0f0f0f'>x</p>", encoding="utf-8")
    code, res, rules = page(project, "<svg><path fill='#fedcba' /></svg>")
    assert code == 0 and res["new_errors"] == 0, res


def test_no_baseline_and_bad_root(tmp_path):
    assert run("check", "--root", tmp_path, "--out", tmp_path)[1]["status"] == "error"
    assert run("scan", "--root", tmp_path / "nope")[0] == 1


def test_rendered_compares_pages(tmp_path):
    look = {"text": "Bilgi al", "cls": "", "background": "rgb(1, 2, 3)", "color": "x", "radius": "8px", "border": "0px none", "font": "14px/600", "family": "a", "height": 40, "native": False}
    (tmp_path / "a.json").write_text(json.dumps({"url": "a", "items": [look]}), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"url": "b", "items": [dict(look, radius="999px"), dict(look, text="Eski", native=True)]}), encoding="utf-8")
    code, out = run("rendered", tmp_path / "a.json", tmp_path / "b.json")
    assert out["looks"] == 2 and out["same_label_different_look"] == ["bilgi al"] and out["status"] == "warn" and len(out["browser_default"]) == 1
    assert run("rendered", tmp_path / "none.json")[1]["status"] == "error"


SITE = """.x-school-btn { min-height: 42px; padding: 0 16px; border-radius: 8px; }
.x-page-cta { padding: 26px; border-radius: 12px; min-height: 0; }
"""


@pytest.fixture
def site(tmp_path):
    """Class-based site: one global button used across pages, a page button copied into two files."""
    (tmp_path / "wpcode").mkdir()
    (tmp_path / "wpcode/global_style.css").write_text(SITE, encoding="utf-8")
    for i in range(3):
        copy = "<style>.x-page-btn { height: 48px; border-radius: 8px; }</style>" if i else ""
        (tmp_path / f"page{i}.html").write_text(f'{copy}<section class="x-page-cta"><a class="x-school-btn" href="/">Git</a><a class="x-page-btn" href="/">Bak</a></section>', encoding="utf-8")
    return tmp_path


def test_class_based_site_finds_the_global_button(site):
    b = run("scan", "--root", site, "--out", site / "o")[1]["families"]["button"]
    assert b["css_class"] == "x-school-btn" and b["shared_uses"] == 3 and b["options"][0]["css_class"] == "x-school-btn"
    assert not any("26px" in m["recipe"] for m in b["merge"])  # the cta section is no button


def test_copied_class_is_reported_once_per_file(site):
    out = run("scan", "--root", site, "--out", site / "o", "--full")[1]
    dup = [f for f in out["findings"] if f["rule"] == "duplicate-class"]
    assert [f["value"] for f in dup] == [".x-page-btn"] * 2 and "2 copies, identical" in dup[0]["hint"]


def test_registry_draft_names_the_candidates(site):
    run("baseline", "--root", site, "--out", site / "o", "--write")
    text = (site / "o/ui-registry.toon").read_text(encoding="utf-8")
    assert "CONFIRM: .x-school-btn (3 uses in 3 files)" in text


def test_contact_form_7_shortcodes_count(site):
    (site / "form.html").write_text('<label>Ad [text* ad]</label>[select ulke "Malta" "UK"][submit "Gonder"][submit class:x-school-btn "Yolla"]', encoding="utf-8")
    out = run("scan", "--root", site, "--out", site / "o", "--full")[1]
    here = [(f["rule"], f["value"]) for f in out["findings"] if f["file"] == "form.html"]
    assert sorted(here) == [("bypass", "button"), ("native-widget", "[select]")]


def test_zero_min_height_is_not_a_height(site):
    (site / "z.html").write_text("<style>.z-btn { height: auto; min-height: 0; padding: 4px; color: red; }</style>", encoding="utf-8")
    out = run("scan", "--root", site, "--out", site / "o", "--full")[1]
    assert not any("height" in f["value"] for f in out["findings"] if f["file"] == "z.html")


def test_check_right_after_the_first_baseline_is_clean(tmp_path):
    """The draft registry the script writes must not turn untouched code into new drift."""
    root = tmp_path / "app"
    (root / "components/ui").mkdir(parents=True)
    (root / "components/ui/input.tsx").write_text("export function Input(p) { return <input className='h-9' {...p} /> }\n", encoding="utf-8")
    (root / "page.tsx").write_text("export const P = () => <form><Input /><textarea className='p-2' /><select className='p-2' /></form>\n", encoding="utf-8")
    run("baseline", "--root", root, "--out", tmp_path / "o", "--write")
    code, out = run("check", "--root", root, "--out", tmp_path / "o")
    assert code == 0 and out["new_errors"] == 0 and out["registry_changed"] is False, out
