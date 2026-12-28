#!/usr/bin/env python3
"""Measure and guard visual consistency: one button, one field, one set of tokens per project.

Commands
  scan      inventory: shared components, how much they are really used, look-alike recipes, findings
  baseline  save today's drift to outputs/ui-baseline.toon and a draft outputs/ui-registry.toon (--write)
  check     compare with the baseline: new drift = error, old drift = warning, marked = exception
  snippet   print the read-only browser snippet that lists every rendered button on a page
  rendered  compare the JSON the snippet returned for several pages (files as arguments)

Reads JSX/TSX/Vue/Svelte/HTML/PHP/CSS that git tracks or would track. A deliberate difference is
marked in code with `ui-exception: <reason>` on, inside or right above the element or CSS rule.
Static reading only: styles injected by a CMS or at runtime are seen by snippet + rendered.
Status: ok | warn (old drift only) | fail (new drift) | error.
"""
import argparse, bisect, fnmatch, functools, hashlib, json, re, subprocess, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
MARKUP = {".tsx", ".jsx", ".vue", ".svelte", ".html", ".htm", ".php", ".js", ".ts"}
STYLES = {".css", ".scss", ".less"}
SKIP = {"node_modules", ".agents", ".claude", "dist", "build", "vendor", ".next", ".git", "coverage", "out"}
IGNORE = ["*.min.*", "*.test.*", "*.spec.*", "*.stories.*", "*mail*", "*opengraph*", "*/pdf/*", "*.d.ts", "*backup*", "*yedek*", "docs/*", "data/*"]
TOKEN_FILE = re.compile(r"(tokens?|theme|tailwind\.config|palette|colors?|renkler)\.[\w.]+$", re.I)
GLOBAL_CSS = re.compile(r"(^|[/_.-])(global|common|shared|main|base|site|app|style|components?|buttons?)s?([_.-][\w.-]*)?\.(css|scss|less)$", re.I)
BLOCKS = {"div", "section", "article", "aside", "p", "ul", "ol", "li", "header", "footer", "nav", "form", "figure", "main", "table", "h1", "h2", "h3", "h4"}
SYSTEM_DIRS = {"ui", "primitives", "ortak", "common", "shared", "base", "core", "atoms", "design-system"}
# family -> exact component names (Turkish names included), css word, raw tags
FAMILIES = {
    "button": (r"Button|Btn|Dugme|Düğme|Buton", r"btn|button|dugme|buton|cta", ("button",)),
    "field": (r"Input|Select|Textarea|TextField|Field|Girdi|Secim|Seçim|Secici|Alan", r"input|select|textarea|field|girdi|alan", ("input", "select", "textarea")),
    "dialog": (r"(?:Alert|Confirm)?Dialog|Modal|Onay\w*|Pencere|Sheet", r"dialog|modal|pencere", ("dialog",)),
    "drawer": (r"Drawer|BottomSheet|Cekmece", r"drawer|cekmece", ()),
    "toast": (r"Toast(?:er)?|Sonner|Snackbar|Bildirim(?:ler)?", r"toast|snackbar|bildirim", ()),
    "command": (r"Command(?:Menu|Palette)?|Komut\w*", r"cmdk", ()),
    "number": (r"NumberFlow|AnimatedNumber|CountUp|Sayac", r"countup", ()),
    "card": (r"Card|Kart", r"card|kart", ()),
    "badge": (r"Badge|Chip|Pill|Rozet|Etiket", r"badge|chip|pill|rozet|etiket", ()),
}
VISUAL = ("background", "background-color", "border", "border-color", "border-radius", "padding", "height",
          "min-height", "font-size", "font-weight", "box-shadow", "color")
RULES = {
    "bypass": "raw element although the project has a shared component or class for it",
    "no-standard": "the project has no shared component or class for this family yet",
    "browser-default": "browser's own look or dialog reaches the user; style it through the system",
    "native-widget": "control whose popup or face the browser draws (select, date, colour, range, file)",
    "extra-recipe": "another visual recipe for a family that already has one",
    "hardcoded-color": "color literal outside the tokens",
    "hardcoded-radius": "corner radius literal outside the tokens",
    "arbitrary-value": "one-off utility value instead of a scale step or token",
    "duplicate-component": "second component for the same job",
    "duplicate-class": "the same class carries its own copy of the look in several files",
    "exception-no-reason": "ui-exception without a reason of at least 8 characters",
}
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|rgba?\([^()]*\)|hsla?\([^()]*\)")
NATIVE = {"date", "time", "datetime-local", "month", "week", "color", "range", "file"}
# tag -> component names that can replace it
REPLACES = {"button": FAMILIES["button"][0], "input": r"Input|TextField|Girdi|Alan|Field", "select": r"Select|Secici|Secim|Seçim|Field", "textarea": r"Textarea|Field"}
NEUTRAL = {"#ffffff", "#000000"}
RULE = re.compile(r"([^{};]+)\{([^{}]*)\}")
SNIPPET = r"""(() => { const q='button,[role=button],input[type=submit],input[type=button],a[class*=btn i],a[class*=button i],a[class*=cta i],.wp-block-button__link';
const items=[...document.querySelectorAll(q)].filter(e=>{const r=e.getBoundingClientRect();return r.width>8&&r.height>8&&getComputedStyle(e).visibility!=='hidden'}).map(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
return {text:(e.innerText||e.value||e.getAttribute('aria-label')||'').trim().replace(/\s+/g,' ').slice(0,30),cls:String(e.className).slice(0,80),background:s.backgroundImage!=='none'?'gradient/image':s.backgroundColor,color:s.color,radius:s.borderTopLeftRadius,border:s.borderTopWidth+' '+s.borderTopStyle,font:s.fontSize+'/'+s.fontWeight,family:s.fontFamily.split(',')[0],height:Math.round(r.height),
native:s.borderTopStyle==='outset'||(s.backgroundColor==='rgb(239, 239, 239)'&&s.paddingLeft==='6px')}});
return {url:location.origin+location.pathname,width:innerWidth,items}; })()"""


def toon():
    folder = SKILL.parent / "welcome" / "scripts"
    if not (folder / "_toon.py").is_file():
        raise RuntimeError("TOON codec missing: sync the welcome skill next to this one (welcome/scripts/_toon.py).")
    sys.path.insert(0, str(folder))
    try:
        import _toon
        return _toon
    finally:
        sys.path.pop(0)


def git(root, *args):
    p = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout.splitlines() if p.returncode == 0 else None


def read_files(root, ignore):
    names = git(root, "ls-files", "-co", "--exclude-standard")
    if names is None:
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    out, skipped = {}, 0
    for n in sorted(set(names)):
        p = Path(n)
        if p.suffix.lower() not in MARKUP | STYLES or set(p.parts) & SKIP:
            continue
        if any(fnmatch.fnmatch(n.lower(), g.lower()) for g in ignore):
            skipped += 1
            continue
        try:
            limit = 300_000 if p.suffix.lower() in {".js", ".ts"} else 1_500_000  # bigger scripts are build output
            if (root / p).stat().st_size < limit:
                out[n] = (root / p).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return out, skipped


def blank(text, rx):
    """Replace matches with spaces so line numbers and offsets stay valid."""
    return rx.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


COMMENT = re.compile(r"/\*.*?\*/|<!--.*?-->|(?<![:\"'\w/])//[^\n]*", re.S)
SVG = re.compile(r"<svg\b.*?</svg>", re.S | re.I)


@functools.lru_cache(maxsize=16)
def newlines(text):
    return [m.start() for m in re.finditer("\n", text)]


def line_of(text, pos):
    return bisect.bisect_left(newlines(text), pos) + 1


def open_tags(text, names):
    """Yield (name, start, end, attrs) for opening tags; braces and quotes may contain `>`."""
    for m in re.finditer(r"<(" + "|".join(names) + r")(?=[\s/>])", text):
        i, depth, quote = m.end(), 0, ""
        while i < len(text) and i - m.end() < 6000:
            c = text[i]
            if quote:
                quote = "" if c == quote else quote
            elif c in "\"'`":
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            elif c == ">" and depth <= 0:
                break
            i += 1
        yield m.group(1), m.start(), i, text[m.end():i]


def attr(attrs, name):
    m = re.search(r"(?<![\w-])" + name + r"\s*=\s*(\"[^\"]*\"|'[^']*'|\{)", attrs)
    if not m:
        return None
    if m.group(1) != "{":
        return m.group(1)[1:-1]
    i, depth = m.end(), 1
    while i < len(attrs) and depth:
        depth += {"{": 1, "}": -1}.get(attrs[i], 0)
        i += 1
    return attrs[m.end():i - 1]


def norm_color(v):
    v = v.lower().replace(" ", "")
    if v.startswith("#") and len(v) in (4, 5):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v[:7] if v.startswith("#") and v.endswith("ff") and len(v) == 9 else v


def norm(v):
    v = re.sub(r"\s*!important", "", " ".join(v.split()).lower().strip(" '\""))
    return HEX.sub(lambda m: norm_color(m.group(0)), v)


def style_props(body, jsx=False):
    props = {}
    if jsx:
        for k, v in re.findall(r"([A-Za-z]+)\s*:\s*(\"[^\"]*\"|'[^']*'|`[^`]*`|[\d.]+)", body):
            k = re.sub(r"[A-Z]", lambda m: "-" + m.group(0).lower(), k)
            props[k] = norm(v.strip("`")) + ("px" if re.fullmatch(r"[\d.]+", v) and v != "0" and k != "font-weight" else "")
    else:
        for part in body.split(";"):
            k, sep, v = part.partition(":")
            if sep and v.strip():
                props[k.strip().lower()] = norm(v)
    return props


def recipe(props):
    seen = {}
    for k in VISUAL:
        if k in props:
            if k == "min-height" and (props[k] in ("0", "0px", "auto") or "height" in props and props["height"] != "auto") or props[k] == "auto":
                continue
            seen["background" if k == "background-color" else "height" if k == "min-height" else k] = props[k]
    seen.pop("color", None) if len(seen) > 1 else None
    return "; ".join(f"{k}: {v}" for k, v in sorted(seen.items())) if len(seen) >= 2 else ""


def css_blocks(name, text):
    """(offset, css) pieces: whole stylesheet, <style> blocks, CSS inside JS template strings."""
    if Path(name).suffix.lower() in STYLES:
        return [(0, text)]
    out = [(m.start(1), m.group(1)) for m in re.finditer(r"<style[^>]*>(.*?)</style>", text, re.S | re.I) if "{`" not in m.group(1)[:8]]
    if Path(name).suffix.lower() in {".js", ".jsx", ".ts", ".tsx"}:
        inside = [(a, a + len(c)) for a, c in out]
        out += [(m.start(1), m.group(1)) for m in re.finditer(r"`([^`]*)`", text)
                if not any(m.start() < b and a < m.end() for a, b in inside) and re.search(r"[.#@\w\])]\s*\{[^{}$]*[\w-]+\s*:\s*[^;{}]+;?", m.group(1)) and re.search(r"(?:^|\})\s*[.#@:\w]", m.group(1))]
    return out


def family_of(selector):
    last = re.split(r"[\s>+~]+", selector.strip())[-1]
    for fam, (_, word, tags) in FAMILIES.items():
        if re.search(r"(?<![a-z])(?:" + word + r")(?![a-z])", last, re.I):
            return fam
    return None


def find_components(files):
    """family -> [{name, file, uses}] for shared components, best first; page-local helpers do not count."""
    found = defaultdict(dict)
    for n, t in files.items():
        if Path(n).suffix.lower() not in {".tsx", ".jsx", ".vue", ".svelte", ".js", ".ts"}:
            continue
        names = set(re.findall(r"(?:function|const|class)\s+([A-ZÇĞİÖŞÜ]\w*)", t)) if "<" in t else set()
        if Path(n).suffix.lower() in {".vue", ".svelte"}:
            names.add(Path(n).stem)
        for name in names:
            for fam, (rx, _, _) in FAMILIES.items():
                if re.fullmatch(rx, name):
                    found[fam].setdefault((name, n), 0)
    used, imported = Counter(), Counter()
    for t in files.values():
        imported.update(set(re.findall(r"[A-ZÇĞİÖŞÜ]\w*", " ".join(re.findall(r"\bimport\s+([^;]*?)\s+from\b", t)))))
        used.update(re.findall(r"<([A-ZÇĞİÖŞÜ]\w*)\b", t))
    def rank(item):
        name, file = item
        in_system = bool(set(Path(file).parts[:-1]) & SYSTEM_DIRS)
        same_file = Path(file).stem.lower() == name.lower()
        return (-in_system, -same_file, -used[name], file)
    out = {}
    for fam, v in found.items():
        keep = [k for k in sorted(v, key=rank) if not rank(k)[0] == 0 or not rank(k)[1] == 0 or imported[k[0]] >= 2]
        if keep:
            out[fam] = [{"name": k[0], "file": k[1], "uses": used[k[0]]} for k in keep]
    return out


def load_registry(out):
    p = Path(out, "ui-registry.toon") if out else None
    return toon().load(p) if p and p.is_file() else {}


def scan(root, out=None):
    root = Path(root).resolve()
    if not root.is_dir():
        return {"status": "error", "error": f"root not found: {root}"}
    reg = load_registry(out)
    files, skipped = read_files(root, IGNORE + list(reg.get("ignore") or []))
    token_files = set(reg.get("tokens") or [])
    clean = {n: blank(t, COMMENT) for n, t in files.items()}
    comps = find_components(clean)
    shared = {f: v[0] for f, v in comps.items()}
    css_class, approved = {}, {r.get("component") for r in reg.get("families") or [] if r.get("component")}
    for row in reg.get("families") or []:
        if row.get("component"):
            shared[row["family"]] = {"name": row["component"], "file": row.get("file", ""), "uses": 0}
        if row.get("css_class"):
            css_class[row["family"]] = row["css_class"].lstrip(".")

    # pass 1: CSS rules, tokens, element base styles
    rules, tokens, base = [], {}, set()
    for n, t in clean.items():
        for off, css in css_blocks(n, t):
            for m in RULE.finditer(css):
                sel, body = " ".join(m.group(1).split()), m.group(2)
                pos = off + m.start(1) + len(m.group(1)) - len(m.group(1).lstrip())
                props = style_props(body)
                for k, v in props.items():
                    if k.startswith("--") and HEX.fullmatch(v):
                        tokens.setdefault(norm_color(v), k)
                rules.append((n, line_of(t, pos), line_of(t, off + m.end()), sel, props, body, off + m.start(2)))
                for tag in ("button", "input", "select", "textarea", "dialog"):
                    if len(set(props) & set(VISUAL)) >= 2 and re.search(r"(?:^|[\s,(])" + tag + r"(?=[\s,:\[)]|$)", sel):
                        base.add(tag)
    markup = {n: t for n, t in clean.items() if Path(n).suffix.lower() in MARKUP}
    # canonical class for class-based projects: the most used single class that carries the recipe
    use, where_used, on_tags = Counter(), defaultdict(set), defaultdict(set)
    for n, t in markup.items():
        for v in re.findall(r"class(?:Name)?\s*=\s*[\"'{`]+([^\"'`}]*)", t):
            for c in set(v.split()):
                use[c] += 1
                where_used[c].add(n)
        for tag, v in re.findall(r"<([A-Za-z][\w.]*)\b[^<>]*?\bclass(?:Name)?\s*=\s*[\"']([^\"']*)", t):
            for c in v.split():
                on_tags[c].add(tag)
    wrapper = lambda c: bool(on_tags[c]) and on_tags[c] <= BLOCKS  # `.page-cta` on a <section> is no button
    defined = defaultdict(dict)  # class -> {file: (line, recipe)}
    for n, l1, _, sel, props, _, _ in rules:
        for part in sel.split(","):
            m = re.fullmatch(r"\s*\.([\w-]+)\s*", part)
            if m and recipe(props):
                defined[m.group(1)].setdefault(n, (l1, recipe(props)))
    options = {}
    for fam in ("button", "field", "card", "badge"):
        if fam in css_class:
            continue
        cand, home = {}, clean.get(shared[fam]["file"], "") if fam in shared else ""
        for c, places in defined.items():
            if family_of("." + c) == fam and not (fam == "button" and wrapper(c)):
                # the shared component's own class first, then the most used, token-based one
                own = bool(re.search(r"(?<![\w-])" + re.escape(c) + r"(?![\w-])", home))
                if not own and (fam in shared or "__" in c or "--" in c):
                    continue  # part or variant of another block, or a page class next to a real component
                cand[c] = (own, use[c], any("var(--" in r for _, r in places.values()))
        site = lambda c: len(where_used[c]) >= 3 and any(GLOBAL_CSS.search(f) for f in defined[c])  # one global definition, used across pages
        if cand and fam not in shared:
            options[fam] = [{"css_class": c, "uses": use[c], "files": len(where_used[c]), "defined_in": ", ".join(sorted(defined[c])[:3]), "copies": len(defined[c])}
                            for c in sorted(cand, key=lambda c: (-site(c), -use[c], c)) if len(where_used[c]) >= 2 or use[c] >= 3][:4]
        if cand:
            word = FAMILIES[fam][1]
            plain = lambda c: bool(re.fullmatch(r"(?:[a-z0-9]{1,8}-)?(?:" + word + r")s?", c, re.I))
            best = max(cand, key=lambda c: (cand[c][0], site(c), plain(c) and (cand[c][1] > 0 or cand[c][2]), cand[c][1], -len(c)))
            total = sum(use[c] for c in cand)
            # a guess from usage is a standard only when it is site-wide, has a plain name or a third of all uses
            if cand[best][0] or site(best) or plain(best) and (len(where_used[best]) >= 2 or use[best] >= 3) or cand[best][1] >= max(3, total / 3):
                css_class[fam] = best
    owned = {f: c["file"] for f, c in shared.items()}
    system = {str(Path(f).parent.as_posix()) for f in owned.values() if set(Path(f).parts[:-1]) & SYSTEM_DIRS}

    selector_at = {}
    raw, spans, stats, recipes = [], defaultdict(list), defaultdict(Counter), defaultdict(lambda: defaultdict(list))
    add = lambda rule, value, file, line, fam="", hint="": raw.append({"rule": rule, "value": value, "file": file, "line": line, "family": fam, "hint": hint})
    # pass 2: markup
    form_css = any("wpcf7-submit" in r[3] or "wpcf7" in r[3] and "input" in r[3] for r in rules)
    for n, t in markup.items():
        for m in re.finditer(r"\[(submit|select\*?|date\*?|file\*?|range\*?)(\s[^\]\n]*)?\](?!\()", t):  # Contact Form 7 shortcodes
            tag, rest, ln = m.group(1).strip("*"), m.group(2) or "", line_of(t, m.start())
            if tag != "submit" and not re.match(r"\s+[a-z][\w-]*", rest) or tag == "submit" and '"' not in rest:
                continue
            spans[n].append((ln, ln))
            fam = "button" if tag == "submit" else "field"
            canon = css_class.get(fam)
            ours = bool(canon and re.search(r"class:" + re.escape(canon) + r"(?![\w])", rest))
            stats[fam]["class" if ours else "raw"] += 1
            if tag != "submit":
                add("native-widget", f"[{tag}]", n, ln, fam, "form plugin field: the browser draws its popup unless a script replaces it")
            elif not ours:
                add("bypass" if canon else "browser-default" if not form_css else "extra-recipe", "button" if canon else "[submit]", n, ln, fam, f"add class:{canon}" if canon else "")
        in_system = str(Path(n).parent.as_posix()) in system or n in owned.values()
        react = Path(n).suffix.lower() in {".tsx", ".jsx", ".js", ".ts"}
        for tag, a, b, attrs in open_tags(t, ["button", "input", "select", "textarea", "a", "dialog"]):
            cls, sty, typ = attr(attrs, "class(?:Name)?"), attr(attrs, "style"), (attr(attrs, "type") or "").lower()
            la, lb = line_of(t, a), line_of(t, b)
            if tag == "a":
                if not cls or not family_of("." + ".".join(re.findall(r"[\w-]+", cls)[:6])) == "button":
                    continue
            spans[n].append((la, lb))
            if tag == "input" and typ in {"hidden", "submit", "button", "image", "reset"}:
                if typ in {"hidden", "image"}:
                    continue
            fam = "button" if tag in ("a", "button") or typ in {"submit", "button", "reset"} else "dialog" if tag == "dialog" else "field"
            if in_system:
                continue
            canon = css_class.get(fam)
            uses_class = bool(cls and canon and re.search(r"(?<![\w-])" + re.escape(canon) + r"(?![\w])", cls))
            stats[fam]["class" if uses_class else "raw"] += 1
            spread = react and "{..." in attrs
            if re.search(r"(?<![\w-])(?:hidden|sr-only|visually-hidden)(?![\w-])", (cls or "") + " " + re.sub(r"\"[^\"]*\"|'[^']*'|\{.*?\}", "", attrs)) or re.search(r"tabindex\s*=\s*[\"'{]+-1|display\s*:\s*[\"']?none", attrs, re.I) and tag == "input":
                stats[fam]["class" if uses_class else "raw"] -= 1  # never seen by the user
                continue
            if tag == "select" or typ in NATIVE:
                add("native-widget", f"<{tag}{' type=' + typ if typ else ''}>", n, la, fam, f"use {shared[fam]['name'] + ' (' + shared[fam]['file'] + ')' if fam in shared else 'or build one shared component for it; false alarm when a script replaces it at runtime'}")
            if not cls and not sty and not spread and tag != "a" and tag not in base:
                add("browser-default", f"<{tag}{' type=' + typ if typ and tag == 'input' else ''}>", n, la, fam)
            elif not uses_class and fam in ("button", "field") and typ not in NATIVE | {"checkbox", "radio"}:
                better = next((c for c in ([shared[fam]] if fam in shared else []) + comps.get(fam, []) if re.fullmatch(REPLACES.get("button" if fam == "button" else tag, "$"), c["name"]) or c["name"] in approved and not any(re.fullmatch(rx, c["name"]) for rx in REPLACES.values())), None)
                if better or canon:
                    add("bypass", fam if fam == "button" else f"<{tag}>", n, la, fam, f"use {better['name'] + ' (' + better['file'] + ')' if better else '.' + canon}")
            if sty and fam in ("button", "field"):
                r = recipe(style_props(sty, react))
                if r:
                    recipes[fam][r].append(f"{n}:{la}")
            if cls:
                r = " ".join(sorted(c for c in cls.split() if re.match(r"(rounded|bg|border|px|py|p|h|text-(?:xs|sm|base|lg|xl|\[)|font|shadow)(-|$)", c)))
                if r.count(" ") >= 1 and fam == "button":
                    recipes[fam]["utilities: " + r].append(f"{n}:{la}")
        local = set(re.findall(r"(?:function|const|let|var)\s+(alert|confirm|prompt)\b|\bimport\b[^;\n]*\b(alert|confirm|prompt)\b", t))
        local = {x for pair in local for x in pair if x}
        for m in re.finditer(r"(?<![\w.$>])(?:window\.)?(alert|confirm|prompt)\s*\(", t):
            if m.group(1) not in local and not re.search(r"(?:function|def)\s+$", t[max(0, m.start() - 12):m.start()]):
                ln = line_of(t, m.start())
                spans[n].append((ln, ln))
                add("browser-default", f"{m.group(1)}()", n, ln, "dialog", f"use {shared['dialog']['name'] + ' (' + shared['dialog']['file'] + ')' if 'dialog' in shared else 'the project dialog'}")
        for m in re.finditer(r"(?<![\w-])((?:bg|text|border|ring|fill|stroke|from|via|to|rounded(?:-\w+)?|p[xytrbl]?|shadow)-\[(?!var\(|--|inherit|calc|max\(|min\(|clamp\(|env\()[^\]\s]+\])", "" if in_system else t):
            add("arbitrary-value", m.group(1), n, line_of(t, m.start()))
    # pass 3: css rules
    for n, l1, l2, sel, props, body, off in rules:
        spans[n].append((l1, l2))
        if re.search(r"::?(hover|focus|active|disabled|before|after|checked|placeholder|where)|\[disabled|^\d|^(from|to)$", sel):
            continue
        fams = {family_of(p) for p in sel.split(",")} - {None}
        for fam in fams & {"button", "field", "card", "badge"}:
            r = recipe(props)
            canon = css_class.get(fam)
            own = canon and re.search(r"\." + re.escape(canon) + r"(?![\w])|\." + re.escape(canon) + r"[-_]", sel) or n == owned.get(fam) or str(Path(n).parent.as_posix()) in system
            names = re.findall(r"\.([\w-]+)", sel)
            if fam == "button" and names and all(wrapper(c) for c in names if family_of("." + c) == "button"):
                continue
            if r and not own:
                recipes[fam][r].append(f"{n}:{l1}")
                selector_at[f"{n}:{l1}"] = sel[:80]
    for fam, rs in recipes.items():
        for r, where in rs.items():
            for w in where:
                f, _, ln = w.rpartition(":")
                add("extra-recipe", f"{fam} | {r}", f, int(ln), fam)
    # pass 4: literals
    for n, t in clean.items():
        if n in token_files or TOKEN_FILE.search(n):
            continue
        body = blank(t, SVG)
        style_only = Path(n).suffix.lower() in STYLES
        pieces = css_blocks(n, body) if not style_only else [(0, body)]
        for off, css in pieces:
            for m in re.finditer(r"(?<![\w-])(--[\w-]+|[a-z-]+)\s*:\s*([^;{}]+)", css):
                if m.group(1).startswith("--"):
                    continue
                ln = line_of(t, off + m.start())
                for h in HEX.findall(m.group(2)):
                    c = norm_color(h)
                    if c not in NEUTRAL and "var(" not in h:
                        add("hardcoded-color", c, n, ln, hint=suggest(c, tokens))
                if m.group(1).startswith("border") and m.group(1).endswith("radius"):
                    for v in re.findall(r"(?<![\w(-])\d*\.?\d+(?:px|rem|em)\b", re.sub(r"var\([^)]*\)", "", m.group(2))):
                        if float(re.match(r"[\d.]+", v).group(0)) and not (v.endswith("px") and float(v[:-2]) >= 500):
                            add("hardcoded-radius", v, n, ln)
        if Path(n).suffix.lower() in {".tsx", ".jsx", ".js", ".ts", ".vue", ".svelte", ".html", ".php"}:
            css_spans = [(off, off + len(c)) for off, c in pieces]
            for m in re.finditer(r"[\"'][^\"'\n]*?(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b[^\"'\n]*[\"']", body):
                if any(a <= m.start() < b for a, b in css_spans) or re.search(r"(href|id|url)\s*=\s*\{?$", body[max(0, m.start() - 8):m.start()]) or "-[" in m.group(0):
                    continue
                c = norm_color(m.group(1))
                if c not in NEUTRAL:
                    add("hardcoded-color", c, n, line_of(t, m.start()), hint=suggest(c, tokens))
            for m in re.finditer(r"borderRadius\s*:\s*[\"']?(\d+)(px)?[\"']?(?=\s*[,}])", body):
                if 0 < int(m.group(1)) < 500:
                    add("hardcoded-radius", m.group(1) + "px", n, line_of(t, m.start()))
    # repo level: one class copied into several files, second component for one job
    for c, places in defined.items():
        fam = family_of("." + c)
        if len(places) > 1 and fam in ("button", "field", "card", "badge") and not (fam == "button" and wrapper(c)):
            looks = len({r for _, r in places.values()})
            for f, (ln, _) in places.items():
                add("duplicate-class", f".{c}", f, ln, fam, f"{len(places)} copies, {'identical' if looks == 1 else str(looks) + ' different looks'}: keep one in the global stylesheet")
    for fam, items in comps.items():
        by_name = Counter(i["name"] for i in items)
        for i in items:
            if fam in ("button", "toast") and by_name[i["name"]] > 1 and i is not next(x for x in items if x["name"] == i["name"]):
                add("duplicate-component", i["name"], i["file"], 1, fam)
    for n, t in markup.items():
        for m in re.finditer(r"(?:function|const|class)\s+((?:Old|New)(?:Button|Card|Input|Modal|Dugme|Buton|Kart)|(?:Button|Btn|Card|Input|Modal|Dugme|Buton|Kart)(?:New|Old|V?\d|Copy|Yeni|Eski))\b", t):
            add("duplicate-component", m.group(1), n, line_of(t, m.start()))
    for fam in ("button", "field"):
        if fam not in shared and fam not in css_class and stats[fam]["raw"] >= 3:
            add("no-standard", fam, "", 0, fam, "choose one shared component or class and write it in ui-registry.toon")
    findings, exceptions = split_exceptions(raw, files, spans, add_reasonless := [])
    findings += add_reasonless
    fam_out = {}
    for fam in FAMILIES:
        s, c = stats[fam], shared.get(fam)
        uses = sum(len(re.findall(r"<" + re.escape(c["name"]) + r"\b", t)) for t in markup.values()) if c else 0
        total = uses + s["class"] + s["raw"]
        if not (c or total or recipes[fam] or css_class.get(fam)):
            continue
        ranked = sorted(recipes[fam].items(), key=lambda kv: -len(kv[1]))
        fam_out[fam] = {"component": c["name"] if c else "", "file": c["file"] if c else "", "css_class": css_class.get(fam, ""),
                        "shared_uses": uses + s["class"], "raw": s["raw"], "adoption": round(100 * (uses + s["class"]) / total) if total else None,
                        "recipes": len(ranked), "merge": merge_plan(ranked, selector_at)}
        if options.get(fam):
            fam_out[fam]["options"] = options[fam]
    return {"status": "ok", "root": str(root), "files": len(files), "ignored_files": skipped, "tokens": len(tokens),
            "families": fam_out, "counts": dict(Counter(f["rule"] for f in findings)), "exceptions": exceptions, "findings": findings,
            "components": comps}


def suggest(color, tokens):
    if color in tokens:
        return f"var({tokens[color]})"
    if re.fullmatch(r"#[0-9a-f]{6}", color):
        rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
        for v, name in tokens.items():
            if re.fullmatch(r"#[0-9a-f]{6}", v) and max(abs(x - int(v[i:i + 2], 16)) for x, i in zip(rgb, (1, 3, 5))) <= 8:
                return f"near var({name}) {v}"
    return ""


def merge_plan(ranked, selector_at, limit=8):
    """Most used recipe is the candidate standard; recipes that differ in <= 2 properties can merge."""
    if not ranked:
        return []
    parts = lambda r: dict(p.split(": ", 1) for p in r.split("; ") if ": " in p)
    top = parts(ranked[0][0])
    rows = []
    for i, (r, where) in enumerate(ranked[:limit]):
        p = parts(r)
        diff = [k for k in set(top) | set(p) if top.get(k) != p.get(k)]
        rows.append({"action": "standard?" if i == 0 else "merge" if len(diff) <= 2 else "review", "uses": len(where), "selector": selector_at.get(where[0], ""), "recipe": r[:160], "example": where[0]})
    return rows


def split_exceptions(raw, files, spans, reasonless):
    exempt = defaultdict(list)
    for n, t in files.items():
        if "ui-exception" not in t:
            continue
        for i, line in enumerate(t.splitlines(), 1):
            m = re.search(r"ui-exception\s*:?\s*(.*?)\s*(?:\*/.*|-->.*|\*\}.*)?$", line)
            if not m or "ui-exception" not in line:
                continue
            reason = m.group(1).strip(" }*/")
            if len(reason) < 8:
                reasonless.append({"rule": "exception-no-reason", "value": "ui-exception", "file": n, "line": i, "family": "", "hint": "write why this one must differ"})
                continue
            inside = [s for s in spans[n] if s[0] <= i <= s[1]]
            after = sorted(s for s in spans[n] if i < s[0] <= i + 3)
            for s in inside or [x for x in after if x[0] == after[0][0]]:
                exempt[n].append((*s, reason))
    keep, marked = [], []
    for f in raw:
        hit = next((e for e in exempt[f["file"]] if e[0] <= f["line"] <= e[1]), None)
        if hit:
            marked.append({"rule": f["rule"], "value": f["value"], "file": f["file"], "line": f["line"], "reason": hit[2]})
        else:
            keep.append(f)
    return keep, marked


def group(findings):
    g = defaultdict(list)
    for f in findings:
        g[(f["rule"], f["value"])].append(f)
    return g


def out_dir(root, given):
    if given:
        return Path(given)
    local = Path(root).resolve() / ".agents" / "skills" / SKILL.name
    return local / "outputs" if local.is_dir() else None


def digest(out):
    """Fingerprint of the registry; a changed standard makes old counts incomparable."""
    p = Path(out, "ui-registry.toon")
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12] if p.is_file() else ""


def check(root, out):
    p = Path(out, "ui-baseline.toon") if out else None
    if not p or not p.is_file():
        return {"status": "error", "error": "no baseline: run `baseline --write` first (add --out DIR when the project has no .agents copy of this skill)"}
    base = toon().load(p)
    now = scan(root, out)
    if now["status"] != "ok":
        return now
    was = {(d["rule"], str(d["value"])): d["count"] for d in base.get("drift") or []}
    changed = set((git(root, "diff", "--name-only", "--relative", str(base.get("commit") or "HEAD")) or []) + (git(root, "ls-files", "-o", "--exclude-standard") or []))
    errors, old = [], Counter()
    for (rule, value), items in group(now["findings"]).items():
        before = was.get((rule, value), 0)
        old[rule] += min(before, len(items))
        if len(items) > before or rule == "exception-no-reason":
            items = sorted(items, key=lambda f: (f["file"] not in changed, f["file"], f["line"]))
            touched = [f for f in items if f["file"] in changed]
            errors.append({"rule": rule, "value": value, "was": before, "now": len(items), "why": RULES[rule], "hint": items[0]["hint"],
                           "where": [f"{f['file']}:{f['line']}" for f in (touched or items)[:8]]})
    promote = [{"value": v, "uses": n} for v, n in Counter(e["value"] for e in now["exceptions"] if e["rule"] in ("extra-recipe", "bypass")).items() if n >= 3]
    fixed = sum(was.values()) - sum(old.values())
    status = "fail" if errors else "warn" if sum(old.values()) else "ok"
    moved = base.get("registry", "") != digest(out)
    return {"status": status, "baseline": base.get("date"), "registry_changed": moved,
            "next": "the standard changed after the baseline: save it again with `baseline --write --accept \"registry: <what changed>\"`, then check" if moved else "", "new_errors": len(errors), "old_warnings": sum(old.values()), "fixed_since_baseline": fixed,
            "errors": errors, "warnings": dict(old), "exceptions": now["exceptions"], "promote_to_variant": promote,
            "adoption": {f: v["adoption"] for f, v in now["families"].items() if v["adoption"] is not None}}


def baseline(root, out, write, accept, date):
    now = scan(root, out)
    if now["status"] != "ok":
        return now
    if not out:
        return {"status": "error", "error": "no outputs folder: add --out DIR (the project has no .agents copy of this skill)"}
    target, registry = Path(out, "ui-baseline.toon"), Path(out, "ui-registry.toon")
    accepted, fresh = [], False
    if target.is_file():
        diff = check(root, out)
        accepted = toon().load(target).get("accepted") or []
        if diff["status"] == "fail":
            if not accept or len(accept) < 8:
                return {"status": "fail", "error": "new drift would be hidden by this baseline: fix it, mark it, or pass --accept \"<reason the user agreed to>\"", "errors": diff["errors"]}
            accepted = accepted + [{"date": date, "new_errors": diff["new_errors"], "reason": accept}]
    if write and not registry.is_file():  # save the standard first, so the counts are taken against it
        Path(out).mkdir(parents=True, exist_ok=True)
        toon().dump({"kind": "ui-registry", "status": "draft", "note": "Detected by ui_consistency.py; confirm each row once, then set status: approved.",
                     "families": [{"family": f, "component": v["component"], "file": v["file"], "css_class": v["css_class"], "variants": "", "sizes": "",
                                   "use_when": "" if v["component"] or not v.get("options") else ("CONFIRM" if v["css_class"] else "CHOOSE") + ": " + ", ".join(f".{o['css_class']} ({o['uses']} uses in {o['files']} files)" for o in v["options"])}
                                  for f, v in now["families"].items() if v["component"] or v["css_class"] or v.get("options")],
                     "tokens": [], "ignore": []}, registry)
        now, fresh = scan(root, out), True
    drift = [{"rule": r, "value": v, "count": len(i), "files": len({f["file"] for f in i})} for (r, v), i in sorted(group(now["findings"]).items(), key=lambda kv: (kv[0][0], -len(kv[1]), kv[0][1]))]
    data = {"kind": "ui-baseline", "date": date, "commit": (git(root, "rev-parse", "HEAD") or [""])[0],
            "note": "Drift that existed on this date. Counts may only go down; check reports anything above them as an error.",
            "families": [{k: ("" if v[k] is None else v[k]) for k in ("component", "css_class", "shared_uses", "raw", "adoption", "recipes")} | {"family": f} for f, v in now["families"].items()],
            "accepted": accepted, "drift": drift}
    res = {"status": "ok", "baseline": str(target), "registry": str(registry), "drift_rows": len(drift), "drift_total": sum(d["count"] for d in drift), "families": now["families"], "written": []}
    if write:
        Path(out).mkdir(parents=True, exist_ok=True)
        toon().dump(data | {"registry": digest(out)}, target)
        res["written"] = [target.name] + ([registry.name] if fresh else [])
    return res


def rendered(paths):
    pages = []
    for p in paths:
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            return {"status": "error", "error": f"{p}: {e}"}
        pages += d if isinstance(d, list) else [d]
    looks, texts, native = defaultdict(lambda: {"uses": 0, "pages": set(), "example": ""}), defaultdict(set), []
    for pg in pages:
        for it in pg.get("items", []):
            sig = f"{it['background']} | radius {it['radius']} | {it['border']} | {it['font']} | {it['height']}px"
            L = looks[sig]
            L["uses"] += 1
            L["pages"].add(pg["url"])
            L["example"] = L["example"] or it["text"] or it.get("cls", "")
            if it["text"]:
                texts[it["text"].lower()].add(sig)
            if it.get("native"):
                native.append({"url": pg["url"], "text": it["text"]})
    rows = [{"uses": v["uses"], "pages": len(v["pages"]), "example": v["example"], "look": k} for k, v in sorted(looks.items(), key=lambda kv: -kv[1]["uses"])]
    return {"status": "warn" if native or len(rows) > 6 else "ok", "pages": len(pages), "buttons": sum(r["uses"] for r in rows), "looks": len(rows),
            "radii": dict(Counter(k.split("radius ")[1].split(" |")[0] for k in looks).most_common()),
            "same_label_different_look": sorted(t for t, s in texts.items() if len(s) > 1)[:15], "browser_default": native, "top": rows[:15]}


def selftest():
    with tempfile.TemporaryDirectory() as d:
        r = Path(d)
        (r / "components" / "ui").mkdir(parents=True)
        (r / "components/ui/button.tsx").write_text("export function Button(p) { return <button className='btn' {...p} /> }\n", encoding="utf-8")
        (r / "g.css").write_text(":root { --brand: #112233; }\n.btn { background: var(--brand); border-radius: var(--r); padding: 8px 16px; }\n", encoding="utf-8")
        page = r / "page.tsx"
        page.write_text("export const P = () => <div><Button>ok</Button><button style={{ background: '#112233', borderRadius: 20 }}>x</button></div>\n", encoding="utf-8")
        out = r / "o"
        assert baseline(r, out, True, None, "2026-01-01")["written"] == ["ui-baseline.toon", "ui-registry.toon"]
        assert check(r, out)["status"] == "warn"
        page.write_text(page.read_text(encoding="utf-8").replace("</div>", "<button onClick={() => confirm('?')}>y</button></div>"), encoding="utf-8")
        c = check(r, out)
        assert c["status"] == "fail" and {e["rule"] for e in c["errors"]} == {"browser-default"}, c
        assert baseline(r, out, True, None, "2026-01-02")["status"] == "fail"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("command", nargs="?", default="scan", choices=["scan", "baseline", "check", "snippet", "rendered"])
    ap.add_argument("files", nargs="*", help="JSON files for `rendered`")
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", help="outputs folder (default: the project's own copy of this skill)")
    ap.add_argument("--write", action="store_true", help="baseline: write the two files")
    ap.add_argument("--accept", help="baseline: reason for accepting new drift, agreed by the user")
    ap.add_argument("--date", help="baseline: date stamp (default today)")
    ap.add_argument("--full", action="store_true", help="scan: print every finding, not only the summary")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out = out_dir(a.root, a.out)
    if a.selftest:
        r = selftest()
    elif a.command == "snippet":
        r = {"status": "ok", "snippet": SNIPPET}
        if not a.json:
            print(SNIPPET)
            return 0
    elif a.command == "rendered":
        r = rendered(a.files) if a.files else {"status": "error", "error": "give the JSON files returned by the snippet"}
    elif a.command == "check":
        r = check(a.root, out)
    elif a.command == "baseline":
        import datetime
        r = baseline(a.root, out, a.write, a.accept, a.date or datetime.date.today().isoformat())
    else:
        r = scan(a.root, out)
        r.pop("components", None)
        if not a.full and r["status"] == "ok":
            top = sorted(group(r.pop("findings")).items(), key=lambda kv: -len(kv[1]))[:20]
            r["top"] = [{"rule": k[0], "value": k[1][:120], "count": len(v), "hint": v[0]["hint"], "example": f"{v[0]['file']}:{v[0]['line']}"} for k, v in top]
    print(json.dumps(r, ensure_ascii=False) if a.json else json.dumps(r, ensure_ascii=False, indent=1))
    return 1 if r["status"] in ("fail", "error") else 0


if __name__ == "__main__":
    sys.exit(main())
