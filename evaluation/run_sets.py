"""Run the tool on every check set and compare the annotated ones with
their reference standard.

    python evaluation/run_sets.py SETS.yaml --out RUN_FOLDER

SETS.yaml names the sets (see evaluation/sets.example.yaml): for each, a
folder of papers, if it is annotated the filled workbook, and if wanted a
supplements folder (one folder per paper id, as for batch --supplements:
the batch reads them, and compare counts a PRISMA / ENTREQ checklist or
flow diagram given as a file, as the items file says). Paths are
read relative to the folder of SETS.yaml. The profile is named by its
`profile` key (default: transparency), and compare uses the items file
the profile names. Paper files and workbooks are
not in the repository; keep SETS.yaml next to them.

For each set the run folder gets:
- SET/: the batch output (hits/, papers.csv, paper_item_table.csv, ...);
- SET.compare.txt, SET.results.csv, SET.disagreements.csv: the output of
  annotation/compare.py (annotated sets only; papers the batch could not
  read are left out with --papers);
and, for the whole run, summary.csv (one row per set) and run_info.json
(tool, profile and items versions, the sets file, the date).

Compare two runs with evaluation/diff_runs.py, and PDF with XML input
with evaluation/pdf_vs_xml.py.
"""
import argparse
import csv
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = re.compile(r"Disagreements \(lenient or all\): (\d+); strict: (\d+)")


def load_sets(path):
    """(sets, pdf_xml_pairs, profile): the sets in file order, as
    {name: {"input": Path, "workbook": Path or None, "supplements": Path
    or None}}."""
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = path.resolve().parent
    sets = {}
    for name, entry in (data.get("sets") or {}).items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", str(name)):
            raise SystemExit(f"{path}: set name {name!r}: use letters, digits, _ . - only")
        if not isinstance(entry, dict) or "input" not in entry:
            raise SystemExit(f"{path}: set {name!r} needs an 'input' folder")
        workbook, supplements = entry.get("workbook"), entry.get("supplements")
        sets[str(name)] = dict(input=base / entry["input"],
                               workbook=base / workbook if workbook else None,
                               supplements=base / supplements if supplements else None)
    if not sets:
        raise SystemExit(f"{path}: no sets")
    pairs = []
    for pair in data.get("pdf_xml_pairs") or []:
        if len(pair) != 2 or any(p not in sets for p in pair):
            raise SystemExit(f"{path}: pdf_xml_pairs entry {pair!r}: two set names")
        pairs.append(tuple(pair))
    # a YAML file (relative to the sets file) or a bundled profile name
    profile = str(data.get("profile") or "transparency")
    bundled = ROOT / "config" / "profiles" / f"{profile}.yaml"
    profile = base / profile if (base / profile).is_file() or not bundled.is_file() else bundled
    return sets, pairs, profile


def items_of(profile):
    """The items file the profile names (key `items`, a file beside the
    profile or in annotation/), else the default profile's."""
    name = (yaml.safe_load(Path(profile).read_text(encoding="utf-8")) or {}).get("items")
    beside = Path(profile).parent / name if name else None
    path = beside if beside and beside.is_file() else ROOT / "annotation" / (name or "items_transparency.yaml")
    if not path.is_file():
        raise SystemExit(f"{profile}: items file {path.name} not found beside it or in annotation/")
    return path


def git_commit():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return out + (" (with uncommitted changes)" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return ""


def run_set(name, entry, profile, out, python=sys.executable):
    """Batch (and compare, if there is a workbook) for one set. Returns
    its summary row."""
    if not entry["input"].is_dir():
        raise SystemExit(f"set {name}: input folder {entry['input']} not found")
    supplements = entry.get("supplements")
    if supplements and not supplements.is_dir():
        raise SystemExit(f"set {name}: supplements folder {supplements} not found")
    log = out / "errors.log"
    with open(log, "a", encoding="utf-8") as err:
        subprocess.run([python, str(ROOT / "src/batch.py"), str(profile), str(entry["input"]),
                        "--out", str(out / name),
                        *(["--supplements", str(supplements)] if supplements else [])],
                       check=True, stdout=subprocess.DEVNULL, stderr=err)
    with open(out / name / "papers.csv", encoding="utf-8-sig", newline="") as f:
        papers = list(csv.DictReader(f))
    row = dict(set=name, papers=len(papers), unread=sum(bool(p["error"]) for p in papers),
               annotated="no", disagreements="", strict="")
    if entry["workbook"]:
        if not entry["workbook"].is_file():
            raise SystemExit(f"set {name}: workbook {entry['workbook']} not found")
        hits = sorted(str(p) for p in (out / name / "hits").glob("*.csv"))
        with open(out / f"{name}.compare.txt", "w", encoding="utf-8") as txt, \
                open(log, "a", encoding="utf-8") as err:
            subprocess.run([python, str(ROOT / "annotation/compare.py"), str(entry["workbook"]),
                            *hits, "--items", str(items_of(profile)), "--papers", str(out / name / "papers.csv"),
                            "--out", str(out / f"{name}.disagreements.csv"),
                            "--results", str(out / f"{name}.results.csv"),
                            *(["--supplement-hits", str(out / name / "supplement_hits")]
                              if supplements else [])],
                           check=True, stdout=txt, stderr=err)
        m = SUMMARY.search((out / f"{name}.compare.txt").read_text(encoding="utf-8"))
        row.update(annotated="yes", disagreements=m.group(1) if m else "?",
                   strict=m.group(2) if m else "?")
    row["supplements"] = "yes" if supplements else "no"
    return row


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the tool on the check sets of SETS.yaml.")
    ap.add_argument("sets", help="YAML file with the sets (see evaluation/sets.example.yaml)")
    ap.add_argument("--out", required=True, help="run folder (new, or one made by this script)")
    ap.add_argument("--only", nargs="+", help="run only these sets")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace a run folder made earlier by this script")
    args = ap.parse_args(argv)

    sets, _, profile = load_sets(args.sets)
    if args.only:
        unknown = [s for s in args.only if s not in sets]
        if unknown:
            raise SystemExit(f"--only: not in {args.sets}: {', '.join(unknown)}")
        sets = {k: v for k, v in sets.items() if k in args.only}
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        # only a folder this script made is removed
        if not (args.overwrite and (out / "run_info.json").is_file()):
            raise SystemExit(f"{out} is not empty. Use a new folder, or --overwrite for a "
                             f"run folder made by this script.")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    profile_data = yaml.safe_load(Path(profile).read_text(encoding="utf-8"))
    items = yaml.safe_load(items_of(profile).read_text(encoding="utf-8"))
    version = re.search(r'__version__\s*=\s*"(.+?)"',
                        (ROOT / "src/version.py").read_text(encoding="utf-8"))
    info = dict(date=datetime.datetime.now().isoformat(timespec="seconds"),
                tool_version=version.group(1) if version else "",
                profile=str(profile), profile_version=str(profile_data.get("version", "")),
                items_version=str(items.get("version", "")), git_commit=git_commit(),
                sets_file=str(Path(args.sets).resolve()),
                sets_file_sha256=hashlib.sha256(Path(args.sets).read_bytes()).hexdigest(),
                sets=list(sets), python=sys.version.split()[0])
    (out / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    rows = []
    for name, entry in sets.items():
        row = run_set(name, entry, profile, out)
        rows.append(row)
        extra = (f"disagreements (lenient or all) {row['disagreements']}, strict {row['strict']}"
                 if row["annotated"] == "yes" else "not annotated")
        print(f"{name}: {row['papers']} papers ({row['unread']} not read), {extra}")
    with open(out / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if (out / "errors.log").exists() and (out / "errors.log").stat().st_size:
        print(f"Messages from batch / compare: {out / 'errors.log'}")


if __name__ == "__main__":
    main()
