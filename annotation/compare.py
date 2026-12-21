"""Compare a filled reference-standard workbook with the tool's hits.

Usage:
    python annotation/compare.py STANDARD.xlsx HITS.csv [HITS.csv ...] [--out DISAGREEMENTS.csv]
        [--results RESULTS.csv] [--reference-table REFERENCE.csv]
        [--supplement-hits RUN/supplement_hits]

For each item with a `match` field in the items file (--items), a paper counts as
"found by the tool" if hits.csv has at least one row that matches. This is
compared with the "reported" column (yes / no). Rows marked unclear, n/a
or left empty are left out.

Each hits file is linked to a paper by its paper_id column (or file name):
an exact match, or a paper_id that ends with "-" + the workbook's paper id
(uploaded files sometimes get a prefix).

Tool items are scored twice: lenient (use stated or from context) and
strict (only rows where the workbook says use_basis "stated" and the tool
says use_basis "stated").

With --supplement-hits FOLDER (the batch's supplement_hits/, made with
--supplements): for items with `supplements: true` in the items file
(PRISMA, ENTREQ), the paper's supplement hits that can count (a
checklist title or flow diagram caption, supplement_cue yes) count as
found too, as in the batch's paper x item table.

Rows the tool marks negation_suspected ("We did not use CERQual") do not
count as found, as in the items file (a negation only is "no"). Use
--keep-negated to count them. The reported column is read without regard
to case or spaces ("Yes " is yes); other values are listed as warnings.

The output (and the disagreements file) may hold text from papers: keep it
in annotation_data/, out of the repository.
"""
import argparse
import csv
import math
import sys
from collections import Counter
from pathlib import Path

import yaml
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.compare
    from ..errors import MethodTraceError
    from ..paths import items_for_output
    from ..judge import (STRICT, column_name, found_rows, found_with_supplements,  # noqa: F401
                         is_tool_item, judged_items, matches, modes, negated)
else:                           # python annotation/compare.py
    sys.path.insert(0, str(HERE.parent / "src"))
    from errors import MethodTraceError  # noqa: E402
    from paths import items_for_output  # noqa: E402
    from judge import (STRICT, column_name, found_rows,  # noqa: E402,F401
                       found_with_supplements, is_tool_item, judged_items, matches, modes,
                       negated)


REPORTED = {"yes", "no", "unclear", "n/a"}


USE_BASES = {"stated", "context"}


def missing_use_basis(records, items):
    """Warnings for tool items recorded yes without a use_basis (strict
    mode counts them as not stated)."""
    tool_items = {i["id"] for i in items if is_tool_item(i)}   # the rule of judge.py
    return [f"{paper} {item}: reported yes but use_basis is empty "
            f"(strict mode counts it as not stated)"
            for (paper, item), rec in sorted(records.items())
            if item in tool_items and rec.get("reported") == "yes" and not rec.get("use_basis")]


def read_records(path, warnings=None):
    """{(paper id, item id): record dict} from the Records sheet. reported
    and use_basis are tidied (case, spaces); values that are not allowed
    are added to warnings and treated as empty."""
    ws = load_workbook(path, data_only=True)["Records"]
    header = [c.value for c in ws[1]]
    out = {}
    for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
        rec = dict(zip(header, row))
        if not (rec.get("paper_id") and rec.get("item_id")):
            continue
        for key in ("reported", "use_basis"):
            value = rec.get(key)
            rec[key] = str(value).strip().lower() if value not in (None, "") else None
        if rec["reported"] and rec["reported"] not in REPORTED:
            if warnings is not None:
                warnings.append(f"Records row {n}: reported = {rec['reported']!r} "
                                f"is not yes / no / unclear / n/a (left out)")
            rec["reported"] = None
        if rec["use_basis"] and rec["use_basis"] not in USE_BASES:
            if warnings is not None:
                warnings.append(f"Records row {n}: use_basis = {rec['use_basis']!r} "
                                f"is not stated / context (treated as empty)")
            rec["use_basis"] = None
        out[(str(rec["paper_id"]), rec["item_id"])] = rec
    return out


def read_hits(paths, paper_ids):
    """{paper id: [rows]}. Raises if a file cannot be linked to one paper,
    or if two files link to the same paper."""
    out, sources = {}, {}
    for path in paths:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        names = {r["paper_id"] for r in rows} or {Path(path).stem}
        names.add(Path(path).stem)
        # an exact id first; "run-PMC1" for "PMC1" only if no id is exact
        # (else "sub-paper-1" would also link to "paper-1")
        found = [p for p in paper_ids if p in names]
        if not found:
            found = [p for p in paper_ids if any(n.endswith("-" + p) for n in names)]
        if len(found) != 1:
            raise SystemExit(f"Cannot link {path} to one paper in the workbook "
                             f"(found {found or 'none'}). Rename the file to the paper id.")
        if found[0] in out:
            raise SystemExit(f"Two hits files for paper {found[0]}: {sources[found[0]]} "
                             f"and {path}. Keep one.")
        sources[found[0]] = path
        out[found[0]] = rows
    return out


def unreadable(papers_csv, hits):
    """Papers of hits (workbook ids) whose batch row in papers_csv has an
    error. Batch ids are linked to workbook ids as in read_hits (the same
    id, or a batch id ending with "-" + the workbook id). Their hits files
    are empty, so they would count as "not reported"; make_map leaves
    them out too."""
    with open(papers_csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"paper_id", "error"} <= set(rows[0]):
        raise SystemExit(f"{papers_csv} has no paper_id / error columns (batch papers.csv)")
    bad = {r["paper_id"] for r in rows if r["error"].strip()}
    return sorted(p for p in hits if p in bad or any(b.endswith("-" + p) for b in bad))


def score(counts):
    tp, fp, fn = counts["TP"], counts["FP"], counts["FN"]
    recall = tp / (tp + fn) if tp + fn else None
    precision = tp / (tp + fp) if tp + fp else None
    return recall, precision


def fmt(x):
    return "-" if x is None else f"{x:.2f}"


def compare(records, hits, items, keep_negated=False, supplements=None):
    """Return (lines of results, disagreement rows). The tool's judgement
    comes from src/judge.py, the same rule as in the batch output.
    supplements: {paper id: supplement hit rows} (or None)."""
    supplements = supplements or {}
    results, disagreements = [], []
    for item in judged_items(items):
        for mode in modes(item):
            counts = Counter()
            for paper, rows in hits.items():
                rec = records.get((paper, item["id"]))
                gold = (rec or {}).get("reported")
                if gold not in ("yes", "no"):
                    continue
                found = found_with_supplements(rows, supplements.get(paper), item, mode,
                                               keep_negated)
                said_yes = gold == "yes"
                if mode == STRICT:
                    said_yes = said_yes and rec.get("use_basis") == "stated"
                kind = ("TP" if said_yes and found else "FN" if said_yes
                        else "FP" if found else "TN")
                counts[kind] += 1
                if kind in ("FP", "FN"):
                    disagreements.append(dict(
                        paper_id=paper, item_id=item["id"], mode=mode, kind=kind,
                        workbook_note=(rec or {}).get("evidence_note") or "",
                        tool_rows=" || ".join(
                            f'[{" | ".join(x for x in (r.get("part"), r.get("file")) if x)}] '
                            f'{r.get("use") or ""} {r["sentence"]}'
                            for r in found)))
            recall, precision = score(counts)
            results.append(dict(item_id=item["id"], mode=mode, n=sum(counts.values()),
                                TP=counts["TP"], FP=counts["FP"], FN=counts["FN"],
                                TN=counts["TN"], recall=fmt(recall), precision=fmt(precision)))
    return results, disagreements


def reference_table(records, items):
    """Rows of a paper x item table of reference values, with the same
    columns as the tool's paper_item_table.csv (ITEM, and ITEM_strict for
    tool items: reported with use_basis stated): 1 / 0, empty when the
    record is unclear, n/a or empty. For make_map --reference: papers with
    a reference value are counted by it, not corrected."""
    papers = sorted({p for p, _ in records})
    rows = []
    for paper in papers:
        row = {"paper_id": paper}
        for item in judged_items(items):
            for mode in modes(item):
                rec = records.get((paper, item["id"])) or {}
                gold = rec.get("reported")
                if gold not in ("yes", "no"):
                    value = ""
                else:
                    yes = gold == "yes"
                    if mode == STRICT:
                        yes = yes and rec.get("use_basis") == "stated"
                    value = "1" if yes else "0"
                row[column_name(item, mode)] = value
        rows.append(row)
    return rows


def _hypergeom(n, ea, eb):
    """P(X = k) for k = 0 .. min(ea, eb): X errors on both items when ea
    of n papers have an error on A and eb are drawn for B at random."""
    total = math.comb(n, eb)
    return [math.comb(ea, k) * math.comb(n - ea, eb - k) / total
            for k in range(min(ea, eb) + 1)]


def pair_errors(records, hits, items, keep_negated=False, supplements=None):
    """Check of the assumption behind the corrected co-occurrence
    (src/make_map.py): are the tool's errors on two items independent
    given the true values? For each pair of judged items (lenient / all
    mode), over the papers with a yes / no record for both, the papers
    are split by their reference values (A yes / no x B yes / no), since
    the correction assumes independence within each of these four
    groups; pooled over the groups, two items with different error rates
    for yes and no papers would look dependent (or independent) when they
    are not. Written: errors on A, on B, on both; the number expected on
    both under conditional independence (sum over the groups of
    errors_A x errors_B / papers); and the chance of seeing at least that
    many (the sum of four independent hypergeometric counts, convolved).
    by_reference gives, per group (A then B, 1 = yes), papers, errors on
    A, on B and on both. Only pairs with an error on each item are
    written. The chance is one-sided (more shared errors than expected)
    and not adjusted for the many pairs tested: read it as a screen, not
    a test. The direction of the bias depends on the group (see
    by_reference): shared errors in the groups where both reference
    values agree (yes / yes, no / no) make the corrected co-occurrence
    too high; in the groups where they differ (yes / no, no / yes) they
    make it too low (an FN on one item with an FP on the other moves
    papers between the "one only" cells and out of "both")."""
    supplements = supplements or {}
    errors, truth = {}, {}
    for item in judged_items(items):
        mode = modes(item)[0]
        for paper, rows in hits.items():
            rec = records.get((paper, item["id"]))
            gold = (rec or {}).get("reported")
            if gold not in ("yes", "no"):
                continue
            found = bool(found_with_supplements(rows, supplements.get(paper), item, mode,
                                                keep_negated))
            errors.setdefault(item["id"], {})[paper] = found != (gold == "yes")
            truth.setdefault(item["id"], {})[paper] = gold == "yes"
    ids = list(errors)
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            papers = [p for p in errors[a] if p in errors[b]]
            ea = sum(errors[a][p] for p in papers)
            eb = sum(errors[b][p] for p in papers)
            if not (ea and eb):
                continue
            both = sum(errors[a][p] and errors[b][p] for p in papers)
            expected, dist, groups = 0.0, [1.0], []
            for ta, tb in ((True, True), (True, False), (False, True), (False, False)):
                g = [p for p in papers if truth[a][p] == ta and truth[b][p] == tb]
                if not g:
                    continue
                ga = sum(errors[a][p] for p in g)
                gb = sum(errors[b][p] for p in g)
                gboth = sum(errors[a][p] and errors[b][p] for p in g)
                groups.append(f"{int(ta)}{int(tb)}: {len(g)} papers, {ga}/{gb}/{gboth}")
                expected += ga * gb / len(g)
                h = _hypergeom(len(g), ga, gb)
                dist = [sum(dist[j] * h[k - j] for j in range(len(dist)) if 0 <= k - j < len(h))
                        for k in range(len(dist) + len(h) - 1)]
            p_value = min(1.0, sum(dist[both:]))
            out.append(dict(item_a=a, item_b=b, papers=len(papers), errors_a=ea, errors_b=eb,
                            errors_both=both, expected_both=f"{expected:.2f}",
                            p_at_least=f"{p_value:.3f}", by_reference="; ".join(groups)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare a filled workbook with hits.csv files.")
    ap.add_argument("workbook")
    ap.add_argument("hits", nargs="+")
    ap.add_argument("--items",
                    help="items file: a YAML file or a bundled name, e.g. items_ts "
                         "(default: the one the batch recorded in --papers, else "
                         "items_transparency)")
    ap.add_argument("--out", help="write the disagreements (FP and FN) to this CSV")
    ap.add_argument("--reference-table",
                    help="write the reference values as a paper x item table (1 / 0), for "
                         "map --reference")
    ap.add_argument("--results",
                    help="write the results table (recall, precision per item) to this CSV, "
                         "for batch / map --accuracy")
    ap.add_argument("--pair-errors",
                    help="write, for each pair of items, how often the tool erred on both "
                         "(check of the independence assumed by the corrected co-occurrence)")
    ap.add_argument("--papers",
                    help="papers.csv of the batch run: papers it could not read (error "
                         "column) are left out, as in the map")
    ap.add_argument("--keep-negated", action="store_true",
                    help="count rows marked negation_suspected as found")
    ap.add_argument("--supplement-hits",
                    help="the batch's supplement_hits/ folder (batch --supplements): for items "
                         "with supplements: true, a checklist or flow diagram given as a "
                         "file counts as found")
    args = ap.parse_args(argv)

    try:
        args.items = items_for_output(args.items, args.papers,
                                      HERE / "items_transparency.yaml")[0]
    except MethodTraceError as e:
        sys.exit(str(e))
    items = yaml.safe_load(Path(args.items).read_text(encoding="utf-8"))["items"]
    warnings = []
    records = read_records(args.workbook, warnings)
    warnings += missing_use_basis(records, items)
    papers = sorted({p for p, _ in records})
    hits = read_hits(args.hits, papers)
    unread = unreadable(args.papers, hits) if args.papers else []
    for p in unread:
        del hits[p]
    missing = [p for p in papers if p not in hits and p not in unread]
    supplements = {}
    if args.supplement_hits:
        folder = Path(args.supplement_hits)
        if not folder.is_dir():
            raise SystemExit(f"Supplement hits folder not found: {folder}")
        supplements = read_hits(sorted(folder.glob("*.csv")), papers)
    results, disagreements = compare(records, hits, items, args.keep_negated, supplements)

    cols = ["item_id", "mode", "n", "TP", "FP", "FN", "TN", "recall", "precision"]
    w = csv.DictWriter(sys.stdout, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(results)
    if args.reference_table:
        ref = reference_table(records, items)
        Path(args.reference_table).parent.mkdir(parents=True, exist_ok=True)
        with open(args.reference_table, "w", encoding="utf-8-sig", newline="") as f:
            fw = csv.DictWriter(f, fieldnames=list(ref[0]) if ref else ["paper_id"])
            fw.writeheader()
            fw.writerows(ref)
    if args.results:
        Path(args.results).parent.mkdir(parents=True, exist_ok=True)
        with open(args.results, "w", encoding="utf-8-sig", newline="") as f:
            rw = csv.DictWriter(f, fieldnames=cols)
            rw.writeheader()
            rw.writerows(results)
    for line in warnings:
        print("Warning: " + line, file=sys.stderr)
    print(f"\n{len(hits)} papers compared. Papers without a hits file (left out): "
          f"{', '.join(missing) or 'none'}. Papers the batch could not read (left out): "
          f"{', '.join(unread) or 'none'}. Disagreements (lenient or all): "
          f"{sum(d['mode'] != 'strict' for d in disagreements)}; strict: "
          f"{sum(d['mode'] == 'strict' for d in disagreements)}.")
    print("Performance on these papers only. Use papers that were not used for "
          "tuning when you report recall and precision.")
    if args.pair_errors:
        pairs = pair_errors(records, hits, items, args.keep_negated, supplements)
        Path(args.pair_errors).parent.mkdir(parents=True, exist_ok=True)
        with open(args.pair_errors, "w", encoding="utf-8-sig", newline="") as f:
            pw = csv.DictWriter(f, fieldnames=["item_a", "item_b", "papers", "errors_a",
                                               "errors_b", "errors_both", "expected_both",
                                               "p_at_least", "by_reference"])
            pw.writeheader()
            pw.writerows(pairs)
        observed = sum(r["errors_both"] for r in pairs)
        expected = sum(float(r["expected_both"]) for r in pairs)
        print(f"Errors on both items of a pair: {observed} (expected if independent: "
              f"{expected:.1f}; pairs with p < 0.05: "
              f"{sum(float(r['p_at_least']) < 0.05 for r in pairs)} of {len(pairs)}).")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
            dw = csv.DictWriter(f, fieldnames=["paper_id", "item_id", "mode", "kind",
                                               "workbook_note", "tool_rows"])
            dw.writeheader()
            dw.writerows(disagreements)


if __name__ == "__main__":
    main()
