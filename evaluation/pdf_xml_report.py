"""How well the PDF of a paper is read, on a sample of papers with both formats.

    python evaluation/pdf_xml_report.py SAMPLE.csv XML_RUN PDF_RUN --out FOLDER [--jobs 4]

XML_RUN and PDF_RUN are the folders of two batch runs with --sentences
--tables on the XML and the PDF files of the same papers.
SAMPLE.csv has one row per paper: paper_id and, if known, year,
article_type, publisher, journal, seen_journal (yes / no: whether the
rules were written with papers of this journal) and weight (how many
papers of the frame it stands for; 1 if empty). corpus/draw_years.py
writes it.

The measures are those of structure_vs_xml.py and tables_vs_xml.py, for
each paper, and whether the two runs agree on each item. FOLDER gets
- papers.csv: the measures of each paper;
- summary.csv: each measure for each group of papers, with its intervals;
- report.md: the same as tables, with what the PDFs of each year are like
  (tagged, with a note on the reading, signs lost, publishers).

Groups: papers of article type MAIN by year, publisher (MIN_GROUP papers
or more), seen_journal and tagged PDF; and all papers by article type
(types with MIN_UNITS papers or more). The median is not weighted.
Papers of other types are never mixed into the first ones.

A measure is a weighted mean over papers, or a ratio R of weighted sums
(words, cells or tables: sum w y / sum w x). The variance of R is the usual
one for a ratio (linearisation): each unit adds w (y - R x) / sum w x, and
the variance is G / (G - 1) x the sum of their squares over the G units. The
95% interval of a share is Wilson's, for as many papers as would give this
variance, R (1 - R) / variance, with the t quantile of G - 1; that of a
difference is R -+ t x the standard error. Each is given twice: with papers
and with journals as units, since papers of a journal look alike. With fewer
than MIN_UNITS units there is no interval; nor where a few units have most
of the weight, for one unit against the rest says little about how units
vary: the effective number of units, 1 / the sum of their squared shares of
sum w x, has to be MIN_UNITS too. Signs lost are too few for an interval:
their count is given. Tried on the development papers with
samples of 1000 and of 100, the intervals held the value in 90 to 97% and in
77 to 97% of the samples (least for methods_recall, where a few papers lose
the whole part). The years are drawn apart; this is left out of account,
which makes the intervals of all years together a little too wide.

A PDF that cannot be read, or gives no text, stays in: nothing of its
XML text, headings, tables and items was found. A paper whose XML
cannot be read is left out and counted.
"""
import argparse
import csv
import math
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "evaluation"), str(ROOT / "src")]
import structure_vs_xml  # noqa: E402
import tables_vs_xml  # noqa: E402
from ppi import _t_quantile  # noqa: E402

MAIN = "research-article"
MIN_GROUP = 30          # papers of a publisher to be shown
MIN_UNITS = 10          # (effective) papers or journals for an interval
COUNTED = {"minus_lost"}        # given as a count, without an interval
MEANS = ["body_recall", "body_precision", "sentence_f1", "headings_found", "part_agreement"]
POOLED = [f"{p}_{k}" for p in structure_vs_xml.POOLED for k in ("recall", "precision")]
TABLES = {"tables_found": ("pdf_tables", "xml_tables"), "cells_found": ("found", "cells_compared"),
          "cells_placed": ("placed", "cells_compared"), "grid_right": ("right tables", "grids"),
          "minus_lost": ("lost minus", "signs minus")}
SAMPLE_COLUMNS = ["year", "article_type", "publisher", "journal", "seen_journal"]
PROPERTIES = ["tagged", "noted", "signs_lost"]


# --- one paper -----------------------------------------------------------------

def structure(xml_run, pdf_run, pid):
    """{measure: (y, x)} of one paper from the two sentences files."""
    xml, pdf = (Path(run, "sentences", pid + ".csv") for run in (xml_run, pdf_run))
    with tempfile.TemporaryDirectory() as tmp:
        if not pdf.exists():        # not read: a text without a word
            pdf = Path(tmp, "none.csv")
            pdf.write_text("part,is_heading,sentence\n", encoding="utf-8")
        st = structure_vs_xml.compare(xml, pdf)
    out = {m: (st[m], 1) for m in MEANS if st[m] != ""}
    for p in structure_vs_xml.POOLED:
        for kind, words in (("recall", st[f"xml_{p}_words"]), ("precision", st[f"pdf_{p}_words"])):
            if words:
                out[f"{p}_{kind}"] = (st[f"part_{kind}_{p}"] * words, words)
    return out


def tables(xml_tables, pdf_tables):
    """{measure: (y, x)} of one paper from its cells in the two tables.csv."""
    totals, _ = tables_vs_xml.compare(xml_tables, pdf_tables)
    totals["grids"] = sum(totals[f"{k} tables"] for k in ("right", "between", "wrong"))
    return {m: (totals[y], totals[x]) for m, (y, x) in TABLES.items() if totals[x]}


def items(xml_row, pdf_row):
    """{measure: (y, x)} of one paper from its rows of the paper x item tables."""
    out = {}
    for item, value in xml_row.items():
        if item == "paper_id" or value == "":
            continue
        x, p = int(value), int((pdf_row or {}).get(item) or 0)      # not read: not found
        out[f"{item}: rate from XML"] = (x, 1)
        out[f"{item}: rate from PDF"] = (p, 1)
        out[f"{item}: PDF minus XML"] = (p - x, 1)
        if x:
            out[f"{item}: found in the PDF, if in the XML"] = (p, 1)
        if p:
            out[f"{item}: found in the XML, if in the PDF"] = (x, 1)
    return out


def _structure(args):
    return structure(*args)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def by_paper(tables_csv):
    out = defaultdict(dict)
    for key, cells in tables_vs_xml.load(tables_csv).items():
        out[key[0]][key] = cells
    return out


def reading_of(row):
    """What a row of papers.csv says of the reading of its PDF. Up to
    release 0.4.0 the columns were called qc (ok / check), qc_reasons, ..."""
    old = "qc" in row
    name = "qc" if old else "reading"
    return dict(noted="yes" if row[name] == ("check" if old else "note") else "no",
                notes=row["qc_reasons" if old else "reading_notes"],
                tagged=row[f"{name}_tagged"], lost_signs=row[f"{name}_lost_signs"])


def read_papers(sample, xml_run, pdf_run, jobs=1):
    """([paper], [ids left out]). A paper: the columns of the sample, its
    weight, the PROPERTIES of its PDF and measures {name: (y, x)}."""
    xml_papers, pdf_papers = ({r["paper_id"]: r for r in read_csv(Path(run, "papers.csv"))}
                              for run in (xml_run, pdf_run))
    xml_items, pdf_items = ({r["paper_id"]: r for r in read_csv(Path(run, "paper_item_table.csv"))}
                            for run in (xml_run, pdf_run))
    xml_tables, pdf_tables = (by_paper(Path(run, "tables.csv")) for run in (xml_run, pdf_run))
    missing = [r["paper_id"] for r in sample if r["paper_id"] not in pdf_papers]
    if missing:
        sys.exit(f"{len(missing)} papers of the sample are not in {pdf_run}: {', '.join(missing[:5])}")
    read = [r for r in sample if xml_papers.get(r["paper_id"], {"error": "none"})["error"] == ""]
    out = [r["paper_id"] for r in sample if r not in read]
    todo = [(xml_run, pdf_run, r["paper_id"]) for r in read]
    if jobs > 1:
        with Pool(jobs) as pool:
            found = pool.map(_structure, todo, chunksize=4)
    else:
        found = [structure(*t) for t in todo]
    papers = []
    for row, measures in zip(read, found):
        pid = row["paper_id"]
        reading = reading_of(pdf_papers[pid])
        measures.update(tables(xml_tables.get(pid, {}), pdf_tables.get(pid, {})))
        measures.update(items(xml_items[pid], pdf_items.get(pid)))
        papers.append(dict(
            {c: row.get(c) or "" for c in SAMPLE_COLUMNS}, paper_id=pid,
            weight=float(row.get("weight") or 1), tagged=reading["tagged"],
            noted=reading["noted"], reasons=reading["notes"],
            signs_lost="yes" if int(reading["lost_signs"] or 0) else "no", measures=measures))
    return papers, out


# --- an estimate and its interval ------------------------------------------------

def estimate(rows, difference=False):
    """Weighted ratio of rows (y, x, weight, unit), with its 95% interval:
    dict(value, low, high, units). low and high are None with fewer than
    MIN_UNITS effective units. difference: the ratio is no share, but between -1
    and 1."""
    bottom = sum(w * x for _, x, w, _ in rows)
    value = sum(w * y for y, _, w, _ in rows) / bottom
    parts, shares = defaultdict(float), defaultdict(float)
    for y, x, w, unit in rows:
        parts[unit] += w * (y - value * x) / bottom
        shares[unit] += w * x / bottom
    g = len(parts)
    # 1e-9: ten equal shares may add up to a little less than ten units
    if 1 / sum(s * s for s in shares.values()) < MIN_UNITS - 1e-9:
        return dict(value=value, low=None, high=None, units=g)
    var = g / (g - 1) * sum(u * u for u in parts.values())
    t = _t_quantile(g - 1)
    if difference:
        half = t * math.sqrt(var)
        return dict(value=value, low=max(-1.0, value - half), high=min(1.0, value + half), units=g)
    # Wilson's interval for n papers; all alike: as many as there are units
    n = max(1.0, value * (1 - value) / var) if var else g
    middle = value + t * t / (2 * n)
    half = t * math.sqrt(max(0.0, value * (1 - value)) / n + t * t / (4 * n * n))
    return dict(value=value, low=max(0.0, (middle - half) / (1 + t * t / n)),
                high=min(1.0, (middle + half) / (1 + t * t / n)), units=g)


def summarise(papers, measure):
    """The measure over these papers, or None if no paper has it."""
    have = [p for p in papers if measure in p["measures"]]
    if not have:
        return None

    def with_units(unit):
        return estimate([(*p["measures"][measure], p["weight"], unit(p)) for p in have],
                        measure.endswith("PDF minus XML"))
    one = with_units(lambda p: p["paper_id"])
    # a paper without a journal is a unit of its own
    journal = with_units(lambda p: p["journal"] or p["paper_id"])
    if measure in COUNTED:
        one.update(low=None, high=None)
        journal.update(low=None, high=None)
    out = dict(papers=len(have), count=sum(p["measures"][measure][0] for p in have) if measure in COUNTED else "",
               of=sum(p["measures"][measure][1] for p in have), value=one["value"],
               low=one["low"], high=one["high"], journals=journal["units"],
               journal_low=journal["low"], journal_high=journal["high"], median="")
    if measure in MEANS:
        out["median"] = statistics.median(p["measures"][measure][0] for p in have)
    return out


def groups(papers):
    """[(column, group, papers)] in the order of the report."""
    main = [p for p in papers if p["article_type"] in (MAIN, "")]
    out = [("all", MAIN, main)]
    for column in ("year", "publisher", "seen_journal", "tagged"):
        found = defaultdict(list)
        for p in main:
            found[p[column]].append(p)
        order = sorted(found) if column != "publisher" else sorted(found, key=lambda k: (-len(found[k]), k))
        out += [(column, k, found[k]) for k in order
                if k and (column != "publisher" or len(found[k]) >= MIN_GROUP)]
    types = Counter(p["article_type"] for p in papers if p["article_type"])
    out += [("article_type", t, [p for p in papers if p["article_type"] == t]) for t, n in types.most_common()
            if n >= MIN_UNITS]
    out += [("tagged, signs lost", f"{a}, {b}", [p for p in main if (p["tagged"], p["signs_lost"]) == (a, b)])
            for a in ("yes", "no") for b in ("no", "yes")]
    return out


# --- the report --------------------------------------------------------------------

def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]) + "\n"


def cell(s):
    """"0.970 (0.955 to 0.985)", or "3 of 90"; an interval with papers as units has a star."""
    if s is None:
        return "-"
    if s["count"] != "":
        return f"{s['count']} of {s['of']}"
    low, high, star = s["journal_low"], s["journal_high"], ""
    if low is None:
        low, high, star = s["low"], s["high"], "*"
    return f"{s['value']:.3f}" + (f" ({low:.3f} to {high:.3f}){star}" if low is not None else "")


def share(papers, column, weighted=False):
    w = [(p["weight"] if weighted else 1, p[column] == "yes") for p in papers]
    return sum(a for a, yes in w if yes) / sum(a for a, _ in w)


def report(papers, left_out, summary):
    main = [p for p in papers if p["article_type"] in (MAIN, "")]
    item_names = [m for m in dict.fromkeys(m for p in papers for m in p["measures"]) if ": " in m]
    item_names.sort(key=lambda m: m.split(": ")[0])     # stable: the lines of an item together
    text = ["# PDF reading against the XML\n",
            f"{len(papers)} papers, {len(main)} of them {MAIN}; {len(left_out)} left out (XML not read)"
            + (": " + ", ".join(left_out) if left_out else "") + ".",
            f"With a note on the reading: {sum(p['noted'] == 'yes' for p in main)} of the {len(main)}"
            f" ({MAIN}); PDFs with signs lost: {sum(p['signs_lost'] == 'yes' for p in main)}.",
            "Intervals: 95%, with journals as units; * with papers as units"
            " (few journals, or one with most of the papers): these may be too narrow.\n"]

    def section(title, column, names, note=""):
        chosen = [(c, g, ps) for c, g, ps in groups(papers) if c == column and ps]
        if not chosen:
            return
        text.append(f"## {title}\n")
        if note:
            text.append(note + "\n")
        text.append(table([column, "papers", *names], [
            [g, len(ps), *(cell(summary[c, g, m]) for m in names)] for c, g, ps in chosen]))
    text.append(f"## Overall ({MAIN})\n")
    text.append(table(["measure", "papers", "median", "value (interval)"], [
        [m, s["papers"], f"{s['median']:.3f}" if s["median"] != "" else "", cell(s)]
        for m in MEANS + POOLED + list(TABLES) + item_names
        for s in [summary["all", MAIN, m]] if s]))
    section("By year", "year", MEANS + ["cells_found", "cells_placed"])
    years = sorted({p["year"] for p in main if p["year"]})
    if years:
        text.append("## The PDFs of each year\n")
        text.append(table(["year", "papers", "tagged", "with a note", "signs lost"], [
            [y, len(ps), f"{share(ps, 'tagged'):.0%}", sum(p["noted"] == "yes" for p in ps),
             f"{share(ps, 'signs_lost'):.0%}"] for y in years for ps in [[p for p in main if p["year"] == y]]]))
        big = [k for k, _ in Counter(p["publisher"] for p in main if p["publisher"]).most_common(8)]
        if big:
            text.append("## Publishers of each year (share of papers)\n")
            text.append(table(["publisher", *years], [
                [k, *(f"{sum(p['publisher'] == k for p in ps) / len(ps):.0%}" for y in years
                      for ps in [[p for p in main if p["year"] == y]])] for k in big]))
    section("By publisher", "publisher", MEANS + ["cells_found", "cells_placed"],
            f"Publishers with {MIN_GROUP} papers or more.")
    section("Journals the rules were written with, and others", "seen_journal", MEANS + ["cells_placed"])
    section("By article type", "article_type", MEANS + ["methods_recall", "methods_precision"],
            "The parts are those of a research article; other types are shown to say what happens to them.")
    section("Tagged PDFs", "tagged", MEANS + list(TABLES))
    section("Tables, by tagged PDF and signs lost", "tagged, signs lost", list(TABLES))
    return "\n".join(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sample")
    ap.add_argument("xml_run")
    ap.add_argument("pdf_run")
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    papers, left_out = read_papers(read_csv(a.sample), a.xml_run, a.pdf_run, a.jobs)
    if not papers:
        sys.exit("no paper of the sample has an XML that was read")
    names = list(dict.fromkeys(m for p in papers for m in p["measures"]))
    order = MEANS + POOLED + list(TABLES)
    names = [m for m in order if m in names] + [m for m in names if m not in order]
    summary = defaultdict(lambda: None)
    for column, group, ps in groups(papers):
        for m in names:
            summary[column, group, m] = summarise(ps, m)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "papers.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", *SAMPLE_COLUMNS, "weight", *PROPERTIES, "reasons",
                    *(f"{m} {k}" for m in names for k in ("y", "x"))])
        for p in papers:
            w.writerow([p["paper_id"], *(p[c] for c in SAMPLE_COLUMNS), p["weight"],
                        *(p[c] for c in PROPERTIES), p["reasons"],
                        *(v for m in names for v in p["measures"].get(m, ("", "")))])
    with open(out / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        keys = ["papers", "count", "of", "value", "median", "low", "high", "journals", "journal_low", "journal_high"]
        w.writerow(["by", "group", "measure", *keys])
        for (column, group, m), s in summary.items():
            if s:
                w.writerow([column, group, m, *(f"{s[k]:.4f}" if isinstance(s[k], float) else
                                                "" if s[k] is None else s[k] for k in keys)])
    (out / "report.md").write_text(report(papers, left_out, summary), encoding="utf-8")
    print(f"{len(papers)} papers, {len(left_out)} left out: {out / 'report.md'}")


if __name__ == "__main__":
    main()
