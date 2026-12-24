"""PDF reading against XML reading of the same papers: structure only.

    python evaluation/structure_vs_xml.py XML_RUN PDF_RUN --out OUT.csv [--by PAPERS.csv COLUMN]
        [--pdf-group PDF_FOLDER creator|producer]

XML_RUN and PDF_RUN are batch output folders made with --sentences
--all-parts (OUT/sentences/PAPER.csv). The XML stands in for the answer;
no profile and no reference standard are needed, so any paper with both
formats can be used.

The words of both texts (lower case, letters and digits; headings left
out) are aligned
(difflib, longest matching blocks). For each paper the script writes:
- xml_words, pdf_words, matched: words of each text and words aligned;
- text_recall = matched / xml_words (XML text found in the PDF text) and
  text_precision = matched / pdf_words (PDF text that is in the XML);
- part_agreement: share of the XML words found in the PDF (in a run of
  NGRAM words, without order) that have the same part in both. A run
  that stands in the other text more than once agrees when one of its
  places has the same part;
- body_recall, body_precision: the same, without order, for the
  running text only (BODY parts by each text's own labels): share of
  XML body words inside a run of NGRAM words that the PDF text also has
  anywhere, and the reverse. Tables, figures and the reference list
  come in another order in the two texts, so the aligned shares above
  are low for them; the body shares say how much running text is lost
  or added;
- for the parts in PARTS: part_recall_P = XML words of part P found in
  the PDF with part P (without order, as above) / XML words of part P,
  and part_precision_P = PDF words of part P found in the XML with part
  P / PDF words of part P (found or not);
- methods_xml, methods_pdf: whether each text has a methods part;
- sentence_f1: sentence ends at the same matched word (F1 over the ends
  inside matched blocks, body parts of the XML only: table rows and
  references are one "sentence" each in XML);
- headings_found: XML headings whose words are a PDF heading too
  (leading section numbers left out), over the XML headings outside
  NOT_HEADINGS: the XML reader stores the labels of table and figure
  captions ("Figure 1") and of a structured abstract ("Methods" over
  the abstract's methods) as headings, but the PDF reader reads the
  first as part of a caption and the second as the start of the
  abstract's sentence, and neither changes a part. All XML headings
  are counted in xml_headings.

A summary over papers (median and mean of each share, how many papers
are under 0.9, and the Methods, Results and back-matter recall and
precision pooled over words) is printed, by the --by column if given (e.g. publisher),
or by the program that made each PDF (--pdf-group: the PDF's Creator or
Producer, shortened to its name without versions; PAPER.pdf in
PDF_FOLDER), so weak spots of one layout family can be counted.
"""
import argparse
import csv
import difflib
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

BODY = {"title", "abstract", "introduction", "methods", "results", "discussion", "other"}
NGRAM = 5
# XML headings that headings_found leaves out (see above)
NOT_HEADINGS = {"tables_figures", "abstract"}
PARTS = ["abstract", "introduction", "methods", "results", "discussion",
         "back_matter", "references", "tables_figures"]
# the parts whose recall and precision the summary gives (back matter:
# the statements the transparency profile reads)
POOLED = ("methods", "results", "back_matter")
TOKEN = re.compile(r"[^\W_]+")


def read(path):
    """(tokens, parts, ends, headings) of one sentences CSV. headings:
    {words: part} of the headings."""
    tokens, parts, ends, headings = [], [], set(), {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            words = TOKEN.findall(row["sentence"].lower())
            if not words:
                continue
            if row["is_heading"] == "True":
                # Headings are compared on their own, not as text: a
                # section number ("2 1 search") would break the runs of
                # words around them.
                while words and words[0].isdigit():
                    words = words[1:]
                if words:
                    headings.setdefault(" ".join(words), row["part"])
                continue
            tokens.extend(words)
            parts.extend([row["part"]] * len(words))
            ends.add(len(tokens) - 1)
    return tokens, parts, ends, headings


def covered(tokens, parts, other):
    """Share of the body words of tokens inside an NGRAM-word run that
    also occurs in the other token list."""
    grams = {tuple(other[i:i + NGRAM]) for i in range(len(other) - NGRAM + 1)}
    hit = [False] * len(tokens)
    for i in range(len(tokens) - NGRAM + 1):
        if tuple(tokens[i:i + NGRAM]) in grams:
            for k in range(i, i + NGRAM):
                hit[k] = True
    body = [h for h, p in zip(hit, parts) if p in BODY]
    return sum(body) / len(body) if body else ""


def same_part(tokens, parts, other, other_parts):
    """For each word of tokens: is it inside an NGRAM-word run that is in
    the other text too, and does such a run stand there in the word's own
    part (the part at the word's place in the run)? Two lists."""
    places = {}
    for j in range(len(other) - NGRAM + 1):
        places.setdefault(tuple(other[j:j + NGRAM]), set()).add(tuple(other_parts[j:j + NGRAM]))
    found, same = [False] * len(tokens), [False] * len(tokens)
    for i in range(len(tokens) - NGRAM + 1):
        for there in places.get(tuple(tokens[i:i + NGRAM]), ()):
            for k in range(NGRAM):
                found[i + k] = True
                same[i + k] = same[i + k] or there[k] == parts[i + k]
    return found, same


def compare(xml_path, pdf_path):
    xt, xp, xe, xh = read(xml_path)
    pt, pp, pe, ph = read(pdf_path)
    blocks = difflib.SequenceMatcher(None, xt, pt, autojunk=False).get_matching_blocks()
    pairs = [(b.a + k, b.b + k) for b in blocks for k in range(b.size)]
    out = dict(xml_words=len(xt), pdf_words=len(pt), matched=len(pairs))
    out["text_recall"] = len(pairs) / len(xt) if xt else ""
    out["text_precision"] = len(pairs) / len(pt) if pt else ""
    out["body_recall"] = covered(xt, xp, pt)
    out["body_precision"] = covered(pt, pp, xt)
    # Parts are compared without order too: tables and figures sit in other
    # places in the two texts, which breaks an ordered alignment of whole
    # sections. A word is matched when a run of NGRAM words around it is in
    # the other text, and agrees when that run stands there in the same part
    # at least once: statements often repeat a phrase ("reviewed and edited
    # the manuscript"), so no single place of a run is taken as the match.
    x_found, x_same = same_part(xt, xp, pt, pp)
    _, p_same = same_part(pt, pp, xt, xp)
    out["part_agreement"] = sum(x_same) / sum(x_found) if any(x_found) else ""
    for p in PARTS:
        xcount, pcount = xp.count(p), pp.count(p)
        out[f"xml_{p}_words"] = xcount
        out[f"pdf_{p}_words"] = pcount
        out[f"part_recall_{p}"] = (sum(s for s, q in zip(x_same, xp) if q == p) / xcount
                                   if xcount else "")
        out[f"part_precision_{p}"] = (sum(s for s, q in zip(p_same, pp) if q == p) / pcount
                                      if pcount else "")
    out["methods_xml"] = "yes" if "methods" in xp else "no"
    out["methods_pdf"] = "yes" if "methods" in pp else "no"
    # Sentence ends, counted only inside matched blocks (not at their last
    # word, where the texts part anyway).
    inner = {i: j for b in blocks for i, j in
             ((b.a + k, b.b + k) for k in range(b.size - 1))}
    xends = {i for i in xe if i in inner and xp[i] in BODY}
    pends = {i for i, j in inner.items() if j in pe and xp[i] in BODY}
    hit = len(xends & pends)
    if not (pends or xends):
        # no sentence end inside matched text (e.g. a scanned PDF): not
        # measured, rather than a perfect score
        out["sentence_f1"] = ""
    else:
        prec = hit / len(pends) if pends else 1.0
        rec = hit / len(xends) if xends else 1.0
        out["sentence_f1"] = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    out["xml_headings"] = len(xh)
    body_headings = {h for h, part in xh.items() if part not in NOT_HEADINGS}
    out["headings_found"] = (len(body_headings & ph.keys()) / len(body_headings)
                             if body_headings else "")
    return out


def pdf_maker(path, field):
    """The program that made a PDF (its Creator or Producer), shortened to
    the name before the first version number or ";" ("Adobe InDesign",
    "pdfTeX"); "" if the file or the field is missing, "(unreadable)" if
    pdfium cannot open it."""
    if not path.exists():
        return ""
    import pypdfium2 as pdfium
    try:
        pdf = pdfium.PdfDocument(str(path))
    except Exception:       # a damaged PDF: no maker, the summary goes on
        return "(unreadable)"
    try:
        value = pdf.get_metadata_dict().get(field.capitalize(), "") or ""
    except Exception:       # damaged metadata: no maker, the summary goes on
        value = ""
    finally:
        pdf.close()
    return short_maker(value)


def short_maker(value):
    """A PDF's Creator or Producer without versions: "Adobe InDesign 15.1
    (Windows)" and "Adobe InDesign CS5.5" -> "Adobe InDesign",
    "pdfTeX-1.40.21" -> "pdfTeX"."""
    name = re.split(r"[;(]|\s+(?=[vV]?\d)|\s+(?:CS|CC)(?:\d|\b)|-(?=\d)", value, maxsplit=1)[0]
    return name.strip()


def summary(rows, label):
    print(f"\n{label}: {len(rows)} papers")
    keys = ["body_recall", "body_precision", "text_recall", "text_precision", "part_agreement", "sentence_f1",
            "headings_found"] + [f"part_{k}_{p}" for p in POOLED
                                 for k in ("recall", "precision")]
    for k in keys:
        vals = [r[k] for r in rows if r[k] != ""]
        if vals:
            print(f"  {k:26s} median {statistics.median(vals):.3f}  mean {statistics.mean(vals):.3f}"
                  f"  under 0.9: {sum(v < 0.9 for v in vals)}/{len(vals)}")
    for p in POOLED:
        xml = sum(r[f"xml_{p}_words"] for r in rows)
        pdf = sum(r[f"pdf_{p}_words"] for r in rows)
        rec = sum((r[f"part_recall_{p}"] or 0) * r[f"xml_{p}_words"] for r in rows)
        prec = sum((r[f"part_precision_{p}"] or 0) * r[f"pdf_{p}_words"] for r in rows)
        if xml and pdf:
            print(f"  {p} pooled over words: recall {rec / xml:.3f}  precision {prec / pdf:.3f}")
    both = sum(r["methods_xml"] == r["methods_pdf"] == "yes" for r in rows)
    print(f"  methods part in both {both}; XML only "
          f"{sum(r['methods_xml'] == 'yes' and r['methods_pdf'] == 'no' for r in rows)}; PDF only "
          f"{sum(r['methods_xml'] == 'no' and r['methods_pdf'] == 'yes' for r in rows)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("xml_run")
    ap.add_argument("pdf_run")
    ap.add_argument("--out", required=True)
    grouping = ap.add_mutually_exclusive_group()
    grouping.add_argument("--by", nargs=2, metavar=("PAPERS_CSV", "COLUMN"),
                    help="a CSV with paper_id and a column to group the summary by")
    grouping.add_argument("--pdf-group", nargs=2, metavar=("PDF_FOLDER", "FIELD"),
                    help="group the summary by the program that made each PDF "
                         "(FIELD: creator or producer)")
    a = ap.parse_args(argv)
    rows = []
    for x in sorted(Path(a.xml_run, "sentences").glob("*.csv")):
        p = Path(a.pdf_run, "sentences", x.name)
        if not p.exists():
            continue
        rows.append(dict(paper_id=x.stem, **compare(x, p)))
    if not rows:
        sys.exit("no paper has both a XML and a PDF sentences file")
    group = {}
    by = None
    if a.by:
        with open(a.by[0], encoding="utf-8-sig", newline="") as f:
            group = {r["paper_id"]: r.get(a.by[1], "") for r in csv.DictReader(f)}
        by = a.by[1]
    elif a.pdf_group:
        if a.pdf_group[1] not in ("creator", "producer"):
            sys.exit("--pdf-group FIELD must be creator or producer")
        by = "pdf_" + a.pdf_group[1]
        group = {r["paper_id"]: pdf_maker(Path(a.pdf_group[0], r["paper_id"] + ".pdf"),
                                          a.pdf_group[1]) for r in rows}
    if by:
        for r in rows:
            r[by] = group.get(r["paper_id"], "")
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary(rows, "all")
    if by:
        groups = defaultdict(list)
        for r in rows:
            groups[r[by]].append(r)
        for g, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            summary(rs, g or "(none)")


if __name__ == "__main__":
    main()
