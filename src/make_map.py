"""Make the map of reporting from a paper x item table: a CSV with
paper_id and one column per item.

Usage:
    python src/make_map.py TABLE.csv --out MAP_FOLDER
        [--papers PAPERS.csv [--id-column NAME]] [--by COLUMN ...]
        [--items ITEMS.yaml] [--cooccurrence-by COLUMN ...] [--strict]
        [--reference REFERENCE.csv [--strata COLUMN] [--cluster COLUMN]
         [--eligible COLUMN]
         [--dsl [--sample-prob P | --sample-prob-column NAME]]]
        [--accuracy RESULTS.csv [--known KNOWN.csv] [--seed N] [--draws N]]
    python src/make_map.py VALUES.csv --out MAP_FOLDER --numbers [--reference ... [--cluster COLUMN]]
        [--papers ...] [--by COLUMN ...] [--strata COLUMN]
        (means of numbers such as I2 instead of rates: map_numbers.py)

TABLE.csv is any CSV with a column paper_id and one column per item, with
1 (the paper reports the item) or 0 for each paper: the
paper_item_table.csv of a batch run (`methodtrace batch`), or the answers
of another tool, an LLM for example. Empty cells (papers without an
answer; NA and nan count as empty) are left out of that item's counts. A
column may also hold scores from 0 to 1, such as an LLM's probability of
"yes" or the share of "yes" in several runs. Scores are used by --reference
(PPI++, and DSL with --dsl) only: a mean of scores is not a share of
papers, so the files of raw counts (rates.csv, cooccurrence.csv) and
--accuracy have no numbers for them. A column without any number from 0 to
1 (a title, a year) is not an item; it can still be a group (--by).

Every run gives the raw rates. The rates corrected for the tool's error
need papers judged by a person:

- --reference (the usual way): a person's values (1 / 0; a CSV with
  paper_id and the same item columns, for example from annotation/compare.py
  --reference-table) for a random sample of the papers in TABLE.csv.
  rates_ppi.csv gives each item's rate by
  prediction-powered inference (PPI++, src/ppi.py): the tool's values on
  the papers nobody judged, corrected by the difference between
  reference and tool on the judged papers.
- --accuracy (optional): the result of annotation/compare.py on an
  evaluation sample (item_id, mode, TP, FP, FN, TN). Each item's
  sensitivity (Se) and specificity (Sp) there correct its raw rate
  (Rogan-Gladen). For a map without a judged random sample.

--items is the items file (default: annotation/items_transparency.yaml);
items with person_decides: true are named in the notes.

--papers is a CSV with paper_id and other columns (year, field, journal,
period ...). --by COLUMN gives rates for each value of that column. A
column of the table itself can be used too, e.g. --by other_braun_clarke
(rates in papers that cite Braun & Clarke or not).

Output (in MAP_FOLDER):

- paper_flow.csv: how many papers there are at each step, from the table
  to the judged ones (run_record.py).
- map_run.json: the options of the command, the versions and the SHA-256
  of the input files (run_record.py).
- rates.csv: for each item (and group): papers, papers where the tool
  found the item, the raw rate with a Wilson 95% interval, and with
  --accuracy the rate corrected for the measured error (Rogan-Gladen:
  (raw + Sp - 1) / (Se + Sp - 1), kept within 0 to 1), with a 95%
  interval that includes the uncertainty of Se and Sp (Monte Carlo: raw
  rate, Se and Sp drawn from Jeffreys beta distributions, fixed seed, so
  the numbers repeat). An item whose Se or Sp was not measured, or with
  Se + Sp not above 1, gets no corrected rate (the note says so).
- rates_ppi.csv (with --reference): the PPI++ rate of each item (and
  group); see below. rates_ppi.svg is its figure, and with --by
  rates_ppi_by_COLUMN.svg and differences_ppi_by_COLUMN.svg
  (rates_svg.py).
- differences_ppi.csv (with --reference and --by): each group's PPI++
  rate minus that of the first group, with a 95% interval. Each group is
  corrected by its own judged papers, so the tool's error may differ
  between the groups.
- With --eligible COLUMN (and --reference), rates_ppi.csv and
  differences_ppi.csv are about the eligible papers only: COLUMN of the
  reference says which of the judged papers are eligible. If the table or
  --papers has the same column for all papers (1: a filter kept the
  paper, 0: it left it out), screening.csv says how many eligible papers
  the filter kept and missed, and the raw counts are of the papers it
  kept. There are no co-occurrence files by PPI++ then.
- cooccurrence.csv: for each pair of items, how many papers report both,
  one, or neither, with the share of papers reporting both, the share of
  papers with item A that also report item B (and the reverse), Jaccard
  and phi. These are counts of what the tool found, not corrected.
- cooccurrence.svg: heat map of the share of papers in which the tool
  found both items (hover a cell for the counts).
- item_accuracy.csv: each item's Se, Sp and PPV with Wilson 95%
  intervals and the reference counts (only with --accuracy), and
  whether it is marked person_decides.
- With --accuracy, for pairs of items that can both be corrected: the
  corrected co-occurrence in cooccurrence.csv (with Monte Carlo
  intervals) and cooccurrence_corrected.svg.
- differences.csv (with --accuracy and --by): each group's Rogan-Gladen
  rate minus that of the first group, with a 95% interval from draws in
  which both groups share Se and Sp: the error common to the groups
  cancels in part, so overlapping rate intervals do not mean "no
  change".
- cooccurrence_phi.svg (and cooccurrence_phi_corrected.svg with
  --accuracy): phi on a diverging scale (blue = together more often than
  if independent, red = less). The share of both follows each item's own
  rate; phi shows the association.
- cooccurrence_by.csv (--cooccurrence-by COLUMN): the co-occurrence
  within each group. A batch papers.csv given as --papers adds the
  column methods_length (thirds of the Methods word count): longer
  Methods report more of everything, so check that an association holds
  within the length groups.
- cooccurrence_ppi.csv (with --reference; cooccurrence_by_ppi.csv with
  --cooccurrence-by): for each pair of items the PPI++ share of papers
  with both, the conditional shares and phi, with 95% intervals
  (ppi.ppi_pair). Unlike the correction with --accuracy it does not
  assume that the tool's errors on the two items are independent.
  cooccurrence_ppi.svg and cooccurrence_phi_ppi.svg are its heat maps.
- --by ITEM (an item of the table as the group) corrects only the rated
  item, not the grouping item. Use the conditional shares of
  cooccurrence_ppi.csv (b_given_a, a_given_b), or with --accuracy
  corrected_b_given_a / corrected_a_given_b of cooccurrence.csv, instead.
- The ppv column of rates.csv is the evaluation sample's PPV, repeated
  in every group; it is not the group's own PPV (PPV changes with the
  rate).

--known (with --accuracy) is a paper x item table of known values, of the
same form as --reference. Papers in it are counted by their value and
only the other papers are corrected, weighted by their numbers. Use it
when the map contains papers the tool was tuned on: correcting them with
the Se of new papers would push their rates up. Never give such papers
as --reference: the tool agrees with them too well.

The PPI++ rate (rates_ppi.csv) needs no Se / Sp from another sample and
holds however good or bad the tool is on the item, but the judged papers
must be a random sample of the papers in the table (not tuning papers,
not chosen by hand). Groups with fewer than ppi.MIN_LABELLED judged
papers get no PPI rate. The judged papers' own rate is given next to it
(sample_rate, with its Wilson interval; see ppi_stratified for strata),
with gain: about how many times more judged papers that rate would need
for the same width (below 1: its interval is the narrower one).
--strata COLUMN: the judged papers were drawn within the groups of this
column (of --papers or of the table) with different shares; each group
is estimated on its own and weighted by its size (no rate if a group has
fewer than ppi.MIN_LABELLED judged papers). Without it a simple random
sample is assumed. Unread papers are left out, and judged papers whose
reference is unclear or n/a count as not judged (judged_no_value).

Which estimate: the raw rate to explore; PPI++ (--reference) when a
random sample of the mapped papers is judged; Rogan-Gladen (--accuracy)
when it is not, and Se / Sp come from a separate evaluation sample; DSL
for regressions on a judged sample (see docs/rates.md).

--cluster COLUMN (e.g. journal): papers with the same value in this column
resemble each other. rates_ppi.csv and differences_ppi.csv get a second
estimate by Cluster-Robust PPI++ (ppi.ppi_cluster; the cluster_ columns),
for statements about the broader literature: its interval also covers
which clusters happen to be in the table. For the rate among the mapped
papers themselves, the ppi_ columns are enough. It needs many clusters
(see ppi.MIN_CLUSTERS and MIN_RARE; the note says when there are few,
or few with the rarer value). A paper with an empty value is a cluster of its own. The
co-occurrence files and screening.csv do not use it.

--dsl (with --reference): dsl_input.csv, one row per paper with the
reference value of each item (empty where nobody judged it or the
reference is unclear / n/a), ITEM_labelled, the tool's value
(ITEM_pred; 1 / 0 or a score), labelled, sample_prob and the --papers columns, for the
papers the batch could read: the
input for design-based supervised learning (the `dsl` R package of Egami
et al.) to fit regressions (rate by year, journal ...) that stay valid
with the tool's errors. sample_prob is each paper's probability of being
judged: --sample-prob P for all, --sample-prob-column NAME of --papers,
the judged share of each --strata group, or else the judged share (a
simple random sample).

Assumptions to state when Rogan-Gladen rates are reported: Se and Sp
measured on the evaluation sample hold for the papers mapped, and are the
same in every group (non-differential error). Tool items use the lenient
columns unless --strict is given (then ITEM_strict, with the strict
accuracy).
"""
import argparse
import csv
import random
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__:                 # installed (pipx / pip): methodtrace.make_map
    from .about import same_note_of
    from .errors import MethodTraceError, reported
    from .accuracy import (ACCURACY_COLUMNS, base_item, combined, combined_interval,
                           corrected_pair, corrected_pair_interval, fmt, item_accuracy,
                           known_draw, load_accuracy, measures, not_corrected, pair_measures,
                           read_csv, wilson)
    from .map_svg import heatmap_svg
    from .ppi import (MIN_CLUSTERS, MIN_LABELLED, MIN_RARE, dsl_rows, ppi_among, ppi_cluster, ppi_cluster_among,
                      ppi_cluster_difference, ppi_difference, ppi_mean, ppi_pair, ppi_stratified,
                      screening, split_among, split_clusters, split_pairs, split_values, tool_value, uneven)
    from .paths import DEFAULT_ITEMS as _ITEMS, items_for_output
    from .rates_svg import rate_figures
    from .run_record import FLOW_COLUMNS, paper_flow, tee_errors, write_record
else:                           # run as a script: python src/make_map.py
    sys.path.insert(0, str(HERE))
    from about import same_note_of  # noqa: E402
    from errors import MethodTraceError, reported  # noqa: E402
    from accuracy import (ACCURACY_COLUMNS, base_item, combined,  # noqa: E402
                          combined_interval, corrected_pair, corrected_pair_interval, fmt,
                          item_accuracy, known_draw, load_accuracy, measures, not_corrected,
                          pair_measures, read_csv, wilson)
    from map_svg import heatmap_svg  # noqa: E402
    from ppi import (MIN_CLUSTERS, MIN_LABELLED, MIN_RARE, dsl_rows, ppi_among,  # noqa: E402
                     ppi_cluster, ppi_cluster_among, ppi_cluster_difference, ppi_difference, ppi_mean,
                     ppi_pair, ppi_stratified, screening, split_among, split_clusters, split_pairs,
                     split_values, tool_value, uneven)
    from paths import DEFAULT_ITEMS as _ITEMS, items_for_output  # noqa: E402
    from rates_svg import rate_figures  # noqa: E402
    from run_record import FLOW_COLUMNS, paper_flow, tee_errors, write_record  # noqa: E402
# None if no items file is there (person_decides items then unknown)
DEFAULT_ITEMS = _ITEMS if _ITEMS.exists() else None


def _items_of(given, table):
    """--items: the file given, else the one the batch run recorded in the
    papers.csv next to the table, else DEFAULT_ITEMS (None if missing)."""
    if given or DEFAULT_ITEMS is not None:
        return items_for_output(given, Path(table).parent / "papers.csv", DEFAULT_ITEMS)[0]
    recorded = items_for_output(None, Path(table).parent / "papers.csv", Path(""))
    return recorded[0] if recorded[1] == "recorded" else None


def person_items(items_path):
    """Ids of the items marked person_decides in the items file."""
    if not items_path:
        return set()
    import yaml
    with open(items_path, encoding="utf-8") as f:
        items = (yaml.safe_load(f) or {}).get("items") or []
    return {i["id"] for i in items if i.get("person_decides")}


def eligibility_item(items_path):
    """The id of the item marked eligibility in the items file, or None."""
    if not items_path:
        return None
    import yaml
    with open(items_path, encoding="utf-8") as f:
        items = (yaml.safe_load(f) or {}).get("items") or []
    return next((i["id"] for i in items if i.get("eligibility")), None)


def group_counts(pids, rows_by_id, column, known):
    """(positives among the papers with a known value, those papers, tool
    positives, papers with only the tool's value) for one column in one
    group, over the papers the tool could read (a paper the batch could
    not read is left out, as in the raw rate, PPI and DSL)."""
    values = [known[p][column] for p in pids
              if rows_by_id[p][column] in ("0", "1")
              and known.get(p, {}).get(column) in ("0", "1")]
    tool = [rows_by_id[p][column] for p in pids
            if rows_by_id[p][column] in ("0", "1")
            and known.get(p, {}).get(column) not in ("0", "1")]
    return values.count("1"), len(values), tool.count("1"), len(tool)


RATE_COLUMNS = ["column", "item_id", "mode", "group_by", "group", "papers", "found", "raw_rate",
                "raw_ci_low", "raw_ci_high", "se", "sp", "ppv", "ref_positives",
                "ref_negatives", "known_papers", "corrected_rate", "corrected_ci_low",
                "corrected_ci_high", "note"]
DIFFERENCE_COLUMNS = ["column", "item_id", "group_by", "group", "compared_with", "rate",
                      "rate_compared_with", "difference", "ci_low", "ci_high", "note"]
PPI_COLUMNS = ["column", "item_id", "mode", "group_by", "group", "judged", "tool_only",
               "judged_no_value", "judged_eligible", "eligible_share", "strata", "ppi_rate", "ppi_ci_low", "ppi_ci_high", "lambda", "sample_rate",
               "sample_ci_low", "sample_ci_high", "gain", "clusters", "clusters_effective",
               "cluster_rate", "cluster_ci_low", "cluster_ci_high", "cluster_lambda", "note"]
SCREENING_COLUMNS = ["measure", "value", "ci_low", "ci_high", "judged", "papers", "note"]
PPI_DIFFERENCE_COLUMNS = DIFFERENCE_COLUMNS[:-1] + [
    "cluster_difference", "cluster_ci_low", "cluster_ci_high", "note"]
PAIR_COLUMNS = ["item_a", "item_b", "papers", "both", "a_only", "b_only", "neither",
                "share_both", "b_given_a", "a_given_b", "jaccard", "phi",
                "corrected_share_both", "corrected_share_both_ci_low",
                "corrected_share_both_ci_high", "corrected_b_given_a", "corrected_a_given_b",
                "corrected_phi", "corrected_phi_ci_low", "corrected_phi_ci_high", "note"]
PAIR_MEASURES = ["share_both", "b_given_a", "a_given_b", "phi"]
PAIR_PPI_COLUMNS = (["item_a", "item_b", "judged", "tool_only", "strata"]
                    + [m + end for m in PAIR_MEASURES for end in ("", "_ci_low", "_ci_high")]
                    + ["note"])
# known values change the rates, not the co-occurrence
KNOWN_NOTE = ("papers in --known are corrected like the others here (co-occurrence does not "
              "use the known values)")
PERSON_NOTE = "person_decides in the items file"
SCORES_NOTE = "scores, not 1 / 0"
# cells without a value: empty, or as R and pandas may write a missing one
MISSING = {"", "na", "nan"}
# a person's record without a yes / no
NO_JUDGEMENT = MISSING | {"n/a", "unclear"}


def _plain(cell, scores, missing):
    """A cell as "1", "0", a score (its text; only with scores) or ""
    (missing); None for anything else. 1.0 and 0.0, which pandas writes
    for a 1 / 0 column with empty cells, are 1 and 0."""
    text = (cell or "").strip()     # None: a row with fewer cells than the header
    if text.lower() in missing:
        return ""
    x = tool_value(text)
    if x is not None and x in (0, 1):
        return "1" if x else "0"
    return text if scores and x is not None else None


def plain_table(table, path, grouping=()):
    """Bring the cells of the mapped table to "1", "0", a score or "" (in
    place) and return (columns that are not items, item columns with
    scores). Not items: a column without any number from 0 to 1 (a title),
    and one named in grouping (--by ...) with any other value (a year, a
    wave 1, 2, 3); their cells stay as they are. Any other value in an
    item column stops, since its papers would be left out unseen."""
    for r in table:
        if None in r:
            raise MethodTraceError(f"{path}: the row of paper {r['paper_id']} has more cells than "
                                   "the header (a comma in a text without quotes?)")
    others, scored = [], []
    for c in [c for c in table[0] if c not in ("paper_id", None)]:
        cells = [_plain(r[c], True, MISSING) for r in table]
        bad = [k for k, x in enumerate(cells) if x is None]
        if bad and (c in grouping or not any(cells)):
            others.append(c)
            continue
        if bad:
            r = table[bad[0]]
            raise MethodTraceError(
                f"{path}: column {c}, paper {r['paper_id']}: {r[c]!r} is not a number from 0 to "
                f"1 ({len(bad)} such cells). Give 1, 0, a score between them, or leave the cell "
                "empty; take the column out if it is not an item")
        for r, x in zip(table, cells):
            r[c] = x
        if any(x not in ("", "0", "1") for x in cells):
            scored.append(c)
    return others, scored


def plain_reference(rows, columns, path):
    """The same for a --reference or --known file: "1", "0" or "" in the
    item columns. A score, or any other word than unclear and n/a, stops."""
    if not any(c in rows[0] for c in columns):
        raise MethodTraceError(f"{path}: none of its columns is an item of the table "
                               f"({', '.join(columns[:5])}{' ...' if len(columns) > 5 else ''})")
    for c in [c for c in columns if c in rows[0]]:
        for r in rows:
            x = _plain(r[c], False, NO_JUDGEMENT)
            if x is None:
                raise MethodTraceError(f"{path}: column {c}, paper {r['paper_id']}: {r[c]!r}. A "
                                       "reference value is 1, 0, or unclear, n/a or empty")
            r[c] = x


def compared_groups(groups):
    """[(--by column, [(value, paper ids)])] of the columns with at least
    two groups; each group is compared with the first."""
    by_column = OrderedDict()
    for (by, value), pids in groups.items():
        if by != "all":
            by_column.setdefault(by, []).append((value, pids))
    return [(by, values) for by, values in by_column.items() if len(values) > 1]


def differences(table, columns, groups, accuracy, known=None, seed=2010, draws=4000):
    """differences.csv: for each --by column and each item whose rate can
    be corrected (Rogan-Gladen, see not_corrected): the corrected rate of each group minus that of the first group, with a
    95% interval from draws in which both groups share the same Se and
    Sp (errors common to the groups cancel out in the difference, so the
    interval is narrower than the two rates' intervals suggest). Assumes
    Se and Sp are the same in every group (non-differential error)."""
    rows_by_id = {r["paper_id"]: r for r in table}
    known = known or {}
    out = []
    for by, values in compared_groups(groups):
        for column in columns:
            acc = accuracy.get(column)
            if not_corrected(acc):
                continue
            m = measures(acc)
            se, sp = m["se"], m["sp"]
            counts = [group_counts(pids, rows_by_id, column, known) for _, pids in values]
            point = [combined(k, nk, f / n if n else 0.0, n, se, sp)
                     for k, nk, f, n in counts]
            rng = random.Random(f"{seed}:difference:{column}:{by}")
            sampled = [[] for _ in values]
            dropped = [0 for _ in values]
            for _ in range(draws):
                se_d = rng.betavariate(acc["TP"] + 0.5, acc["FN"] + 0.5)
                sp_d = rng.betavariate(acc["TN"] + 0.5, acc["FP"] + 0.5)
                raw_d = [rng.betavariate(f + 0.5, n - f + 0.5) if n else 0.0
                         for k, nk, f, n in counts]
                rates_d = [combined(nk * known_draw(rng, k, nk), nk, r, n, se_d, sp_d)
                           for (k, nk, f, n), r in zip(counts, raw_d)]
                for g, r in enumerate(rates_d):
                    if r is not None and rates_d[0] is not None:
                        sampled[g].append(r - rates_d[0])
                    else:
                        dropped[g] += 1
            base_value = values[0][0]
            for g in range(1, len(values)):
                # a group (or the first) with no paper read has no rate:
                # say so, not that its draws had Se + Sp <= 1
                empty = [values[k][0] for k in (0, g) if not counts[k][1] + counts[k][3]]
                diffs = sorted(sampled[g])
                pick = (lambda q, d=diffs: d[min(len(d) - 1, int(q * len(d)))]) if diffs else None
                diff = (point[g] - point[0]) if point[g] is not None and point[0] is not None \
                    else None
                out.append(dict(column=column, item_id=base_item(column), group_by=by,
                                group=values[g][0], compared_with=base_value,
                                rate=fmt(point[g]), rate_compared_with=fmt(point[0]),
                                difference=fmt(diff),
                                ci_low=fmt(pick(0.025)) if pick else "",
                                ci_high=fmt(pick(0.975)) if pick else "",
                                note="; ".join(
                                    ["same Se and Sp drawn for both groups; assumes they "
                                     "are the same in every group"]
                                    + ([f"no papers read in group {', '.join(empty)}"]
                                       if empty else
                                       [f"{dropped[g]} of {draws} draws had Se + Sp <= 1"]
                                       if dropped[g] else []))))
    return out


def item_columns(table, strict=False):
    """The table columns to map: tool items lenient (ITEM) or strict
    (ITEM_strict), never both."""
    names = [c for c in table[0] if c != "paper_id"] if table else []
    strict_of = {c[:-len("_strict")] for c in names if c.endswith("_strict")}
    out = []
    for c in names:
        if c.endswith("_strict"):
            if strict:
                out.append(c)
        elif not (strict and c in strict_of):
            out.append(c)
    return out


LENGTH_COLUMN = "methods_length"


def add_length_groups(meta):
    """If the papers file has methods_words (batch.py papers.csv), add
    methods_length: "1 short", "2 medium", "3 long" by thirds of the
    papers (ties go to the lower third). Longer Methods report more of
    everything, so two unrelated items look reported together; compare
    co-occurrence within these groups (--cooccurrence-by
    methods_length). Papers that could not be read (error) or have no
    Methods part (0 words, or methods_found "no") are left out of the
    thirds and get "0 no methods" or "" (not read)."""
    def usable(r):
        w = str(r.get("methods_words", ""))
        return (w.isdigit() and int(w) > 0 and not str(r.get("error", "")).strip()
                and r.get("methods_found", "yes") != "no")
    words = sorted(int(r["methods_words"]) for r in meta.values() if usable(r))
    if not words:
        return
    low, high = words[(len(words) - 1) // 3], words[(2 * len(words) - 1) // 3]
    for r in meta.values():
        w = str(r.get("methods_words", ""))
        if str(r.get("error", "")).strip() or not w.isdigit():
            r[LENGTH_COLUMN] = ""
        elif not usable(r):
            r[LENGTH_COLUMN] = "0 no methods"
        else:
            r[LENGTH_COLUMN] = ("1 short" if int(w) <= low
                                else "2 medium" if int(w) <= high else "3 long")


def groups_of(table, meta, by):
    """OrderedDict {(by, value): [paper ids]}; "all" first."""
    out = OrderedDict([(("all", "all"), [r["paper_id"] for r in table])])
    rows = {r["paper_id"]: r for r in table}
    meta_columns = set(next(iter(meta.values()))) if meta else set()
    for column in by:
        in_meta = column in meta_columns
        if not in_meta and column not in table[0]:
            raise MethodTraceError(f"--by {column}: not a column of --papers or of the table")
        values = {}
        for pid in rows:
            if in_meta:
                value = meta[pid].get(column) if pid in meta else "(not in the papers file)"
            else:
                value = rows[pid][column]
            # None: a row with fewer cells than the header
            values.setdefault(value or "(empty)", []).append(pid)
        for value in sorted(values, key=_sort_key):
            out[(column, value)] = values[value]
    return out


def _no_repeated_ids(ids, path, column):
    """A paper listed twice would be counted once, with one of its rows
    chosen silently: refused."""
    seen, repeated = set(), []
    for pid in ids:
        if pid in seen and pid not in repeated:
            repeated.append(pid)
        seen.add(pid)
    if repeated:
        raise MethodTraceError(f"{path}: {column} listed more than once: "
                               f"{', '.join(map(str, repeated[:5]))}"
                               f"{' ...' if len(repeated) > 5 else ''}")


def _sort_key(value):
    try:
        number = float(value)
    except ValueError:
        return (1, 0.0, value)
    # "nan" sorts as text: a NaN key would leave the order undefined
    return (0, number, "") if number == number else (1, 0.0, value)


def rates(table, columns, groups, accuracy, seed=2010, draws=4000, person=frozenset(),
          known=None, scored=frozenset()):
    """rates.csv rows: the raw rate of each column in each group, and with
    accuracy the Rogan-Gladen rate (papers in known counted by their
    known value). Both need 1 / 0 values: a column in scored has only its
    number of papers."""
    rows_by_id = {r["paper_id"]: r for r in table}
    known = known or {}
    out = []
    for (by, value), pids in groups.items():
        for column in columns:
            if column in scored:
                notes = [f"{SCORES_NOTE}: no raw rate; see rates_ppi.csv (--reference)"]
                out.append(dict({c: "" for c in RATE_COLUMNS}, column=column,
                                item_id=base_item(column), mode=_mode(column), group_by=by,
                                group=value,
                                papers=sum(rows_by_id[p][column] != "" for p in pids),
                                note="; ".join(notes + ([PERSON_NOTE] if base_item(column)
                                                        in person else []))))
                continue
            cells = [rows_by_id[p][column] for p in pids if rows_by_id[p][column] in ("0", "1")]
            n, found = len(cells), cells.count("1")
            raw = found / n if n else None
            low, high = wilson(found, n)
            acc = accuracy.get(column) if accuracy else None
            m = measures(acc)
            row = dict(column=column, item_id=base_item(column), mode=_mode(column),
                       group_by=by, group=value, papers=n, found=found, raw_rate=fmt(raw),
                       raw_ci_low=fmt(low), raw_ci_high=fmt(high), se=fmt(m["se"]), sp=fmt(m["sp"]),
                       ppv=fmt(m["ppv"]), ref_positives=m["positives"],
                       ref_negatives=m["negatives"], known_papers="",
                       corrected_rate="", corrected_ci_low="", corrected_ci_high="", note="")
            counts = group_counts(pids, rows_by_id, column, known)
            if known:
                row["known_papers"] = counts[1]
            notes = []
            if not accuracy:
                notes.append("raw rate only")
            elif not_corrected(acc):
                notes.append(f"{not_corrected(acc)}: raw rate only")
            elif not counts[1] + counts[3]:
                notes.append("no paper with a value in this group")
            else:
                rng = random.Random(f"{seed}:{column}:{by}:{value}")
                c_low, c_high, dropped = combined_interval(counts, acc, rng, draws)
                k, nk, f, nu = counts
                row.update(corrected_rate=fmt(combined(k, nk, f / nu if nu else 0.0, nu,
                                                       m["se"], m["sp"])),
                           corrected_ci_low=fmt(c_low), corrected_ci_high=fmt(c_high))
                if nk:
                    notes.append(f"{nk} papers counted by their known value, {nu} corrected")
                if dropped:
                    notes.append(f"{dropped} of {draws} draws had Se + Sp <= 1")
            if base_item(column) in person:
                notes.append(PERSON_NOTE)
            row["note"] = "; ".join(notes)
            out.append(row)
    return out


def _mode(column):
    return "strict" if column.endswith("_strict") else "lenient_or_all"


def _probability(value):
    """True if value is a number above 0 and at most 1."""
    try:
        return 0 < float(value) <= 1
    except (TypeError, ValueError):
        return False


def strata_of(table, meta, column):
    """{paper id: stratum} from a column of --papers or of the table
    (--strata), as for --by."""
    return column_values(table, meta, column, "--strata")


def clusters_of(table, meta, column):
    """{paper id: cluster} (--cluster), as strata_of; a paper without a
    value is a cluster of its own, (paper id,)."""
    values = column_values(table, meta, column, "--cluster")
    return values and {p: (p,) if v == "(empty)" else v for p, v in values.items()}


def column_values(table, meta, column, option):
    """{paper id: value} of a column of --papers or of the table, given
    with option; None without a column."""
    if not column:
        return None
    meta_columns = set(next(iter(meta.values()))) if meta else set()
    if column not in meta_columns and column not in table[0]:
        raise MethodTraceError(f"{option} {column}: not a column of --papers or of the table")
    out = {}
    for r in table:
        p = r["paper_id"]
        v = (meta.get(p) or {}).get(column, "") if column in meta_columns else r[column]
        out[p] = v or "(empty)"  # None: a row with fewer cells than the header
    return out


def too_few(parts, what):
    """Why there is no PPI estimate: parts = [(labelled, unlabelled)] per
    stratum; strata without a paper read are not counted."""
    parts = [p for p in parts if p[0] or p[1]]
    if len(parts) < 2:
        return f"fewer than {MIN_LABELLED} {what}"
    short = sum(len(labelled) < MIN_LABELLED for labelled, _ in parts)
    return f"{short} of {len(parts)} strata with fewer than {MIN_LABELLED} {what}"


def among_estimate(pids, rows_by_id, column, reference, strata, among):
    """ppi_estimate among the eligible papers (among: see eligibility)."""
    by_stratum = {}
    for p in pids:
        by_stratum.setdefault(strata[p] if strata else "", []).append(p)
    parts = [split_among(ps, rows_by_id, among["column"], column, reference, among["tool"])
             for _, ps in sorted(by_stratum.items())]
    est = ppi_among(parts)
    if est:
        return est, ""
    used = [([x for x in lab if not x[0] or x[1] is not None], unlab or lab) for lab, unlab in parts]
    if any(len(lab) < MIN_LABELLED for lab, unlab in used if unlab):
        return None, too_few(used, "judged papers") + ": no PPI rate"
    if sum(x[0] for lab, _ in used for x in lab) < MIN_LABELLED:
        return None, f"fewer than {MIN_LABELLED} eligible judged papers: no PPI rate"
    return None, "no PPI rate: no eligible paper with a yes / no in a stratum, or none eligible"


def ppi_estimate(pids, rows_by_id, column, reference, strata=None, among=None):
    """(PPI++ estimate or None, note for None) of one column in one group:
    ppi_stratified when the group's papers are in more than one stratum,
    else ppi_mean; with among, ppi_among."""
    if among:
        return among_estimate(pids, rows_by_id, column, reference, strata, among)
    if strata is not None:
        by_stratum = {}
        for p in pids:
            by_stratum.setdefault(strata[p], []).append(p)
        if len(by_stratum) > 1:
            parts = [split_values(ps, rows_by_id, column, reference)
                     for _, ps in sorted(by_stratum.items())]
            est = ppi_stratified(parts)
            return est, "" if est else too_few(parts, "judged papers") + ": no PPI rate"
    est = ppi_mean(*split_values(pids, rows_by_id, column, reference))
    return est, "" if est else f"fewer than {MIN_LABELLED} judged papers: no PPI rate"


def cluster_estimate(pids, rows_by_id, column, reference, clusters, strata=None, among=None):
    """ppi_cluster of one column in one group, with among ppi_cluster_among
    (None as for ppi_estimate)."""
    by_stratum = {}
    for p in pids:
        by_stratum.setdefault(strata[p] if strata else "", []).append(p)
    estimate = ppi_cluster_among if among else ppi_cluster
    return estimate([split_clusters(ps, rows_by_id, column, reference, clusters, among)
                     for _, ps in sorted(by_stratum.items())])


def cluster_note(*estimates):
    """What to say about the cluster-robust interval of a ppi_cluster
    estimate, or of the difference of two ("" when there are enough
    clusters, and enough of them for the rarer value: MIN_RARE)."""
    effective = min(e["effective"] for e in estimates)
    if effective < MIN_CLUSTERS:
        return (f"no cluster_ interval: {effective:.0f} effective clusters, fewer than "
                f"{MIN_CLUSTERS}")
    # rounded: 0.1 of 50 clusters are 5, not 4.999999999999999
    rare, of = min((round(e["effective"] * min(e["rate"], 1 - e["rate"]), 6), e["effective"])
                   for e in estimates)
    if rare < MIN_RARE:
        return (f"the rarer value (yes or no) makes up {rare:.1f} of {of:.0f} effective "
                f"clusters, fewer than {MIN_RARE}: the cluster_ interval may be too narrow")
    return ""


def ppi_differences(table, columns, groups, reference, strata=None, clusters=None, among=None):
    """differences_ppi.csv: for each --by column, the PPI++ rate of each
    group minus that of the first group, with a 95% interval (see
    ppi.ppi_difference). Each group is corrected by its own judged
    papers, so the tool's error may differ between the groups. With
    clusters, the cluster_ columns too (ppi.ppi_cluster_difference)."""
    rows_by_id = {r["paper_id"]: r for r in table}
    out = []
    for by, values in compared_groups(groups):
        for column in columns:
            ests = [ppi_estimate(pids, rows_by_id, column, reference, strata, among)
                    for _, pids in values]
            by_cluster = [cluster_estimate(pids, rows_by_id, column, reference, clusters, strata, among)
                          if clusters else None for _, pids in values]
            base, base_note = ests[0]
            for (value, _), (est, note), robust in zip(values[1:], ests[1:], by_cluster[1:]):
                row = dict(column=column, item_id=base_item(column), group_by=by, group=value,
                           compared_with=values[0][0], rate=fmt(est and est["rate"]),
                           rate_compared_with=fmt(base and base["rate"]), difference="",
                           ci_low="", ci_high="", cluster_difference="", cluster_ci_low="",
                           cluster_ci_high="")
                if est and base:
                    d, low, high = ppi_difference(est, base)
                    row.update(difference=fmt(d), ci_low=fmt(low), ci_high=fmt(high))
                    notes = ["each group corrected by its own judged papers"]
                    if est["clamped"] or base["clamped"]:
                        notes.append("a rate fell outside 0 and 1 and was set to the nearer "
                                     "end; the difference is taken before that")
                    if robust:
                        d, low, high = ppi_cluster_difference(robust, by_cluster[0])
                        row.update(cluster_difference=fmt(d), cluster_ci_low=fmt(low),
                                   cluster_ci_high=fmt(high))
                        few = cluster_note(robust, by_cluster[0])
                        notes += [few] if few else []
                else:
                    notes = [f"group {v}: {n}" for v, n in ((values[0][0], base_note),
                                                            (value, note)) if n]
                out.append(dict(row, note="; ".join(notes)))
    return out


def ppi_rates(table, columns, groups, reference, person=frozenset(), strata=None,
              clusters=None, scored=frozenset(), among=None):
    """rates_ppi.csv rows: PPI++ rate of each column in each group, and
    with clusters the cluster-robust one (see src/ppi.py); with among, the
    rate among the eligible papers (see eligibility)."""
    rows_by_id = {r["paper_id"]: r for r in table}
    out = []
    for (by, value), pids in groups.items():
        for column in columns:
            labelled, unlabelled = split_values(pids, rows_by_id, column, reference)
            # judged papers with no yes / no for this column (unclear, n/a):
            # counted with the unjudged papers (their value assumed missing
            # at random)
            no_value = sum(1 for p in pids if p in reference
                           and tool_value(rows_by_id[p].get(column)) is not None
                           and reference[p].get(column) not in ("0", "1"))
            if among:           # a paper that is not eligible needs no value
                labelled, unlabelled = split_among(pids, rows_by_id, among["column"], column,
                                                   reference, among["tool"])
                used = [x for x in labelled if not x[0] or x[1] is not None]
                no_value = (len(labelled) - len(used)
                            + sum(1 for p in pids if p in reference
                                  and tool_value(rows_by_id[p].get(column)) is not None
                                  and reference[p].get(among["column"]) not in ("0", "1")))
                labelled = used
            row = dict(column=column, item_id=base_item(column),
                       mode=_mode(column),
                       group_by=by, group=value, judged=len(labelled), tool_only=len(unlabelled),
                       judged_no_value=no_value, judged_eligible="", eligible_share="", strata="", ppi_rate="", ppi_ci_low="", ppi_ci_high="", **{"lambda": ""},
                       sample_rate="", sample_ci_low="", sample_ci_high="", gain="",
                       clusters="", clusters_effective="", cluster_rate="", cluster_ci_low="",
                       cluster_ci_high="", cluster_lambda="", note="")
            if among:
                row["judged_eligible"] = sum(x[0] for x in labelled)
            est, missing = ppi_estimate(pids, rows_by_id, column, reference, strata, among)
            notes = [missing] if missing else []
            if est is not None:
                row.update(ppi_rate=fmt(est["rate"]), ppi_ci_low=fmt(est["ci_low"]),
                           ppi_ci_high=fmt(est["ci_high"]),
                           **{"lambda": fmt(est["lam"])},
                           strata=est.get("strata", ""),
                           sample_rate=fmt(est["sample_rate"]),
                           sample_ci_low=fmt(est["sample_ci_low"]),
                           sample_ci_high=fmt(est["sample_ci_high"]), gain=fmt(est["gain"]))
                if est.get("strata"):
                    notes.append(f"{est['strata']} strata: assumes a random sample within each "
                                 "stratum, each weighted by its share of the papers")
                else:
                    notes.append("assumes the judged papers are a random sample of these papers")
                if among:
                    row["eligible_share"] = fmt(est["eligible"])
                    notes.append(f"among the eligible papers ({among['column']})")
                if no_value:
                    notes.append(f"{no_value} judged papers without a yes / no (unclear, n/a) "
                                 "counted as unjudged (assumed missing at random)")
                if est["clamped"]:
                    notes.append("the estimate fell outside 0 and 1 and was set to the nearer end")
                if not unlabelled:
                    notes.append("every paper judged: the sample's own rate")
                elif est["gain"] is not None and est["gain"] < 1:
                    notes.append("gain below 1: the judged papers alone give a narrower "
                                 "interval (sample_ci)")
                if clusters:
                    robust = cluster_estimate(pids, rows_by_id, column, reference, clusters, strata, among)
                    row.update(clusters=robust["clusters"],
                               clusters_effective=f"{robust['effective']:.1f}",
                               cluster_rate=fmt(robust["rate"]),
                               cluster_ci_low=fmt(robust["ci_low"]),
                               cluster_ci_high=fmt(robust["ci_high"]),
                               cluster_lambda=fmt(robust["lam"]))
                    few = cluster_note(robust)
                    notes += [few] if few else []
            if column in scored:
                notes.append("the tool's values are " + SCORES_NOTE)
            if base_item(column) in person:
                notes.append(PERSON_NOTE)
            row["note"] = "; ".join(notes)
            out.append(row)
    return out


def eligibility(table, meta, column, reference):
    """What --eligible COLUMN says, for the rates among the eligible
    papers: dict(column, tool = {paper id: 1 / 0}, screened: whether the
    table or --papers has the column). Without it the tool says nothing
    about eligibility, which is 1 for every paper."""
    if not any(column in r for r in reference.values()):
        raise MethodTraceError(f"--eligible {column}: not a column of --reference. A person has to say of "
                               "each judged paper whether it is eligible (1 / 0)")
    in_meta = bool(meta) and column in next(iter(meta.values()))
    if not in_meta and column not in table[0]:
        return dict(column=column, screened=False, tool={r["paper_id"]: 1 for r in table})
    tool, bad = {}, []
    for r in table:
        p = r["paper_id"]
        value = tool_value(((meta.get(p) or {}).get(column) if in_meta else r[column]) or "")
        if value in (0, 1):
            tool[p] = int(value)
        elif any(tool_value(v) is not None for c, v in r.items() if c not in ("paper_id", column)):
            bad.append(p)
        else:
            tool[p] = 0         # not read: in no estimate
    if bad:
        raise MethodTraceError(f"--eligible {column}: {len(bad)} papers have neither 1 nor 0 in "
                               f"{'--papers' if in_meta else 'the table'} (e.g. {bad[0]}): 1 = the screening "
                               "kept the paper, 0 = it left it out")
    return dict(column=column, screened=True, tool=tool)


def screening_rows(table, columns, reference, strata, among):
    """The rows of screening.csv: what the screening kept and missed (see
    ppi.screening)."""
    parts, places = {1: [0, 0, 0], 0: [0, 0, 0]}, {1: set(), 0: set()}
    for r in table:
        p = r["paper_id"]
        if all(tool_value(r.get(c)) is None for c in columns):
            continue
        part = parts[among["tool"][p]]
        part[2] += 1
        places[among["tool"][p]].add(strata[p] if strata else "")
        judged = reference.get(p, {}).get(among["column"])
        if judged in ("0", "1"):
            part[0] += int(judged)
            part[1] += 1
    kept, left_out = parts[1], parts[0]
    mixed = max(len(x) for x in places.values()) > 1
    got = None if mixed else screening(kept, left_out)
    note = ("" if got else "not given with --strata by another column than the screening: the judged papers "
            "are then no simple random sample of those kept and left out" if mixed else
            f"fewer than {MIN_LABELLED} judged papers among those kept or left out")
    about = {"kept_eligible": (kept, "share of eligible papers among those the screening kept"),
             "left_out_eligible": (left_out, "share of eligible papers among those it left out"),
             "missed": (left_out, "number of eligible papers it left out"),
             "found": (None, "share of all eligible papers that it kept")}
    rows = []
    for name, (part, text) in about.items():
        values = (got or {}).get(name) or ("", "", "")
        shown = [fmt(v) if v != "" and name != "missed" else v if v == "" else f"{v:.0f}" for v in values]
        rows.append(dict(zip(("value", "ci_low", "ci_high"), shown), measure=name,
                         judged=part[1] if part else kept[1] + left_out[1],
                         papers=part[2] if part else kept[2] + left_out[2],
                         note=text + (f"; {note}" if note else "")))
    return rows


def pair_counts(table, a, b):
    """(both, a_only, b_only, neither) over papers with both cells filled."""
    pairs = [(r[a], r[b]) for r in table if r[a] in ("0", "1") and r[b] in ("0", "1")]
    both = sum(x == ("1", "1") for x in pairs)
    a_only = sum(x == ("1", "0") for x in pairs)
    b_only = sum(x == ("0", "1") for x in pairs)
    return both, a_only, b_only, len(pairs) - both - a_only - b_only


def cooccurrence(table, columns, accuracy=None, seed=2010, draws=4000, group="", known=None,
                 scored=frozenset()):
    """One row per pair of items: observed counts and measures; with
    accuracy, for pairs where both items can be corrected (Rogan-Gladen,
    see not_corrected), the corrected measures with 95% intervals (see corrected_pair). group
    (for cooccurrence_by) goes into the random seed, so each group has
    its own draws. known only adds a note: the co-occurrence of the
    papers in it is corrected too. A pair with a column in scored has no
    counts."""
    why = {c: not_corrected(accuracy.get(c)) for c in columns} if accuracy else {}
    out = []
    for i, a in enumerate(columns):
        for b in columns[i + 1:]:
            if a in scored or b in scored:
                out.append(dict({c: "" for c in PAIR_COLUMNS}, item_a=a, item_b=b,
                                papers=sum(r[a] != "" and r[b] != "" for r in table),
                                note=f"{SCORES_NOTE}: no counts; see cooccurrence_ppi.csv "
                                     "(--reference)"))
                continue
            counts = pair_counts(table, a, b)
            n = sum(counts)
            m = pair_measures(*counts)
            row = dict(item_a=a, item_b=b, papers=n, both=counts[0], a_only=counts[1],
                       b_only=counts[2], neither=counts[3],
                       **{k: fmt(v) for k, v in m.items()},
                       corrected_share_both="",
                       corrected_share_both_ci_low="", corrected_share_both_ci_high="",
                       corrected_b_given_a="", corrected_a_given_b="", corrected_phi="",
                       corrected_phi_ci_low="", corrected_phi_ci_high="", note="")
            if not accuracy:
                row["note"] = "observed counts only"
            elif why[a] or why[b]:
                row["note"] = "; ".join(f"{c}: {why[c]}" for c in (a, b) if why[c]) \
                    + ": observed counts only"
            elif not n:
                row["note"] = "no paper with a value for both items"
            else:
                m_a, m_b = measures(accuracy[a]), measures(accuracy[b])
                true = corrected_pair([c / n for c in counts], m_a["se"], m_a["sp"],
                                      m_b["se"], m_b["sp"])
                rng = random.Random(f"{seed}:{a}:{b}" + (f":{group}" if group else ""))
                (s_low, s_high), (p_low, p_high), dropped, no_phi = corrected_pair_interval(
                    counts, accuracy[a], accuracy[b], rng, draws)
                notes = []
                if true:
                    cm = pair_measures(*true)
                    if cm["phi"] is None:
                        # phi is not defined when an item's corrected rate
                        # is 0 or 1: no interval either
                        p_low = p_high = None
                        notes.append("corrected phi not defined (an item's corrected "
                                     "rate is 0 or 1)")
                    row.update(corrected_share_both=fmt(cm["share_both"]),
                               corrected_b_given_a=fmt(cm["b_given_a"]),
                               corrected_a_given_b=fmt(cm["a_given_b"]),
                               corrected_phi=fmt(cm["phi"]))
                row.update(corrected_share_both_ci_low=fmt(s_low),
                           corrected_share_both_ci_high=fmt(s_high),
                           corrected_phi_ci_low=fmt(p_low), corrected_phi_ci_high=fmt(p_high))
                if dropped:
                    notes.append(f"{dropped} of {draws} draws had Se + Sp <= 1")
                if no_phi and p_low is not None:
                    notes.append(f"phi not defined in {no_phi} of {draws} draws (an item's "
                                 "corrected rate 0 or 1); its interval is over the others")
                if known:
                    notes.append(KNOWN_NOTE)
                row["note"] = "; ".join(["assumes the two items' errors are independent "
                                         "given the true values"] + notes)
            out.append(row)
    return out


def ppi_cooccurrence(table, columns, reference, strata=None):
    """cooccurrence_ppi.csv: one row per pair of items with the PPI++
    share of both, conditional shares and phi (see ppi.ppi_pair)."""
    rows_by_id = {r["paper_id"]: r for r in table}
    by_stratum = {}
    for p in rows_by_id:
        by_stratum.setdefault(strata[p] if strata else "", []).append(p)
    out = []
    for i, a in enumerate(columns):
        for b in columns[i + 1:]:
            parts = [split_pairs(ps, rows_by_id, a, b, reference)
                     for _, ps in sorted(by_stratum.items())]
            row = dict({c: "" for c in PAIR_PPI_COLUMNS}, item_a=a, item_b=b,
                       judged=sum(len(x) for x, _ in parts),
                       tool_only=sum(len(x) for _, x in parts))
            est = ppi_pair(parts)
            if est is None:
                row["note"] = too_few(parts, "papers judged on both items") + ": no PPI estimate"
            else:
                row.update({c: fmt(est[c]) for c in PAIR_PPI_COLUMNS
                            if c.startswith(tuple(PAIR_MEASURES))})
                notes = ["assumes the judged papers are a random sample"
                         + (" within each stratum" if est["strata"] > 1 else "")]
                if est["strata"] > 1:
                    row["strata"] = est["strata"]
                if est["clamped"]:
                    notes.append("the share of both was moved to the range the two items' "
                                 "rates allow")
                if est["b_given_a"] is None or est["a_given_b"] is None:
                    notes.append("a conditional share is not defined (an item's rate is 0)")
                if est["phi"] is None:
                    notes.append("phi not defined (an item's rate is 0 or 1)")
                row["note"] = "; ".join(notes)
            out.append(row)
    return out


def with_ppi(pairs, ppi_pairs):
    """The pairs of cooccurrence.csv with the PPI++ values in place of the
    corrected ones, for the heat maps."""
    names = [m + end for m in ("share_both", "phi") for end in ("", "_ci_low", "_ci_high")]
    return [dict(p, note=q["note"], **{"corrected_" + c: q[c] for c in names})
            for p, q in zip(pairs, ppi_pairs)]


def write(path, rows, columns):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def link_reference(ref_rows, table_ids, path):
    """{table paper id: reference row}. Ids are linked as in
    annotation/compare.py read_hits: the same id, or else a table id that
    ends with "-" + the reference id ("run-PMC1" for "PMC1"), if only one
    does. No paper in common stops; some papers not linked give a
    warning with the counts."""
    ids = set(table_ids)
    out, unlinked = {}, 0
    for r in ref_rows:
        rid = r["paper_id"]
        found = [rid] if rid in ids else [t for t in ids if t.endswith("-" + rid)]
        if len(found) != 1:
            unlinked += 1
            continue
        if found[0] in out:
            raise MethodTraceError(f"{path}: two reference rows for paper {found[0]}")
        out[found[0]] = r
    if ref_rows and not out:
        raise MethodTraceError(f"{path}: no paper id matches a paper in the table "
                               f"({len(ref_rows)} reference rows, {len(ids)} papers)")
    if unlinked:
        print(f"Warning: {unlinked} of {len(ref_rows)} papers in {path} are not in the "
              f"table; the values of {len(out)} papers are used.", file=sys.stderr)
    return out


def read_values(path, table, columns):
    """link_reference of a --reference or --known file ({} without one)."""
    if not path:
        return {}
    rows = read_csv(path)
    if not rows:
        raise MethodTraceError(f"{path} has no papers")
    if "paper_id" not in rows[0]:
        raise MethodTraceError(f"{path} has no column 'paper_id'")
    plain_reference(rows, columns, path)
    return link_reference(rows, [r["paper_id"] for r in table], path)


def _tell(text):
    print(text, file=sys.stderr)


def read_table(table_path):
    """The rows of the table, one per paper."""
    table = read_csv(table_path)
    if not table:
        raise MethodTraceError(f"{table_path} has no papers")
    if "paper_id" not in table[0]:
        raise MethodTraceError(f"{table_path} has no column 'paper_id': give a CSV with paper_id "
                               "and one column per item (1 / 0, or scores from 0 to 1), such as "
                               "the paper_item_table.csv of a batch run")
    _no_repeated_ids([r.get("paper_id") for r in table], table_path, "paper_id")
    return table


def read_meta(papers_path, id_column, with_accuracy):
    """{paper_id: row} of the file on the papers (--papers)."""
    rows = read_csv(papers_path)
    if rows and id_column not in rows[0]:
        raise MethodTraceError(f"{papers_path} has no column {id_column!r} (use --id-column)")
    _no_repeated_ids([r[id_column] for r in rows], papers_path, id_column)
    meta = {r[id_column]: r for r in rows}
    add_length_groups(meta)
    if with_accuracy and any(r.get("all_parts") == "yes" for r in rows):
        raise MethodTraceError("--accuracy cannot be used with a batch run made with "
                               "--all-parts (papers.csv all_parts = yes): the measured error "
                               "is for hits from the parts the profile reads "
                               "(include_parts) only")
    return meta


def choose_columns(table, table_path, strict, grouping, meta, with_reference, eligible=None):
    """(item columns, those of them with scores), and what the person has to
    know about the other columns. grouping: the columns named as groups,
    strata or clusters."""
    others, scored = plain_table(table, table_path, grouping)
    columns = [c for c in item_columns(table, strict) if c not in others and c != eligible]
    if not columns:
        raise MethodTraceError(f"{table_path} has no item: no column with 1 / 0 values or scores "
                               "from 0 to 1")
    unused = [c for c in others if c not in grouping]
    if unused:
        _tell(f"{table_path}: not used as items, no number from 0 to 1 in them: {', '.join(unused)}")
    for c in grouping:
        if c in scored and c not in (next(iter(meta.values())) if meta else {}):
            raise MethodTraceError(f"{c} holds scores, not 1 / 0: it cannot be used as a group")
    scored = [c for c in columns if c in scored]
    if scored:
        _tell(f"Scores from 0 to 1 in {len(scored)} of {len(columns)} item columns: they are used "
              "by --reference (PPI++, DSL); rates.csv and cooccurrence.csv have no raw counts "
              "for them" + ("" if with_reference else ". Give --reference to get their rates"))
    return columns, scored


def check_sampling(table, meta, columns, papers_path, reference, dsl, sample_prob, prob_column,
                   strata_column, cluster_column):
    """Stop when the options on how the judged papers were drawn do not fit together."""
    if dsl and not reference:
        raise MethodTraceError("--dsl needs --reference: the reference values of a random "
                               "sample of the papers in the table")
    if sample_prob is not None and not 0 < sample_prob <= 1:
        raise MethodTraceError(f"--sample-prob must be above 0 and at most 1 (got {sample_prob})")
    if sample_prob is not None and prob_column:
        raise MethodTraceError("give --sample-prob or --sample-prob-column, not both")
    if prob_column:
        if not meta:
            raise MethodTraceError("--sample-prob-column needs --papers")
        if prob_column not in next(iter(meta.values())):
            raise MethodTraceError(f"--sample-prob-column {prob_column}: not a column of {papers_path}")
        # only the papers the tool could read go into dsl_input.csv
        bad = [r["paper_id"] for r in table if any(r[c] != "" for c in columns)
               and not _probability(meta.get(r["paper_id"], {}).get(prob_column))]
        if dsl and bad:
            raise MethodTraceError(f"--sample-prob-column {prob_column}: no number above 0 "
                                   f"and at most 1 for {len(bad)} papers (e.g. {bad[0]})")
    if strata_column and not reference:
        raise MethodTraceError("--strata is used with --reference")
    if cluster_column and not reference:
        raise MethodTraceError("--cluster is used with --reference")
    if strata_column and dsl and (sample_prob is not None or prob_column):
        raise MethodTraceError("--dsl: give --strata or --sample-prob / --sample-prob-column, "
                               "not both (each sets sample_prob)")


def tell_uneven(groups, judged, read):
    """Without --strata: say so when the judged papers look drawn by a
    column of --by. judged: their ids; read: the ids of the papers that have
    an answer of the tool, from which they are drawn."""
    counts = {}
    for (column, _), pids in groups.items():
        if column != "all":
            counts.setdefault(column, []).append((sum(p in judged and p in read for p in pids), sum(p in read for p in pids)))
    for column, found in counts.items():
        if uneven(found):
            shares = [k / n for k, n in found if n]
            _tell(f"Warning: the judged papers are not spread over the groups of {column} as all papers are (judged: "
                  f"{min(shares):.0%} to {max(shares):.0%} of a group), more than chance gives. If they were drawn by "
                  f"{column}, give --strata {column}: without it the rates and means of all papers together are off, and only those "
                  "within one group are right")


def write_ppi(out, table, columns, groups, reference, person, strata, clusters, scored, by, cluster_column,
              among=None):
    """rates_ppi.csv and differences_ppi.csv with their figures, and with a
    screening screening.csv."""
    rows = ppi_rates(table, columns, groups, reference, person, strata, clusters, scored, among)
    write(out / "rates_ppi.csv", rows, PPI_COLUMNS)
    empty = sum(r["ppi_rate"] == "" for r in rows)
    if empty:
        _tell(f"rates_ppi.csv: {empty} of {len(rows)} rates left empty (fewer than "
              f"{MIN_LABELLED} judged papers in the group"
              + (" or in one of its strata" if strata else "")
              + "; see note). For many small groups or a trend use --dsl")
    differences = []
    if by:
        differences = ppi_differences(table, columns, groups, reference, strata, clusters, among)
        write(out / "differences_ppi.csv", differences, PPI_DIFFERENCE_COLUMNS)
    figures, told = rate_figures(rows, differences, among["column"] if among else "")
    for name, svg in figures.items():
        (out / name).write_text(svg, encoding="utf-8")
    for text in told:
        _tell(text)
    if among and among["screened"]:
        write(out / "screening.csv", screening_rows(table, columns, reference, strata, among),
              SCREENING_COLUMNS)
    if clusters:
        alone = sum(isinstance(c, tuple) for c in clusters.values())
        _tell(f"--cluster {cluster_column}: {len(set(clusters.values()))} clusters"
              + (f", {alone} of them papers without a value" if alone else "")
              + "; the cluster_ columns are for the broader literature, the ppi_ columns "
              "for the papers in the table")
    if strata is None:
        _tell("rates_ppi.csv: assumes the judged papers (--reference) are a simple random "
              "sample of the table's papers, not papers the tool was tuned on; give "
              "--strata COLUMN if they were drawn by strata (e.g. the same number per "
              "year)")
        tell_uneven(groups, reference, {r["paper_id"] for r in table if any(r[c] != "" for c in columns)})


def write_dsl(out, table, columns, reference, meta, sample_prob, prob_column, strata):
    try:
        rows, header, note = dsl_rows(table, columns, reference, meta, sample_prob, prob_column, strata)
    except ValueError as e:
        raise MethodTraceError(f"--dsl: {e}") from None
    write(out / "dsl_input.csv", rows, header)
    _tell(f"dsl_input.csv: {note}.")


def check_eligible(eligible, reference_path, **others):
    """Stop where --eligible cannot be used."""
    if not reference_path:
        raise MethodTraceError("--eligible is used with --reference: a person says which of the judged "
                               "papers are eligible")
    for option, given in others.items():
        if given:
            raise MethodTraceError(f"--eligible {eligible} cannot be used with --{option}: only the PPI++ rates "
                                   "and their differences are given among the eligible papers")


def write_pairs(out, table, columns, scored, accuracy, seed, draws, known, reference, strata):
    """The files on items reported together, with their heat maps. Returns
    the rows of cooccurrence.csv."""
    pairs = cooccurrence(table, columns, accuracy, seed, draws, known=known, scored=scored)
    write(out / "cooccurrence.csv", pairs, PAIR_COLUMNS)
    title = f"Items reported together ({len(table)} papers)"
    # items with scores have no counts: they are in the PPI++ heat maps only
    counted = [c for c in columns if c not in scored]

    def draw(name, *args, **options):
        (out / name).write_text(heatmap_svg(*args, **options), encoding="utf-8")
    if counted:
        draw("cooccurrence.svg", counted, pairs, title)
        draw("cooccurrence_phi.svg", counted, pairs, title, measure="phi")
    if reference:
        ppi_pairs = ppi_cooccurrence(table, columns, reference, strata)
        write(out / "cooccurrence_ppi.csv", ppi_pairs, PAIR_PPI_COLUMNS)
        both = with_ppi(pairs, ppi_pairs)
        draw("cooccurrence_ppi.svg", columns, both, title + ", PPI++", corrected=True, measure="share")
        draw("cooccurrence_phi_ppi.svg", columns, both, title + ", PPI++", corrected=True, measure="phi")
    if accuracy and counted:
        draw("cooccurrence_corrected.svg", counted, pairs, title + ", corrected", corrected=True)
        draw("cooccurrence_phi_corrected.svg", counted, pairs, title + ", corrected", corrected=True,
             measure="phi")
    return pairs


def write_pairs_by(out, table, columns, scored, groups, accuracy, seed, draws, known, reference, strata):
    """The same rows for each group of papers (--cooccurrence-by)."""
    rows, ppi_rows = [], []
    for (column, value), pids in groups.items():
        if column == "all":
            continue
        ids, group = set(pids), dict(group_by=column, group=value)
        sub = [r for r in table if r["paper_id"] in ids]
        rows += [dict(group, **row) for row in cooccurrence(
            sub, columns, accuracy, seed, draws, group=f"{column}={value}", known=known, scored=scored)]
        if reference:
            ppi_rows += [dict(group, **row) for row in ppi_cooccurrence(sub, columns, reference, strata)]
    write(out / "cooccurrence_by.csv", rows, ["group_by", "group"] + PAIR_COLUMNS)
    if reference:
        write(out / "cooccurrence_by_ppi.csv", ppi_rows, ["group_by", "group"] + PAIR_PPI_COLUMNS)


def make_map(table_path, out, accuracy_path=None, papers_path=None, by=(), strict=False,
             seed=2010, draws=4000, id_column="paper_id", items_path=DEFAULT_ITEMS,
             reference_path=None, cooccurrence_by=(), dsl=False, sample_prob=None,
             sample_prob_column=None, strata_column=None, known_path=None, cluster_column=None,
             eligible=None):
    """Write the files of the map into the folder out. Returns the rows of
    rates.csv and cooccurrence.csv."""
    if draws < 1:
        raise MethodTraceError(f"draws must be at least 1 (got {draws})")
    if eligible:
        check_eligible(eligible, reference_path, accuracy=accuracy_path, dsl=dsl)
    table = read_table(table_path)
    same = same_note_of(Path(table_path).parent / "papers.csv", {r["paper_id"] for r in table})
    if same:
        _tell(same)
    meta = read_meta(papers_path, id_column, bool(accuracy_path)) if papers_path else {}
    accuracy = load_accuracy(accuracy_path) if accuracy_path else None
    columns, scored = choose_columns(table, table_path, strict,
                                     list(by) + list(cooccurrence_by) + [strata_column, cluster_column],
                                     meta, bool(reference_path), eligible)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    person = person_items(items_path)
    if known_path and not accuracy_path:
        raise MethodTraceError("--known is used with --accuracy: papers whose value is known "
                               "are counted by it, the others corrected")
    reference = read_values(reference_path, table, columns + ([eligible] if eligible else []))
    among = eligibility(table, meta, eligible, reference) if eligible else None
    if among and not any(c in r for r in reference.values() for c in columns):
        none = f"{reference_path}: beside {eligible}, none of its columns is an item of the table"
        if not among["screened"]:
            raise MethodTraceError(f"{none} ({', '.join(columns[:5])}{' ...' if len(columns) > 5 else ''})")
        _tell(f"{none}: screening.csv is about the filter, and there are no PPI rates of the items")
    known = read_values(known_path, table, columns)
    check_sampling(table, meta, columns, papers_path, reference, dsl, sample_prob, sample_prob_column,
                   strata_column, cluster_column)
    groups = groups_of(table, meta, by)
    strata = strata_of(table, meta, strata_column)
    clusters = clusters_of(table, meta, cluster_column)
    answered = {c: {r["paper_id"] for r in table if tool_value(r.get(c)) is not None} for c in columns}
    judged = {c: {p for p, r in reference.items() if r.get(c) in ("0", "1")} for c in columns}
    write(out / "paper_flow.csv",
          paper_flow([r["paper_id"] for r in table], answered, judged, reference,
                     reference_path, Path(table_path).parent / "papers.csv", strata, among),
          FLOW_COLUMNS)
    if reference:
        write_ppi(out, table, columns, groups, reference, person, strata, clusters, scored, by, cluster_column,
                  among)
    if among:
        # the tool's own counts: among the papers it takes for eligible
        table = [r for r in table if among["tool"][r["paper_id"]]]
        if not table:
            raise MethodTraceError(f"--eligible {eligible}: no paper has 1")
        groups = OrderedDict((k, [p for p in pids if among["tool"][p]]) for k, pids in groups.items())
        reference = {}
        _tell(f"--eligible {eligible}: rates.csv and cooccurrence.csv count the {len(table)} papers "
              + ("the screening kept" if among["screened"] else "of the table (it has no such column)")
              + "; there is no cooccurrence_ppi.csv")
    if dsl:
        write_dsl(out, table, columns, reference, meta, sample_prob, sample_prob_column, strata)
    rate_rows = rates(table, columns, groups, accuracy, seed, draws, person, known, scored)
    write(out / "rates.csv", rate_rows, RATE_COLUMNS)
    if accuracy and by:
        write(out / "differences.csv",
              differences(table, [c for c in columns if c not in scored], groups, accuracy,
                          known, seed, draws),
              DIFFERENCE_COLUMNS)
    if accuracy:
        write(out / "item_accuracy.csv", item_accuracy(columns, accuracy, person), ACCURACY_COLUMNS)
    pairs = write_pairs(out, table, columns, scored, accuracy, seed, draws, known, reference, strata)
    if cooccurrence_by:
        write_pairs_by(out, table, columns, scored, groups_of(table, meta, cooccurrence_by), accuracy, seed,
                       draws, known, reference, strata)
    return rate_rows, pairs


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Make the map of reporting from a paper x item table: any CSV with paper_id "
                    "and one column per item, from a batch run, an LLM or another tool.")
    ap.add_argument("table",
                    help="CSV with a column paper_id and one column per item: 1 / 0 (the paper "
                         "reports the item or not; empty: no answer), or scores from 0 to 1 "
                         "(used with --reference only). For example the paper_item_table.csv "
                         "of `methodtrace batch`, or the answers of an LLM or another tool")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--reference",
                    help="a person's 1 / 0 values for a random sample of the papers in the table: "
                         "a CSV with paper_id and the same item columns (e.g. from "
                         "`methodtrace compare --reference-table`). It gives rates_ppi.csv and cooccurrence_ppi.csv, each item's rate and "
                         "each pair's co-occurrence from the tool and the judged papers "
                         "(prediction-powered inference, PPI++)")
    ap.add_argument("--strata",
                    help="with --reference: the column (of --papers or of the table) by which "
                         "the judged papers were drawn, e.g. year when the same number was "
                         "judged each year: PPI++ is computed per stratum and weighted by each "
                         "stratum's share of the papers; DSL gets sample_prob per stratum")
    ap.add_argument("--cluster",
                    help="with --reference: the column (of --papers or of the table) whose "
                         "values group papers that resemble each other, e.g. journal: adds "
                         "Cluster-Robust PPI++ rates or means, and differences (the cluster_ columns), "
                         "with intervals for the broader literature; needs many clusters")
    ap.add_argument("--eligible", metavar="COLUMN",
                    help="with --reference: the rates among the eligible papers only. COLUMN of --reference "
                         "says which of the judged papers are eligible (1 / 0); the same column of the "
                         "table or of --papers, if there is one, which papers a screening kept (1) and "
                         "left out (0)")
    ap.add_argument("--numbers", action="store_true",
                    help="the table holds numbers (the paper_values.csv of a batch run: one number per "
                         "paper, such as its I2; `none` for a paper that gives none), not 1 / 0: means "
                         "and their differences between groups. Goes with --reference, --papers, "
                         "--by, --strata and --cluster only")
    ap.add_argument("--accuracy",
                    help="results of `methodtrace compare` on an evaluation sample: rates "
                         "corrected with the measured Se and Sp (Rogan-Gladen), for maps "
                         "without a judged random sample")
    ap.add_argument("--known",
                    help="with --accuracy: a CSV of known values, of the same form as "
                         "--reference, e.g. of the papers the tool was "
                         "tuned on: they are counted by their value, the others corrected")
    ap.add_argument("--papers", help="CSV with paper_id and group columns (year, field ...)")
    ap.add_argument("--id-column", default="paper_id",
                    help="the column of --papers with the paper id (default: %(default)s)")
    ap.add_argument("--by", action="append", default=[],
                    help="group rates by this column (of --papers or of the table); repeatable")
    ap.add_argument("--cooccurrence-by", action="append", default=[],
                    help="co-occurrence within each value of this column too "
                         "(cooccurrence_by.csv), e.g. methods_length (thirds of the Methods "
                         "word count, from a batch papers.csv); repeatable")
    ap.add_argument("--strict", action="store_true",
                    help="tool items: use the strict columns (use stated in the sentence)")
    ap.add_argument("--items",
                    help="items file (a YAML file or a bundled name, e.g. items_transparency); items "
                         "marked person_decides are named in the notes (default: "
                         "the one the batch recorded in the papers.csv next to the table, "
                         "else items_transparency)")
    ap.add_argument("--dsl", action="store_true",
                    help="with --reference: dsl_input.csv, one row per paper with "
                         "reference and tool values and sample_prob, for design-based supervised learning")
    ap.add_argument("--sample-prob", type=float,
                    help="with --dsl: each paper's probability of being judged (default: the "
                         "judged share)")
    ap.add_argument("--sample-prob-column",
                    help="with --dsl: the column of --papers with each paper's probability "
                         "of being judged")
    ap.add_argument("--seed", type=int, default=2010, help="seed of the Monte Carlo intervals")
    ap.add_argument("--draws", type=int, default=4000, help="Monte Carlo draws per rate")
    args = ap.parse_args(argv)
    with tee_errors() as messages:
        items = _run(args)
    write_record(args.out, "map", dict(vars(args), items=items), files=("table", "reference", "accuracy", "known", "papers", "items"),
                 messages=messages)


def _run(args):
    """What main does with its arguments. Returns the items file used."""
    if args.numbers:
        if __package__:
            from .map_numbers import map_numbers
        else:
            from map_numbers import map_numbers
        given = [o for o, x in (("--accuracy", args.accuracy), ("--known", args.known),
                                ("--eligible", args.eligible), ("--dsl", args.dsl),
                                ("--strict", args.strict), ("--items", args.items),
                                ("--cooccurrence-by", args.cooccurrence_by),
                                ("--sample-prob", args.sample_prob),
                                ("--sample-prob-column", args.sample_prob_column)) if x]
        if given:
            raise MethodTraceError(f"--numbers cannot be used with {', '.join(given)}")
        n = map_numbers(args.table, args.out, args.reference, args.papers, args.by, args.strata, args.id_column,
                        args.cluster)
        print(f"{n} means. Output in {args.out}."
              + (" Means to report: means_ppi.csv (means.csv has the tool's own)." if args.reference else ""))
        return None
    items_path = _items_of(args.items, args.table)
    rate_rows, pairs = make_map(args.table, args.out, args.accuracy, args.papers, args.by,
                                args.strict, args.seed, args.draws, args.id_column,
                                items_path,
                                args.reference, args.cooccurrence_by, args.dsl,
                                args.sample_prob, args.sample_prob_column, args.strata,
                                args.known, args.cluster, args.eligible)
    marked = eligibility_item(items_path)
    if marked and args.reference and not args.eligible:
        _tell(f"The items file has {marked} as the item on eligibility. The rates here are of all papers of "
              f"the table; give --eligible {marked} for those among the eligible ones.")
    print(f"{len(rate_rows)} rates, {len(pairs)} item pairs. Output in {args.out}."
          + (" Rates to report: rates_ppi.csv (rates.csv has the raw rates)."
             if args.reference else ""))
    return items_path


if __name__ == "__main__":
    main()
