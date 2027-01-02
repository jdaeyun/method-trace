"""Compare a filled reference-standard workbook with the tool's hits.
STANDARD is the workbook, or the CSV file of `methodtrace annotate`.

Usage:
    python annotation/compare.py STANDARD.xlsx HITS [HITS ...] [--out DISAGREEMENTS.csv]
        [--values RUN/paper_values.csv] [--reference-numbers NUMBERS.csv]
        [--results RESULTS.csv] [--reference-table REFERENCE.csv]
        [--supplement-hits RUN/supplement_hits]
        [--pair-errors PAIRS.csv [--strict]] [--by COLUMN --groups GROUPS.csv --group-results OUT.csv]

HITS is the hits/ folder of a batch run, or a hits file.

For each item with a `match` field in the items file (--items), a paper counts as
"found by the tool" if hits.csv has at least one row that matches. This is
compared with the "reported" column (yes / no). Rows marked unclear, n/a
or left empty are left out.

Each hits file is linked to a paper by its paper_id column (or file name):
an exact match, or a paper_id that ends with "-" + the workbook's paper id
(uploaded files sometimes get a prefix).

With --papers PAPERS.csv (the batch run's), the hits files of papers that
are in the run but not in the workbook are left out, so the whole hits/
folder can be given for a workbook with a sample of the run.

Tool items are scored twice: lenient (use stated or from context) and
strict (only rows where the workbook says use_basis "stated" and the tool
says use_basis "stated").

With --supplement-hits FOLDER (the batch's supplement_hits/, made with
--supplements): for items with `supplements: true` in the items file
(PRISMA, ENTREQ), the paper's supplement hits that can count (a
checklist title or flow diagram caption, supplement_cue yes) count as
found too, as in the batch's paper x item table.

Items that ask for a number (kind: number in the items file) are compared
with the column of the same name in --values, the paper_values.csv of the batch run: how
often the number is the same, and in --out each paper in which it is another one,
is missed, or is not in the paper. --reference-numbers writes the person's
numbers for map --numbers --reference. HITS can be left out when only numbers
are compared.

Rows the tool marks negation_suspected ("We did not use CERQual") do not
count as found, as in the items file (a negation only is "no"). Use
--keep-negated to count them. The reported column is read without regard
to case or spaces ("Yes " is yes); other values are listed as warnings.

With --by COLUMN (and --groups CSV, a CSV with paper_id and that
column, such as the --papers of the map; ids linked as for the hits
files): Se and Sp of each item in each group, with Wilson intervals,
and the difference from the first group (Newcombe's interval), written
to --group-results. A difference of at least 0.10 whose interval leaves
out 0 is flagged: the map's corrected rates and differences.csv assume
the same Se and Sp in every group. A small sample can flag nothing and
still hide a difference; the intervals say how large one could be.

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

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.compare
    from ..errors import MethodTraceError
    from ..paths import items_for_output
    from ..ppi import wilson
    from ..judge import (STRICT, column_name, found_rows, found_with_supplements,  # noqa: F401
                         is_tool_item, judged_items, matches, modes, negated, number_items)
    from ..paper_values import NONE
    from .records import eligibility_item, tidy_numbers
else:                           # python annotation/compare.py
    sys.path.insert(0, str(HERE.parent / "src"))
    from errors import MethodTraceError  # noqa: E402
    from paths import items_for_output  # noqa: E402
    from ppi import wilson  # noqa: E402
    from judge import (STRICT, column_name, found_rows,  # noqa: E402,F401
                       found_with_supplements, is_tool_item, judged_items, matches, modes,
                       negated, number_items)
    from paper_values import NONE  # noqa: E402
    from records import eligibility_item, tidy_numbers  # noqa: E402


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


def record_rows(path):
    """(row number, record dict) of the Records sheet of a workbook, or of
    the CSV of `methodtrace annotate`."""
    if str(path).lower().endswith(".csv"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = csv.DictReader(f)
            if not {"paper_id", "item_id", "reported"} <= set(rows.fieldnames or []):
                raise MethodTraceError(f"{path}: no columns paper_id, item_id and reported: give the "
                                       "workbook or the file of methodtrace annotate")
            yield from enumerate(rows, 2)
        return
    from openpyxl import load_workbook      # not needed for a CSV
    ws = load_workbook(path, data_only=True)["Records"]
    header = [c.value for c in ws[1]]
    for n, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
        yield n, dict(zip(header, row))


def read_records(path, warnings=None):
    """{(paper id, item id): record dict} from record_rows. reported and
    use_basis are tidied (case, spaces); values that are not allowed are
    added to warnings and treated as empty."""
    out = {}
    for n, rec in record_rows(path):
        if not (rec.get("paper_id") and rec.get("item_id")):
            continue
        for key in ("reported", "use_basis", "settled_by"):
            if key == "settled_by" and key not in rec:      # the file of one person
                continue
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


def run_ids(papers_csv):
    """The paper ids of a batch run (its papers.csv)."""
    with open(papers_csv, encoding="utf-8-sig", newline="") as f:
        return {r.get("paper_id") for r in csv.DictReader(f)}


def hits_files(given):
    """The hits files named, and those of a folder that is named (hits/ of a
    batch run)."""
    out = []
    for path in map(Path, given):
        found = sorted(path.glob("*.csv")) if path.is_dir() else [path]
        if not found:
            raise SystemExit(f"{path}: a folder without hits files (.csv).")
        out += found
    return out


def read_hits(paths, paper_ids, run=()):
    """{paper id: [rows]}. Raises if a file cannot be linked to one paper,
    or if two files link to the same paper. A file of a paper of the batch
    run (run: its paper ids) that is not in the workbook is left out: the
    workbook has a sample of the run."""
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
        if not found and Path(path).stem in run:
            continue
        if len(found) != 1:
            raise SystemExit(f"Cannot link {path} to one paper in the workbook "
                             f"(found {found or 'none'}). Rename the file to the paper id, or "
                             "give the run's papers.csv with --papers if the workbook has only "
                             "some of its papers.")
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
    ids = {r["paper_id"] for r in rows}
    bad = {r["paper_id"] for r in rows if r["error"].strip()}
    # an exact id first: "sub-paper-1" unread does not make "paper-1" unread
    # when papers.csv has "paper-1" too (as in read_hits)
    return sorted(p for p in hits
                  if (p in bad if p in ids else any(b.endswith("-" + p) for b in bad)))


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


DIFF_FLAG = 0.10   # |difference in Se or Sp| flagged when the interval leaves out 0


def newcombe(k1, n1, k2, n2):
    """95% interval of p2 - p1 from the two Wilson intervals (Newcombe's
    hybrid score method)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p2 - p1
    return (d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2),
            d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2))


def read_groups(path, column, papers):
    """{workbook paper id: group} from column of the CSV at path, its ids
    linked as in read_hits (the same id, or, when no row has the same id,
    one ending with "-" + the workbook id). Papers with an empty value get
    "(empty)"."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"paper_id", column} <= set(rows[0]):
        raise SystemExit(f"{path} has no paper_id / {column} columns")
    values = {row["paper_id"].strip(): row[column].strip() or "(empty)" for row in rows}
    out = {}
    for p in papers:
        if p in values:
            out[p] = values[p]
            continue
        found = sorted(g for g in values if g.endswith("-" + p))
        if len({values[g] for g in found}) > 1:
            raise SystemExit(f"{path}: {', '.join(found)} all link to paper {p} with "
                             "different values; rename them to the paper id")
        if found:
            out[p] = values[found[0]]
    return out


def group_results(records, hits, items, groups, keep_negated=False, supplements=None):
    """Rows of Se and Sp per item, mode and group (groups: {paper id:
    group}), each group after the first with its difference from the
    first and a flag (see DIFF_FLAG). Groups are in sorted order; papers
    with no group are left out."""
    names = sorted({groups[p] for p in hits if p in groups})
    out = []
    for item in judged_items(items):
        for mode in modes(item):
            counts = {g: Counter() for g in names}
            for paper, rows in hits.items():
                rec = records.get((paper, item["id"]))
                gold = (rec or {}).get("reported")
                if gold not in ("yes", "no") or paper not in groups:
                    continue
                said_yes = gold == "yes"
                if mode == STRICT:
                    said_yes = said_yes and rec.get("use_basis") == "stated"
                found = bool(found_with_supplements(rows, supplements.get(paper) if supplements
                                                    else None, item, mode, keep_negated))
                counts[groups[paper]][("TP" if found else "FN") if said_yes
                                      else ("FP" if found else "TN")] += 1
            first = None
            for g in names:
                c = counts[g]
                row = dict(item_id=item["id"], mode=mode, group=g, n=sum(c.values()),
                           TP=c["TP"], FP=c["FP"], FN=c["FN"], TN=c["TN"])
                flags = []
                for name, k, n in (("se", c["TP"], c["TP"] + c["FN"]),
                                   ("sp", c["TN"], c["TN"] + c["FP"])):
                    row[name] = fmt(k / n) if n else "-"
                    row[name + "_ci"] = "{:.2f}-{:.2f}".format(*wilson(k, n)) if n else "-"
                    row[name + "_diff"] = row[name + "_diff_ci"] = ""
                    if first is not None:
                        k1, n1 = first[name]
                        if n and n1:
                            lo, hi = newcombe(k1, n1, k, n)
                            diff = k / n - k1 / n1
                            row[name + "_diff"] = f"{diff:+.2f}"
                            row[name + "_diff_ci"] = f"{lo:+.2f} to {hi:+.2f}"
                            if abs(diff) >= DIFF_FLAG and (lo > 0 or hi < 0):
                                flags.append(name)
                        else:
                            row[name + "_diff"] = "-"
                row["flag"] = " ".join(flags)
                if first is None:
                    first = dict(se=(c["TP"], c["TP"] + c["FN"]), sp=(c["TN"], c["TN"] + c["FP"]))
                out.append(row)
    return out


GROUP_COLUMNS = ["item_id", "mode", "group", "n", "TP", "FP", "FN", "TN", "se", "se_ci",
                 "se_diff", "se_diff_ci", "sp", "sp_ci", "sp_diff", "sp_diff_ci", "flag"]


def reference_table(records, items):
    """Rows of a paper x item table of reference values, with the same
    columns as the tool's paper_item_table.csv (ITEM, and ITEM_strict for
    tool items: reported with use_basis stated), and a column for each
    item without `match`, which the rules do not look for (it may be judged by
    another tool, docs/parsed_papers.md): 1 / 0, empty when the
    record is unclear, n/a or empty. For make_map --reference (the papers
    are a random sample of the mapped ones: PPI++) or --known (they are
    counted by their value, not corrected)."""
    papers = sorted({p for p, _ in records})
    judged = {i["id"] for i in judged_items(items)}
    items = [i for i in items if i["id"] in judged
             or not i.get("match") and i.get("status") != "retired" and i not in number_items(items)]
    rows = []
    for paper in papers:
        row = {"paper_id": paper}
        for item in items:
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


def reference_numbers(records, items):
    """Rows of paper_id and a column for each item that asks for a number,
    in the form of the tool's paper_values.csv: the number, NONE when the paper gives
    none, empty for unclear, n/a or no answer. A paper judged not eligible has NONE:
    its number is none of the study's, so map --numbers takes out what the tool finds in
    such papers."""
    numbers = [i["id"] for i in number_items(items) if i.get("status") != "retired"]
    eligible, rows = eligibility_item(items), []
    for paper in sorted({p for p, _ in records}):
        def said(item):
            return records.get((paper, item)) or {}
        out = eligible and said(eligible).get("reported") == "no"
        rows.append(dict(paper_id=paper, **{i: NONE if out or said(i).get("reported") == "no"
                                            else said(i).get("value") or "" for i in numbers}))
    return rows


def compare_numbers(records, items, values_path, warnings, name="the records"):
    """(texts, rows for --out) of the items that ask for a number, against the
    paper_values.csv of the batch run. Papers judged not eligible are left out.
    name: the file of the records, for messages."""
    if __package__:
        from ..make_map import link_reference, read_table
        from ..map_numbers import answers, in_short, number_errors
    else:
        from make_map import link_reference, read_table
        from map_numbers import answers, in_short, number_errors
    table = read_table(values_path)
    eligible = eligibility_item(items)
    asked = [i["id"] for i in number_items(items) if i.get("status") != "retired"]
    columns = [c for c in asked if c in table[0]]
    if set(asked) - set(columns):
        warnings.append(f"{values_path} has no column {', '.join(sorted(set(asked) - set(columns)))}: the id of an item that asks "
                        "for a number is the name of an entry with per_paper in the profile")
    rows = [r for r in reference_numbers(records, items)
            if (records.get((r["paper_id"], eligible)) or {}).get("reported") != "no"]
    if not columns or not rows:
        return [], []
    linked = link_reference(rows, [r["paper_id"] for r in table], name)
    tool, judged = answers({r["paper_id"]: r for r in table}, columns, values_path), answers(linked, columns, name)
    errors = number_errors(columns, tool, judged, Path(values_path).with_name("values.csv"))
    def note(r):
        return (records.get((linked[r["paper_id"]]["paper_id"], r["column"])) or {}).get("evidence_note") or ""
    return [t for t in (in_short(c, tool, judged, errors) for c in columns) if t], [
        dict(paper_id=r["paper_id"], item_id=r["column"], mode="number", kind=r["kind"], workbook_note=note(r),
             tool_rows=f"[{r['part']}] {r['sentence']}" if r["sentence"] else "", reference=r["reference"], tool=r["tool"])
        for r in errors]


def _hypergeom(n, ea, eb):
    """P(X = k) for k = 0 .. min(ea, eb): X errors on both items when ea
    of n papers have an error on A and eb are drawn for B at random."""
    total = math.comb(n, eb)
    return [math.comb(ea, k) * math.comb(n - ea, eb - k) / total
            for k in range(min(ea, eb) + 1)]


def _convolve(dist, h):
    """Distribution of the sum of two independent counts."""
    return [sum(dist[j] * h[k - j] for j in range(len(dist)) if 0 <= k - j < len(h))
            for k in range(len(dist) + len(h) - 1)]


def _two_sided(dist, observed):
    """Two-sided chance: the total of the outcomes no more likely than the
    one observed (as in Fisher's exact test)."""
    if observed >= len(dist):
        return 0.0
    cut = dist[observed] * (1 + 1e-7)
    return min(1.0, sum(q for q in dist if q <= cut))


def pair_errors(records, hits, items, keep_negated=False, supplements=None, strict=False):
    """Check of the assumption behind the corrected co-occurrence
    (src/make_map.py): are the tool's errors on two items independent
    given the true values? For each pair of judged items (lenient / all
    mode; with strict, tool items in strict mode as in map --strict: the
    tool's rows and the reference's yes both need use_basis stated),
    over the papers with a yes / no record for both, the papers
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
    papers between the "one only" cells and out of "both"). Pooled, the
    two directions can cancel; so the pair also gets the check that does
    not: tool_both, the papers the tool finds both items in, against
    tool_both_expected, its expectation when the tool's yes / no on A and
    on B are independent within each group (the tool's counts of each
    group fixed), with a two-sided chance (p_two_sided; the sum of four
    hypergeometric counts). Too many or too few both-found papers both
    bias the corrected co-occurrence."""
    supplements = supplements or {}
    errors, truth, tool = {}, {}, {}
    for item in judged_items(items):
        mode = modes(item)[-1] if strict else modes(item)[0]
        for paper, rows in hits.items():
            rec = records.get((paper, item["id"]))
            gold = (rec or {}).get("reported")
            if gold not in ("yes", "no"):
                continue
            if mode == STRICT and gold == "yes" and rec.get("use_basis") != "stated":
                gold = "no"
            found = bool(found_with_supplements(rows, supplements.get(paper), item, mode,
                                                keep_negated))
            errors.setdefault(item["id"], {})[paper] = found != (gold == "yes")
            tool.setdefault(item["id"], {})[paper] = found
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
            # the tool's "both found" count, the cell the corrected
            # co-occurrence starts from: observed against its expectation
            # with the tool's yes / no counts of each group fixed
            t_both = sum(tool[a][p] and tool[b][p] for p in papers)
            t_expected, t_dist = 0.0, [1.0]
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
                dist = _convolve(dist, h)
                fa = sum(tool[a][p] for p in g)
                fb = sum(tool[b][p] for p in g)
                t_expected += fa * fb / len(g)
                t_dist = _convolve(t_dist, _hypergeom(len(g), fa, fb))
            p_value = min(1.0, sum(dist[both:]))
            out.append(dict(item_a=a, item_b=b, mode="strict" if strict else "lenient_or_all",
                            papers=len(papers), errors_a=ea, errors_b=eb,
                            errors_both=both, expected_both=f"{expected:.2f}",
                            p_at_least=f"{p_value:.3f}", tool_both=t_both,
                            tool_both_expected=f"{t_expected:.2f}",
                            p_two_sided=f"{_two_sided(t_dist, t_both):.3f}",
                            by_reference="; ".join(groups)))
    return out


DISAGREEMENT_COLUMNS = ["paper_id", "item_id", "mode", "kind", "workbook_note", "tool_rows"]


def write_rows(path, rows, columns):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare a filled workbook with hits.csv files.")
    ap.add_argument("workbook", help="the filled workbook (.xlsx), or the CSV of methodtrace annotate")
    ap.add_argument("hits", nargs="*", help="the hits/ folder of the batch run, or hits files; none when only numbers are compared (--values)")
    ap.add_argument("--items",
                    help="items file: a YAML file or a bundled name, e.g. items_transparency "
                         "(default: the one the batch recorded in --papers, else "
                         "items_transparency)")
    ap.add_argument("--out", help="write the disagreements (FP and FN) to this CSV")
    ap.add_argument("--reference-table",
                    help="write the reference values as a paper x item table (1 / 0), for "
                         "map --reference")
    ap.add_argument("--values",
                    help="paper_values.csv of the batch run, for items that ask for a number")
    ap.add_argument("--reference-numbers",
                    help="write the numbers of the person as a paper x number table, for "
                         "map --numbers --reference")
    ap.add_argument("--results",
                    help="write the results table (recall, precision per item) to this CSV, "
                         "for batch / map --accuracy")
    ap.add_argument("--pair-errors",
                    help="write, for each pair of items, how often the tool erred on both "
                         "(check of the independence assumed by the corrected co-occurrence)")
    ap.add_argument("--strict", action="store_true",
                    help="with --pair-errors: tool items in strict mode (use stated in the "
                         "sentence), the columns map --strict corrects")
    ap.add_argument("--papers",
                    help="papers.csv of the batch run: papers it could not read (error "
                         "column) are left out, as in the map; hits files of its papers "
                         "that are not in the workbook (a sample) are left out too")
    ap.add_argument("--keep-negated", action="store_true",
                    help="count rows marked negation_suspected as found")
    ap.add_argument("--supplement-hits",
                    help="the batch's supplement_hits/ folder (batch --supplements): for items "
                         "with supplements: true, a checklist or flow diagram given as a "
                         "file counts as found")
    ap.add_argument("--by",
                    help="Se and Sp of each item in each group of this column (of --groups), "
                         "with the difference from the first group (see --group-results)")
    ap.add_argument("--groups",
                    help="CSV with paper_id and the --by column (e.g. the map's --papers)")
    ap.add_argument("--group-results",
                    help="write the Se and Sp per group (--by) to this CSV")
    ap.add_argument("--allow-unsettled", action="store_true",
                    help="write --reference-table, --reference-numbers, --results, --pair-errors and --group-results also "
                         "when answers of the people are not settled yet; these are left out, and they are the papers on "
                         "which the people disagree")
    args = ap.parse_args(argv)
    if bool(args.by) != bool(args.groups) or bool(args.by) != bool(args.group_results):
        ap.error("--by, --groups and --group-results go together")
    if args.strict and not args.pair_errors:
        ap.error("--strict goes with --pair-errors")

    try:
        args.items = items_for_output(args.items, args.papers,
                                      HERE / "items_transparency.yaml")[0]
    except MethodTraceError as e:
        sys.exit(str(e))
    items = yaml.safe_load(Path(args.items).read_text(encoding="utf-8"))["items"]
    warnings = []
    try:
        records = read_records(args.workbook, warnings)
    except MethodTraceError as e:
        sys.exit(str(e))
    try:
        numbers = number_items(items)
    except ValueError as e:
        ap.error(f"{args.items}: {e}")
    if (args.values or args.reference_numbers) and not numbers:
        ap.error(f"{args.items} has no item that asks for a number (kind: number): --values and --reference-numbers are for these")
    yes_no = [o for o in ("reference_table", "results", "pair_errors", "by", "supplement_hits") if getattr(args, o)]
    if not args.hits and not (args.values or args.reference_numbers):
        ap.error("give the hits files of the batch run, or --values for items that ask for a number")
    if not args.hits and yes_no:
        ap.error(f"--{yes_no[0].replace('_', '-')} needs the hits files")
    args.hits = hits_files(args.hits)
    warnings += tidy_numbers(records, items)
    warnings += missing_use_basis(records, items)
    papers = sorted({p for p, _ in records})
    # final answers of several people (agree.py) that are not settled yet
    eligible = eligibility_item(items)
    left = [p for (p, i), r in records.items() if r.get("settled_by") == "discussion" and not r["reported"]
            and (i == eligible or (records.get((p, eligible)) or {}).get("reported") != "no")]
    if left:
        unsettled = f"{len(left)} answers in {len(set(left))} papers are not settled yet"
        if not args.allow_unsettled and any(getattr(args, o) for o in (
                "reference_table", "reference_numbers", "results", "pair_errors", "group_results")):
            raise SystemExit(f"{unsettled}. A reference without them, or the errors of the tool counted without them, are of the "
                             f"papers on which the people agree, and the rates corrected with them are off. Settle them (methodtrace annotate {args.workbook}), or give "
                             "--allow-unsettled. Nothing was written.")
        warnings.append(f"{unsettled} (left out): methodtrace annotate {args.workbook}")
    texts, wrong = [], []
    if args.values:
        try:
            texts, wrong = compare_numbers(records, items, args.values, warnings, args.workbook)
        except MethodTraceError as e:
            sys.exit(str(e))
    if args.reference_numbers:
        write_rows(args.reference_numbers, reference_numbers(records, items), ["paper_id"] + [
            i["id"] for i in numbers if i.get("status") != "retired"])
    if not args.hits:
        for line in warnings:
            print("Warning: " + line, file=sys.stderr)
        print("\n".join(texts))
        if args.out:
            write_rows(args.out, wrong, DISAGREEMENT_COLUMNS + ["reference", "tool"])
        return
    run = run_ids(args.papers) if args.papers else ()
    hits = read_hits(args.hits, papers, run)
    if not hits:
        raise SystemExit("None of the hits files is of a paper in the workbook.")
    unread = unreadable(args.papers, hits) if args.papers else []
    for p in unread:
        del hits[p]
    missing = [p for p in papers if p not in hits and p not in unread]
    supplements = {}
    if args.supplement_hits:
        folder = Path(args.supplement_hits)
        if not folder.is_dir():
            raise SystemExit(f"Supplement hits folder not found: {folder}")
        supplements = read_hits(sorted(folder.glob("*.csv")), papers, run)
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
    for text in texts:
        print(text + ".")
    print("Performance on these papers only. Use papers that were not used for "
          "tuning when you report recall and precision.")
    if args.pair_errors:
        pairs = pair_errors(records, hits, items, args.keep_negated, supplements, args.strict)
        Path(args.pair_errors).parent.mkdir(parents=True, exist_ok=True)
        with open(args.pair_errors, "w", encoding="utf-8-sig", newline="") as f:
            pw = csv.DictWriter(f, fieldnames=["item_a", "item_b", "mode", "papers", "errors_a",
                                               "errors_b", "errors_both", "expected_both",
                                               "p_at_least", "tool_both", "tool_both_expected",
                                               "p_two_sided", "by_reference"])
            pw.writeheader()
            pw.writerows(pairs)
        observed = sum(r["errors_both"] for r in pairs)
        expected = sum(float(r["expected_both"]) for r in pairs)
        print(f"Errors on both items of a pair: {observed} (expected if independent: "
              f"{expected:.1f}; pairs with p < 0.05: "
              f"{sum(float(r['p_at_least']) < 0.05 for r in pairs)} of {len(pairs)}). Pairs "
              f"whose both-found count is far from independence (two-sided p < 0.05): "
              f"{sum(float(r['p_two_sided']) < 0.05 for r in pairs)}.")
    if args.by:
        groups = read_groups(args.groups, args.by, list(hits))
        grouped = group_results(records, hits, items, groups, args.keep_negated, supplements)
        Path(args.group_results).parent.mkdir(parents=True, exist_ok=True)
        with open(args.group_results, "w", encoding="utf-8-sig", newline="") as f:
            gw = csv.DictWriter(f, fieldnames=GROUP_COLUMNS)
            gw.writeheader()
            gw.writerows(grouped)
        flagged = sorted({(r["item_id"], r["mode"]) for r in grouped if r["flag"]})
        print(f"Se / Sp by {args.by}: {len({r['group'] for r in grouped})} groups; papers "
              f"with no group (left out): {sum(p not in groups for p in hits)}; items with a "
              f"difference of {DIFF_FLAG:.2f} or more whose interval leaves out 0: "
              f"{', '.join(f'{i} ({m})' for i, m in flagged) or 'none'}.")
    if args.out:
        write_rows(args.out, disagreements + wrong, DISAGREEMENT_COLUMNS + (["reference", "tool"] if numbers else []))


if __name__ == "__main__":
    main()
