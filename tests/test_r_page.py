"""The R code of docs/r.md, run as it stands on made-up papers. It needs R
with the package jsonlite; without them it is skipped, but not with
REQUIRE_R=1 (GitHub Actions has a job with both)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import make_layout_pdf  # noqa: E402

RSCRIPT = shutil.which("Rscript")
ready = RSCRIPT and os.name == "posix" and subprocess.run(
    [RSCRIPT, "-e", "library(jsonlite)"], capture_output=True).returncode == 0
if not ready:
    required = os.environ.get("REQUIRE_R") == "1"
    print("R with the package jsonlite is not there" if required else "skip: R with the package jsonlite is not there")
    print("0/0 passed")
    sys.exit(1 if required else 0)

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


HALLS = """<article><front><article-meta><title-group><article-title>Halls</article-title></title-group>
</article-meta></front><body>
<sec><title>Methods</title><sec><title>Interviews</title><p>Two authors coded the café talks in NVivo.
The fit was good (R<sup>2</sup> = 0.82).</p>
<table-wrap><label>Table 1</label><caption><p>Keepers by hall.</p></caption>
<table><thead><tr><th rowspan="2">Hall</th><th colspan="2">Keepers</th></tr><tr><th>Day</th><th>Night</th></tr></thead>
<tbody><tr><td>North</td><td>1.10</td><td>NA</td></tr></tbody></table></table-wrap>
<table-wrap><label>Table 2</label><caption><p>A picture.</p></caption><graphic/></table-wrap></sec></sec>
<sec><title>Results</title><p>One person spoke of NVivo.</p></sec></body></article>"""
LETTER = """<article><front><article-meta><title-group><article-title>A letter</article-title></title-group>
</article-meta></front><body><sec><title>Opening</title><p>Halls matter.</p></sec></body></article>"""
COUNT = [("text", 72, 780, 14, "A study of doors", "bold"), ("text", 72, 750, 11, "Methods", "bold"),
         ("text", 72, 734, 10, "We counted the doors of each hall for one year in the north."),
         ("text", 72, 720, 10, "The counts were made by one person who knew all of the halls."),
         ("text", 72, 690, 9, "Table 1. Doors by hall"), ("rect", 72, 684, 300, 0)] + [
    ("text", x, 672 - 14 * k, 9, t) for k, row in enumerate(
        [("Hall", "Day", "Night"), ("North", "31", "12"), ("South", "44", "25"), ("West", "58", "37")])
    for x, t in zip((72, 200, 300), row)] + [("rect", 72, 668, 300, 0), ("rect", 72, 624, 300, 0)]

page = (ROOT / "docs" / "r.md").read_text(encoding="utf-8")
blocks = re.findall(r"^```r\n(.*?)^```", page, re.S | re.M)
# what the code of the page leaves behind, written for the checks below
AFTER = """
keep <- function(x) lapply(x, function(v) ifelse(is.na(v), "<NA>", as.character(v)))
all_ids <- sort(unique(sentences$paper_id))
jsonlite::write_json(list(
  about = keep(about), sentences = keep(sentences), items = keep(items), ids = all_ids,
  cells = if (is.null(cells)) list() else keep(cells[c("paper_id", "table", "level", "row", "col", "header", "row_label", "text")]),
  grid = if (is.null(cells)) list() else as_grid(subset(cells, paper_id == "halls")),
  evidence = names(evidence),
  spans = if (exists("as_grid")) as_grid(data.frame(
    row = c(1, 2), col = c(1, 1), row_span = c(1, 2), col_span = c(3, 1), text = c("All", "North"))) else list()), "after.json", auto_unbox = TRUE)
"""


def run_page(d, code):
    """The page's code in folder d, with `methodtrace` as a command of this repository."""
    (d / "bin").mkdir()
    command = d / "bin" / "methodtrace"
    command.write_text(f'#!/bin/sh\nexec "{sys.executable}" -B "{ROOT / "src" / "cli.py"}" "$@"\n', encoding="utf-8")
    command.chmod(0o755)
    (d / "page.R").write_text(code, encoding="utf-8")
    return subprocess.run([RSCRIPT, "page.R"], cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=100,
                          env=dict(os.environ, PATH=f"{d / 'bin'}{os.pathsep}{os.environ['PATH']}", LC_ALL="C.UTF-8"))


def rows(table, *names):
    return list(zip(*(table[n] for n in names)))


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp) / "all"
    (d / "papers").mkdir(parents=True)
    (d / "papers" / "halls.xml").write_text(HALLS, encoding="utf-8")
    (d / "papers" / "0123.xml").write_text(LETTER, encoding="utf-8")
    (d / "papers" / "broken.pdf").write_text("no PDF", encoding="utf-8")
    make_layout_pdf(d / "papers" / "doors.pdf", [COUNT])
    done = run_page(d, "\n".join(blocks) + AFTER)
    check("the code of the page runs", done.returncode == 0 and len(blocks) > 5, done.stderr[-2000:])
    got = json.loads((d / "after.json").read_text(encoding="utf-8")) if done.returncode == 0 else None
    if got:
        check("papers: the one not read is there, and an id keeps its zero",
              rows(got["about"], "paper_id", "methods_found") == [
                  ("0123", "no"), ("broken", "<NA>"), ("doors", "yes"), ("halls", "yes")]
              and [e == "<NA>" for e in got["about"]["error"]] == [True, False, True, True], got["about"])
        methods = [x for x in rows(got["sentences"], "paper_id", "part", "heading", "page", "text") if x[1] == "methods"]
        check("sentences: part, heading, page (none for XML) and text", methods == [
            ("doors", "methods", "Methods", "1", "We counted the doors of each hall for one year in the north."),
            ("doors", "methods", "Methods", "1", "The counts were made by one person who knew all of the halls."),
            ("halls", "methods", "Interviews", "<NA>", "Two authors coded the café talks in NVivo."),
            ("halls", "methods", "Interviews", "<NA>", "The fit was good (R2 = 0.82).")], methods)
        check("... of every paper that was read", got["ids"] == ["0123", "doors", "halls"], got["ids"])
        cells = rows(got["cells"], "paper_id", "level", "row", "col", "header", "row_label", "text")
        check("cells of an XML table: text as printed, also 1.10 and NA",
              ("halls", "", "3", "2", "Keepers / Day", "North", "1.10") in cells
              and ("halls", "", "3", "3", "Keepers / Night", "North", "NA") in cells, cells)
        check("cells of a PDF table, with its level", ("doors", "clear", "3", "3", "Night", "South", "25") in cells, cells)
        check("a table as it was printed", got["grid"] == [
            ["Hall", "Keepers", ""], ["", "Day", "Night"], ["North", "1.10", "NA"]], got["grid"])
        check("... also when the last row and column are only in cells that span them",
              got["spans"] == [["All", "", ""], ["North", "", ""], ["", "", ""]], got["spans"])
        check("items: numbers, and none for the paper not read",
              rows(got["items"], "paper_id", "fund") == [("0123", "0"), ("broken", "<NA>"), ("doors", "0"), ("halls", "0")],
              got["items"])
        check("evidence has the columns of paper_items.csv", {"paper_id", "item_id", "evidence"} <= set(got["evidence"]), got["evidence"])
        answers = (d / "answers.csv").read_text(encoding="utf-8").replace('"', "").split()
        check("answers: 1, 0, and empty without a Methods part",
              answers == ["paper_id,two_people", "0123,", "doors,0", "halls,1"], answers)
        shown = [line for line in done.stdout.split("\n") if "NVivo" in line]
        check("the search in the Methods shows the sentence there only", len(shown) == 1 and "Two authors" in shown[0], shown)
        (d / "judged.csv").write_text("paper_id,two_people\n0123,0\ndoors,0\nhalls,1\n", encoding="utf-8")
        mapped = subprocess.run([d / "bin" / "methodtrace", "map", "answers.csv", "--reference", "judged.csv", "--out", "map"],
                                cwd=d, capture_output=True, text=True)
        check("map takes the answers written by R", mapped.returncode == 0 and (d / "map" / "rates_ppi.csv").exists(), mapped.stderr)
        # the block that calls map, which needs the judged papers
        later = [b for b in re.findall(r"^```text\n(.*?)^```", page, re.S | re.M) if "answers.csv" in b]
        read_mt = next(b for b in blocks if "read_mt <- function" in b).split("about <-")[0]
        (d / "map.R").write_text(read_mt + "\n".join(later) + "\nstopifnot(is.numeric(rates$ppi_rate) || all(is.na(rates$ppi_rate)), "
                                 "is.character(rates$item_id))\nwrite(nrow(rates), 'rates.txt')\n", encoding="utf-8")
        ran = subprocess.run([RSCRIPT, "map.R"], cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=100,
                             env=dict(os.environ, PATH=f"{d / 'bin'}{os.pathsep}{os.environ['PATH']}", LC_ALL="C.UTF-8"))
        check("the block that calls map runs", len(later) == 1 and ran.returncode == 0
              and (d / "rates.txt").read_text().strip() == "1", ran.stderr[-2000:])

    # papers from XML alone, none with a table: `cells` is NULL, as the page says,
    # so the two blocks that look into it are left out
    looks = [b for b in blocks if "subset(cells" in b]
    check("the blocks that need a table are the two expected", len(looks) == 2, looks)
    d = Path(tmp) / "few"
    (d / "papers").mkdir(parents=True)
    (d / "papers" / "letter.xml").write_text(LETTER, encoding="utf-8")
    done = run_page(d, "\n".join(b for b in blocks if b not in looks) + AFTER)
    got = json.loads((d / "after.json").read_text(encoding="utf-8")) if done.returncode == 0 else None
    check("one paper without a table or a Methods part: the code runs too",
          got and got["cells"] == [] and got["sentences"]["text"] == ["A letter", "Halls matter."],
          done.stderr[-2000:] if got is None else got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
