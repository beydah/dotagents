"""Compare five representations of one public table and simulate role selection.

Use a full Git clone and Python 3.11+ with python-docx==1.2.0 and tiktoken==0.14.0.
Run python docs/assets/src/format-study.py from the repository root.
The tokenizer may fetch its public vocabulary once. No model is called.
The table contains only role, id, added and rule. File metadata is excluded.
Timing covers in-memory serialization and parsing of the entire table, including
DOCX packaging. Tokenization, Git access, disk I/O and validation are excluded.
"""

import csv
import io
import json
import platform
import statistics
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import docx
import tiktoken

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import _toon

REV = "14d9c1a1c4e93cccfa39ef55e2369d53cd2cdf20"
COLUMNS = ["role", "id", "added", "rule"]
TRIALS = 21
TASK = ("Verify the chat fix: replay an HTTP 200 response with a delta event, "
        "confirm the reply appears, and report any regressions.")
QA = "roles/07_qa-engineer/"


def snapshot():
    data = subprocess.check_output(["git", "archive", "--format=tar", REV, "roles"], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        files = {
            f.name: archive.extractfile(f).read().decode().replace("\r\n", "\n").rstrip("\n")
            for f in archive if f.isfile()
        }
    rows = []
    for path, source in sorted(files.items()):
        if path.endswith("/RULES.toon"):
            role = _toon.loads(source)
            for rule in role["rules"]:
                rows.append({"role": role["role"], **rule})
    for row in rows:
        if list(row) != COLUMNS or any(
            not isinstance(v, str) or v.strip() != v or set(v) & set("|\r\n\t")
            for v in row.values()
        ):
            raise ValueError("The table renderer needs flat single-line fields without pipes.")
    return files, rows


def encode_csv(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().removesuffix("\n").encode()


def encode_md(rows):
    def line(fields):
        return "| " + " | ".join(fields) + " |"
    lines = [line(COLUMNS), line(["---"] * len(COLUMNS))]
    lines.extend(line(row.values()) for row in rows)
    return "\n".join(lines).encode()


def decode_md(data):
    lines = data.decode().splitlines()
    cells = [[v.strip() for v in line[1:-1].split("|")] for line in lines]
    return [dict(zip(cells[0], row, strict=True)) for row in cells[2:]]


def encode_docx(rows):
    document = docx.Document()
    table = document.add_table(rows=0, cols=len(COLUMNS))
    for fields in [COLUMNS] + [row.values() for row in rows]:
        for cell, field in zip(table.add_row().cells, fields, strict=True):
            cell.text = field
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def docx_cells(data):
    table = docx.Document(io.BytesIO(data)).tables[0]
    return [[cell.text for cell in row.cells] for row in table.rows]


def decode_docx(data):
    cells = docx_cells(data)
    return [dict(zip(cells[0], row, strict=True)) for row in cells[1:]]


CODECS = {
    ".toon": (lambda rows: _toon.dumps({"rules": rows}).encode(), lambda b: _toon.loads(b.decode())["rules"]),
    ".json": (lambda rows: json.dumps({"rules": rows}, ensure_ascii=False, separators=(",", ":")).encode(),
              lambda b: json.loads(b)["rules"]),
    ".md": (encode_md, decode_md),
    ".csv": (encode_csv, lambda b: list(csv.DictReader(io.StringIO(b.decode())))),
    ".docx": (encode_docx, decode_docx),
}


def median_ms(fn, arg):
    samples = []
    for _ in range(TRIALS):
        start = time.perf_counter_ns()
        fn(arg)
        samples.append(time.perf_counter_ns() - start)
    return round(statistics.median(samples) / 1_000_000, 5)


def measure(name, rows, count):
    encode, decode = CODECS[name]
    data = encode(rows)
    if decode(data) != rows:
        raise ValueError(f"Round trip failed for {name}")
    if name == ".docx":
        text = "\n".join("\t".join(row) for row in docx_cells(data))
    else:
        text = data.decode()
    return dict(format=name, tokens=count(text), bytes=len(data),
                encode_ms=median_ms(encode, rows), decode_ms=median_ms(decode, data),
                equal=True)


def contexts(files, count):
    # Same request in every case. No system prompts, paths, wrappers or generated answers.
    bundles = {
        "none": [],
        "single": [QA + "RULES.toon"],
        "scoped": [path for path in files if path.startswith(QA)],
        "all": sorted(files),
    }
    for name, paths in bundles.items():
        tokens = sum(count(files[path]) for path in paths)
        yield dict(name=name, files=len(paths), tokens=tokens, total_tokens=tokens + count(TASK))


def main():
    files, rows = snapshot()
    encoding = tiktoken.get_encoding("o200k_base")

    def count(text):
        return len(encoding.encode_ordinary(text))

    report = dict(
        revision=REV, rows=len(rows), columns=COLUMNS, tokenizer=encoding.name, trials=TRIALS,
        environment=dict(python=platform.python_version(), system=platform.system(),
                         machine=platform.machine(), tiktoken=tiktoken.__version__,
                         python_docx=docx.__version__),
        formats=[measure(name, rows, count) for name in CODECS],
        task=TASK, contexts=list(contexts(files, count)),
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
