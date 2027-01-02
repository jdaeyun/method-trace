"""Means of a number that papers report, and their differences between
groups (`methodtrace map --numbers`).

The table has paper_id and one column per number: the paper_values.csv of
a batch run (paper_values.py) or the answers of another tool. A cell is a
number; `none` for a paper that was read and gives none; empty for a paper
without an answer, which is left out. A person's values for a random
sample of these papers (--reference) have the same form; unclear, n/a
and empty count as not judged.

Every mean is that of the papers that give a number. Which papers do is
itself uncertain where the tool misses numbers, so a judged paper without
one (`none`) is needed as much as one with a number.

Output:

- means.csv: the tool's own numbers of each column (and group, --by):
  papers, papers with a number, mean, sd, median, smallest, largest;
- means_ppi.csv (--reference): the PPI++ mean (ppi.ppi_number) with a 95%
  interval, next to the mean of the judged papers alone; and the PPI++ rate
  of the papers that give the number (share_with_number), also where too
  few of them were judged for a mean;
- means_ppi_by_COLUMN.svg (--reference and --by): their figure;
- mean_differences_ppi.csv (--reference and --by): each group's PPI++
  mean minus that of the first group;
- with --cluster COLUMN (e.g. journal), both have a second estimate by
  Cluster-Robust PPI++ (ppi.ppi_cluster_number; the cluster_ columns) for
  statements about the broader literature, as in make_map.py;
- number_errors.csv (--reference): the judged papers for which the tool
  and the person do not give the same;
- paper_flow.csv: how many papers there are at each step (run_record.py).

A mean says little about a number with a few very large values (sample
sizes), and its interval, also that of the judged papers alone, is then
too narrow with few judged papers: see docs/statistics.md.
"""
import math
import sys
from pathlib import Path
from statistics import mean, median, stdev

if __package__:
    from .about import same_note_of
    from .errors import MethodTraceError
    from .make_map import (NO_JUDGEMENT, clusters_of, compared_groups, groups_of, link_reference, read_meta,
                           read_table, strata_of, tell_uneven, too_few, write)
    from .accuracy import read_csv
    from .paper_values import NONE
    from .ppi import (MIN_CLUSTERS, MIN_LABELLED, exact, ppi_cluster_number, ppi_cluster_number_difference, ppi_number,
                      ppi_number_difference, ppi_stratified)
    from .rates_svg import group_figures, number
    from .run_record import FLOW_COLUMNS, paper_flow
else:
    from about import same_note_of
    from accuracy import read_csv
    from errors import MethodTraceError
    from make_map import (NO_JUDGEMENT, clusters_of, compared_groups, groups_of, link_reference, read_meta,
                          read_table, strata_of, tell_uneven, too_few, write)
    from paper_values import NONE
    from ppi import (MIN_CLUSTERS, MIN_LABELLED, exact, ppi_cluster_number, ppi_cluster_number_difference, ppi_number,
                     ppi_number_difference, ppi_stratified)
    from rates_svg import group_figures, number
    from run_record import FLOW_COLUMNS, paper_flow

MEAN_COLUMNS = ["column", "group_by", "group", "papers", "with_number", "mean", "sd", "median", "smallest",
                "largest"]
PPI_MEAN_COLUMNS = ["column", "group_by", "group", "judged", "judged_with_number", "tool_only",
                    "judged_no_value", "strata", "ppi_mean", "ppi_ci_low", "ppi_ci_high", "lambda",
                    "share_with_number", "share_ci_low", "share_ci_high", "sample_mean", "sample_ci_low",
                    "sample_ci_high", "sample_sd", "gain", "clusters", "clusters_effective", "cluster_mean",
                    "cluster_ci_low", "cluster_ci_high", "cluster_lambda", "note"]
DIFFERENCE_COLUMNS = ["column", "group_by", "group", "compared_with", "mean", "mean_compared_with",
                      "difference", "ci_low", "ci_high", "cluster_difference", "cluster_ci_low",
                      "cluster_ci_high", "note"]
ERROR_COLUMNS = ["column", "paper_id", "kind", "reference", "tool", "difference", "page", "part", "sentence"]
KINDS = ["another number", "missed", "not in the paper"]
NO_INTERVAL = ("no interval: the share of papers with a number is not clearly above 0, or all numbers are the same; "
               "judge more papers")


def _show(x):
    return "" if x is None else f"{x:.6g}"


def _cell(text):
    """(whether the cell is an answer, its number or None for `none`);
    ValueError for any other text."""
    text = (text or "").strip()
    if text.lower() == NONE:
        return True, None
    if text.lower() in NO_JUDGEMENT:
        return False, None
    x = float(text)
    if not math.isfinite(x):
        raise ValueError(text)
    return True, x


def answers(rows, columns, path):
    """{column: {paper id: number or None}} of the cells with an answer."""
    out = {c: {} for c in columns}
    for c in columns:
        for pid, r in rows.items():
            try:
                answered, x = _cell(r.get(c))
            except ValueError:
                raise MethodTraceError(f"{path}: column {c}, paper {pid}: {r.get(c)!r} is not a number. Give a "
                                       f"number, {NONE} for a paper that gives none, or leave the cell empty") from None
            if answered:
                out[c][pid] = x
    return out


def _is_number(text):
    try:
        return _cell(text)[1] is not None
    except ValueError:
        return False


def _only_none(cells):
    """Whether a column has `none` and no other answer: no paper gives its number."""
    return NONE in cells and all(x == NONE or x in NO_JUDGEMENT for x in cells)


def _estimate(pids, tool, judged, strata):
    """(ppi_number or None, why not, judged, unjudged, PPI++ rate of the
    papers with a number or None) of one column in one group."""
    parts = {}
    for p in pids:
        if p in tool:
            lab, unlab = parts.setdefault(strata[p] if strata else "", ([], []))
            if p in judged:
                lab.append((judged[p], tool[p]))
            else:
                unlab.append(tool[p])
    parts = [x for _, x in sorted(parts.items())]
    lab, unlab = [x for a, _ in parts for x in a], [x for _, b in parts for x in b]
    est = ppi_number(parts)
    share = ppi_stratified([([(float(y is not None), float(f is not None)) for y, f in a], [float(f is not None) for f in b])
                            for a, b in parts])
    if est:
        return est, "", lab, unlab, share
    if not parts or any(len(a) < MIN_LABELLED for a, _ in parts):
        return None, too_few(parts, "judged papers") + ": no PPI mean", lab, unlab, share
    return None, f"fewer than {MIN_LABELLED} judged papers with a number: no PPI mean", lab, unlab, share


def _by_cluster(pids, tool, judged, strata, clusters):
    """ppi_cluster_number of one column in one group."""
    parts = {}
    for p in pids:
        if p in tool:
            lab, unlab = parts.setdefault(strata[p] if strata else "", ([], []))
            if p in judged:
                lab.append((judged[p], tool[p], clusters[p]))
            else:
                unlab.append((tool[p], clusters[p]))
    return ppi_cluster_number([x for _, x in sorted(parts.items())])


def _no_cluster_interval(*estimates):
    """Why there is no cluster_ interval of a mean, or of the difference of two, or ""."""
    effective = min(e["effective"] for e in estimates)
    if effective < MIN_CLUSTERS:
        return f"no cluster_ interval: {effective:.0f} effective clusters, fewer than {MIN_CLUSTERS}"
    if any(e["ci_low"] is None for e in estimates):
        return ("no cluster_ interval: with the clusters, the share of papers with a number is not clearly above 0, "
                "or all numbers are the same")
    return ""


def number_errors(columns, tool, judged, values_path):
    """The rows of number_errors.csv: judged papers in which the tool gives
    another number, none, or one where the paper has none. The sentence of
    the tool's number is from the values.csv of the batch run, if it is
    there (used = 1)."""
    source = {}
    if values_path.is_file():
        for r in read_csv(values_path):
            if r.get("used") == "1":
                source.setdefault((r["item"], r["paper_id"]), r)
    out = []
    for c in columns:
        for p in tool[c]:
            if p not in judged[c]:
                continue
            x, y = tool[c][p], judged[c][p]
            if x == y or None not in (x, y) and math.isclose(x, y, rel_tol=1e-9):
                continue
            row = source.get((c, p), {}) if x is not None else {}
            out.append(dict(column=c, paper_id=p, kind=KINDS[2 if y is None else 1 if x is None else 0],
                            reference=NONE if y is None else _show(y), tool=NONE if x is None else _show(x),
                            difference="" if None in (x, y) else _show(x - y),
                            page=row.get("page", ""), part=row.get("part", ""), sentence=row.get("sentence", "")))
    order = {c: k for k, c in enumerate(columns)}
    return sorted(out, key=lambda r: (order[r["column"]], KINDS.index(r["kind"]),
                                      -abs(float(r["difference"] or 0)), r["paper_id"]))


def in_short(column, tool, judged, errors):
    """How often the tool and the person give the same number, as text; ""
    when no paper was judged. errors: the rows of number_errors."""
    both = sum(p in judged[column] for p in tool[column])
    if not both:
        return ""
    kinds = [sum(r["column"] == column and r["kind"] == k for r in errors) for k in KINDS]
    same = both - sum(kinds)
    low, high = exact(same, both)
    return (f"{column}: the tool and the person give the same for {same} of {both} judged papers ({same / both:.0%}, 95% interval "
            f"{low:.0%} to {high:.0%}); " + ", ".join(f"{n} {k}" for n, k in zip(kinds, KINDS)))


def map_numbers(table_path, out, reference_path=None, papers_path=None, by=(), strata_column=None,
                id_column="paper_id", cluster_column=None):
    """Write the files into the folder out; returns the number of means."""
    if strata_column and not reference_path:
        raise MethodTraceError("--strata is used with --reference")
    if cluster_column and not reference_path:
        raise MethodTraceError("--cluster is used with --reference")
    table = read_table(table_path)
    same = same_note_of(Path(table_path).parent / "papers.csv", {r["paper_id"] for r in table})
    if same:
        print(same, file=sys.stderr)
    meta = read_meta(papers_path, id_column, False) if papers_path else {}
    columns = [c for c in table[0] if c not in ("paper_id", None, *by, strata_column, cluster_column)
               and (any(_is_number(r[c]) for r in table) or _only_none([(r[c] or "").strip().lower() for r in table]))]
    if not columns:
        raise MethodTraceError(f"{table_path} has no column with numbers")
    tool = answers({r["paper_id"]: r for r in table}, columns, table_path)
    groups, strata = groups_of(table, meta, by), strata_of(table, meta, strata_column)
    clusters = clusters_of(table, meta, cluster_column)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for (column_by, group), pids in groups.items():
        for c in columns:
            x = [tool[c][p] for p in pids if p in tool[c]]
            n = [v for v in x if v is not None]
            rows.append(dict(column=c, group_by=column_by, group=group, papers=len(x), with_number=len(n),
                             mean=_show(mean(n) if n else None), sd=_show(stdev(n) if len(n) > 1 else None),
                             median=_show(median(n) if n else None),
                             smallest=_show(min(n, default=None)), largest=_show(max(n, default=None))))
    write(out / "means.csv", rows, MEAN_COLUMNS)
    answered, table_ids = {c: set(tool[c]) for c in columns}, [r["paper_id"] for r in table]
    run_papers = Path(table_path).parent / "papers.csv"
    if not reference_path:
        write(out / "paper_flow.csv", paper_flow(table_ids, answered, {}, {}, None, run_papers), FLOW_COLUMNS)
        return len(rows)
    reference = read_csv(reference_path)
    if not reference or "paper_id" not in reference[0]:
        raise MethodTraceError(f"{reference_path} has no papers, or no column 'paper_id'")
    if not any(c in reference[0] for c in columns):
        raise MethodTraceError(f"{reference_path}: none of its columns is one of the table ({', '.join(columns)})")
    linked = link_reference(reference, [r["paper_id"] for r in table], reference_path)
    judged = answers(linked, columns, reference_path)
    write(out / "paper_flow.csv", paper_flow(table_ids, answered, {c: set(judged[c]) for c in columns}, linked,
                                             reference_path, run_papers, strata), FLOW_COLUMNS)
    errors = number_errors(columns, tool, judged, Path(table_path).parent / "values.csv")
    write(out / "number_errors.csv", errors, ERROR_COLUMNS)
    for c in columns:
        text = in_short(c, tool, judged, errors)
        if text:
            print(text + " (number_errors.csv)", file=sys.stderr)
    ests, robust, rows = {}, {}, []
    for (column_by, group), pids in groups.items():
        for c in columns:
            est, why, lab, unlab, share = _estimate(pids, tool[c], judged[c], strata)
            ests[c, column_by, group] = est, why
            no_value = sum(p in linked and p in tool[c] and p not in judged[c] for p in pids)
            row = dict(column=c, group_by=column_by, group=group, judged=len(lab),
                       judged_with_number=sum(y is not None for y, _ in lab), tool_only=len(unlab),
                       judged_no_value=no_value, note=why)
            if share:
                row.update(share_with_number=_show(share["rate"]), share_ci_low=_show(share["ci_low"]),
                           share_ci_high=_show(share["ci_high"]), strata=share.get("strata", ""))
            if est:
                notes = ["mean of the papers that give a number",
                         "assumes the judged papers are a random sample of these papers"
                         + (" within each stratum" if est["strata"] > 1 else "")]
                if no_value:
                    notes.append(f"{no_value} judged papers without an answer counted as unjudged "
                                 "(assumed missing at random)")
                if est["ci_low"] is None:
                    notes.append(NO_INTERVAL)
                if est["gain"] is not None and est["gain"] < 1 and unlab:
                    notes.append("gain below 1: the judged papers alone give a narrower interval (sample_ci)")
                row.update(ppi_mean=_show(est["mean"]),
                           ppi_ci_low=_show(est["ci_low"]), ppi_ci_high=_show(est["ci_high"]),
                           sample_mean=_show(est["sample_mean"]),
                           sample_ci_low=_show(est["sample_ci_low"]), sample_ci_high=_show(est["sample_ci_high"]),
                           sample_sd=_show(est["sd"]), gain=_show(est["gain"]), note="; ".join(notes),
                           **{"lambda": _show(est["lam"])})
                if clusters:
                    of = robust[c, column_by, group] = _by_cluster(pids, tool[c], judged[c], strata, clusters)
                    row.update(clusters=of["clusters"], clusters_effective=f"{of['effective']:.1f}",
                               cluster_mean=_show(of["mean"]), cluster_ci_low=_show(of["ci_low"]),
                               cluster_ci_high=_show(of["ci_high"]), cluster_lambda=_show(of["lam"]))
                    row["note"] += f"; {_no_cluster_interval(of)}" if _no_cluster_interval(of) else ""
            rows.append(row)
    write(out / "means_ppi.csv", rows, PPI_MEAN_COLUMNS)
    figures, told = group_figures(rows, "means_ppi", "ppi_mean", "Mean among the papers that give a number",
                                  "Estimate with 95% interval in each group. Hover a group for the note.", number)
    for name, svg in figures.items():
        (out / name).write_text(svg, encoding="utf-8")
    for text in told:
        print(text, file=sys.stderr)
    if strata is None:
        tell_uneven(groups, linked, set().union(*tool.values()))
    if by:
        differences = []
        for column_by, values in compared_groups(groups):
            first = values[0][0]
            for c in columns:
                base, base_why = ests[c, column_by, first]
                for group, _ in values[1:]:
                    est, why = ests[c, column_by, group]
                    row = dict(column=c, group_by=column_by, group=group, compared_with=first,
                               mean=_show(est and est["mean"]), mean_compared_with=_show(base and base["mean"]))
                    if est and base:
                        d, low, high = ppi_number_difference(est, base)
                        row.update(difference=_show(d), ci_low=_show(low), ci_high=_show(high),
                                   note="each group corrected by its own judged papers"
                                        + ("" if low is not None else "; no interval: a group has none"))
                        if clusters:
                            pair = robust[c, column_by, group], robust[c, column_by, first]
                            d, low, high = ppi_cluster_number_difference(*pair)
                            row.update(cluster_difference=_show(d), cluster_ci_low=_show(low), cluster_ci_high=_show(high))
                            row["note"] += f"; {_no_cluster_interval(*pair)}" if _no_cluster_interval(*pair) else ""
                    else:
                        row["note"] = "; ".join(f"group {g}: {w}" for g, w in ((first, base_why), (group, why)) if w)
                    differences.append(row)
        write(out / "mean_differences_ppi.csv", differences, DIFFERENCE_COLUMNS)
    return len(rows)
