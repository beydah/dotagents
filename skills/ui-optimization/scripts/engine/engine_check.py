#!/usr/bin/env python3
"""Check the vendored design engine in scripts/engine/ without running it.

Verifies the launchers (impeccable, impeccable.cmd), VERSION, engine-checksums.txt (has digests
for the pinned version) with the .vendored marker and command-metadata.json; reports
whether a platform binary is cached. Read-only. Status: ok | fail | error.
"""
import argparse, json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(base=HERE):
    base = Path(base)
    if not base.is_dir():
        return {"status": "error", "error": f"not a directory: {base}"}
    problems = []
    for f in ("impeccable", "impeccable.cmd", "VERSION", "engine-checksums.txt", ".vendored", "command-metadata.json"):
        if not (base / f).is_file():
            problems.append(f"missing {f}")
    version = (base / "VERSION").read_text(encoding="utf-8").strip() if (base / "VERSION").is_file() else ""
    if version and not re.fullmatch(r"\d+\.\d+\.\d+", version):
        problems.append(f"VERSION is not semver: {version!r}")
    digests = 0
    if (base / "engine-checksums.txt").is_file() and version:
        for ln in (base / "engine-checksums.txt").read_text(encoding="utf-8").splitlines():
            parts = ln.split()
            if len(parts) == 3 and parts[0] == version and re.fullmatch(r"[0-9a-f]{64}", parts[2]):
                digests += 1
        if not digests:
            problems.append(f"no checksums recorded for {version}")
    if (base / "command-metadata.json").is_file():
        try:
            json.loads((base / "command-metadata.json").read_text(encoding="utf-8"))
        except ValueError:
            problems.append("command-metadata.json is not valid JSON")
    cached = sorted(str(p.relative_to(base)) for p in (base / "bin").glob("*/impeccable*")) if (base / "bin").is_dir() else []
    return {"status": "fail" if problems else "ok", "dir": str(base), "version": version,
            "digests": digests, "binary_cached": bool(cached), "problems": problems,
            "note": "the launcher downloads and verifies the binary on first run when none is cached"}


def selftest():
    r = check()
    assert r["status"] in ("ok", "fail") and "version" in r
    with tempfile.TemporaryDirectory() as t:
        assert check(t)["status"] == "fail"
        Path(t, "VERSION").write_text("x.y", encoding="utf-8")
        assert any("semver" in p for p in check(t)["problems"])
    assert check(Path(HERE, "no-such-dir"))["status"] == "error"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default=str(HERE), help="folder holding the launcher (default: scripts/engine/)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    r = selftest() if a.selftest else check(a.dir)
    print(json.dumps(r, ensure_ascii=False) if a.json else "\n".join(f"{k}: {v}" for k, v in r.items()))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
