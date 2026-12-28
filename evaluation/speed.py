"""How long the tool takes for each paper, and on what computer.

    python evaluation/speed.py FILES... --out SPEED.csv [--profile transparency]

Reads the papers one after another in one process on one core, as `batch
--tables --jobs 1` does without writing files (the text, the tables, the
rules, the text checks), and measures the time of each. The first paper is read once
before, so that loading the program is not counted. SPEED.csv has paper_id,
pages, seconds and error of each paper; the summary with the computer
and the versions is printed as Markdown. Run it with nothing else running.
"""
import argparse
import csv
import os
import platform
import statistics
import sys
import time
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from batch import quality, read_one  # noqa: E402
from matcher import load_profile  # noqa: E402
from run import resolve_profile  # noqa: E402
from version import __version__  # noqa: E402


def processor():
    """The name of the processor, as the system gives it."""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def pages_of(path):
    """Pages of a PDF; "" for XML or a file that cannot be opened."""
    if path.suffix.lower() != ".pdf":
        return ""
    import pypdfium2 as pdfium
    try:
        with pdfium.PdfDocument(path) as pdf:
            return len(pdf)
    except pdfium.PdfiumError:
        return ""


def measure(profile, path):
    start = time.perf_counter()
    tables, checks = [], {}
    _, _, error = read_one(profile, path, False, tables=tables, checks=checks)
    quality(path, path.suffix.lower() == ".pdf", error, tables, False, checks)
    seconds = time.perf_counter() - start       # before pages_of, which opens the file again
    return dict(paper_id=path.stem, pages=pages_of(path), seconds=seconds, error=error)


def summary(rows):
    seconds = [r["seconds"] for r in rows]
    paged = [r for r in rows if r["pages"]]
    tenths = statistics.quantiles(seconds, n=10) if len(seconds) > 1 else seconds * 9
    lines = [("papers", str(len(rows))), ("not read", str(sum(bool(r["error"]) for r in rows))),
             ("seconds per paper, median", f"{statistics.median(seconds):.2f}"),
             ("seconds per paper, mean", f"{statistics.mean(seconds):.2f}"),
             ("seconds per paper, 1 in 10 takes longer than", f"{tenths[8]:.2f}")]
    if paged:
        pages = sum(r["pages"] for r in paged)
        lines += [("pages per paper, mean", f"{pages / len(paged):.1f}"),
                  ("seconds per page", f"{sum(r['seconds'] for r in paged) / pages:.3f}")]
    return lines


def computer():
    return [("processor", processor()), ("cores (one used)", str(os.cpu_count())),
            ("system", platform.platform()), ("Python", platform.python_version()),
            ("MethodTrace", __version__), ("pypdfium2", version("pypdfium2")), ("pypdf", version("pypdf"))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--out", required=True)
    ap.add_argument("--profile", default="transparency")
    a = ap.parse_args(argv)
    profile = load_profile(resolve_profile(a.profile))
    measure(profile, a.files[0])
    rows = [measure(profile, path) for path in a.files]
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["paper_id", "pages", "seconds", "error"])
        w.writeheader()
        w.writerows(dict(r, seconds=f"{r['seconds']:.3f}") for r in rows)
    print("| | |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in summary(rows) + computer()))


if __name__ == "__main__":
    main()
