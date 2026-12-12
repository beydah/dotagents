"""Compare token counts of versioned role rules and flows in a dotagents clone.

Run python -m pip install tiktoken==0.14.0, then
python docs/assets/src/benchmark.py [revision]. The default revision is HEAD.
The first run of tiktoken may download the public tokenizer vocabulary.
Counts exclude chat wrappers and trailing newlines. Each file is encoded
separately. These measurements cover input size only, not retrieval or latency.
"""

import json
from pathlib import Path
import subprocess
import sys

import tiktoken

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import _toon


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    sha = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    encoding = tiktoken.get_encoding("o200k_base")
    groups = {"rules": "roles/*/RULES.toon", "flows": "flows/*.toon"}
    results = {}
    for group, pattern in groups.items():
        counts = dict(files=0, toon=0, compact_json=0, pretty_json=0)
        folder = pattern.split("/")[0]
        paths = git("ls-tree", "-r", "--name-only", sha, folder).splitlines()
        for path in paths:
            if not Path(path).match(pattern):
                continue
            source = git("show", f"{sha}:{path}").replace("\r\n", "\n").rstrip("\n")
            obj = _toon.loads(source)
            versions = {
                "toon": source,
                "compact_json": json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
                "pretty_json": json.dumps(obj, ensure_ascii=False, indent=2),
            }
            if _toon.loads(_toon.dumps(obj)) != obj:
                raise ValueError(f"TOON round trip failed for {path}")
            for label, document in versions.items():
                if label != "toon" and json.loads(document) != obj:
                    raise ValueError(f"JSON round trip failed for {path}")
                counts[label] += len(encoding.encode_ordinary(document))
            counts["files"] += 1
        if not counts["files"]:
            raise ValueError(f"No matching files for {pattern}")
        results[group] = counts
    results["total"] = {k: sum(row[k] for row in results.values()) for k in counts}
    print(json.dumps(dict(revision=sha, tokenizer=encoding.name, results=results), indent=2))


if __name__ == "__main__":
    main()
