"""Checks for `methodtrace agree`: how far people agree, and the file in
which they settle the rest. The page for that: tests/annotate_browser.js."""
import contextlib
import csv
import io
import random
import statistics
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "annotation")]
import agree  # noqa: E402
import annotate  # noqa: E402
import compare  # noqa: E402
import upgrade_workbook  # noqa: E402
from ppi import exact  # noqa: E402
from records import CSV_COLUMNS, FILLED, RecordsFile, decision_columns  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


def close(a, b, tol=1e-4):
    return abs(float(a) - b) < tol


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def run(main, *args):
    """(what it printed, its exit message or None)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            main([str(a) for a in args])
        except SystemExit as e:
            return out.getvalue(), str(e.code)
    return out.getvalue(), None


# --- the numbers ---
# 20 both yes, 5 and 10 one only, 15 both no: observed 0.7, expected 0.5
got = agree.kappa(20, 5, 10, 15)
check("kappa: 0.7 observed and 0.5 by chance make 0.4", close(got[0], 0.4), got)
check("kappa: its interval has the value inside, and is not that without the 1/2",
      got[1] < 0.4 < got[2] and close(got[1], 0.1384) and close(got[2], 0.6308), got)
check("kappa: one of the two said yes to all: no more than chance", close(agree.kappa(8, 2, 0, 0)[0], 0))
check("kappa: both gave one and the same answer everywhere: none", agree.kappa(10, 0, 0, 0) is None and agree.kappa(0, 0, 0, 0) is None)
got = agree.kappa(3, 0, 0, 97)
check("kappa: full agreement on a rare item is 1, with an interval that is not", got[0] == got[2] == 1 and got[1] < 0.9, got)
# Krippendorff's (2011) example of two observers and ten units with yes / no: 0.095
got = agree.alpha({(2, 2): 1, (2, 1): 4, (2, 0): 5})
check("alpha: the example of Krippendorff", close(got[0], 0.0952), got)
# three people, 6 + 2 papers all alike, one paper 2 to 1, one 1 to 1 with a person missing, one with a single answer:
# answers 29, yes 18 + 2 + 1 = 21, no 8, d = 2 x 2 x 1 / 2 + 2 x 1 x 1 / 1 = 4
papers = {(3, 3): 6, (3, 0): 2, (3, 2): 1, (2, 1): 1}
got = agree.alpha({**papers, (1, 1): 9})
check("alpha: with people missing, a single answer counts for nothing", close(got[0], 1 - 28 * 4 / (2 * 21 * 8)) and got == agree.alpha(papers), got)
check("alpha: the same answer everywhere: none", agree.alpha({(3, 3): 9}) is None and agree.alpha({}) is None)
check("alpha: two people who say yes equally often have the interval of kappa", all(
    close(x, y, 1e-9) for x, y in zip(agree.alpha({(2, 2): 20, (2, 1): 14, (2, 0): 16})[1:], agree.kappa(20, 7, 7, 16)[1:])))
got = agree.alpha({(3, 3): 3, (3, 0): 97})
check("alpha: full agreement on a rare item is 1, with an interval that is not", got[0] == got[2] == 1 and got[1] < 0.9, got)
check("agreement on one answer: 2 x 6 / (2 x 6 + 4), and none without that answer",
      close(agree.specific(6, 4)[0], 0.75) and close(agree.specific(6, 4)[1], 2 * exact(6, 10)[0] / (1 + exact(6, 10)[0]))
      and agree.specific(0, 0) is None)

# the intervals hold the true values. Two people with 10% and 20% errors on a trait of 15% of the papers; of a third
# person, with 10% errors, a third of the answers is missing
random.seed(5)
wrong = (0.1, 0.2, 0.1)


def true_shares(people):
    """{answers of these people: probability}"""
    out = {}
    for trait, share in ((True, 0.15), (False, 0.85)):
        for n in range(2 ** len(people)):
            said, p = tuple(bool(n >> k & 1) for k in range(len(people))), share
            for k, s in zip(people, said):
                p *= 1 - wrong[k] if s == trait else wrong[k]
            out[said] = out.get(said, 0) + p
    return out


two = true_shares((0, 1))
first, second = (sum(p for s, p in two.items() if s[k]) for k in (0, 1))
true_kappa = 1 - (two[True, False] + two[False, True]) / (first * (1 - second) + second * (1 - first))
# alpha: a paper has 3 answers with chance 2/3, else 2; differences and answers per paper, on average
mean = dict(m=2 + 2 / 3, y=0.0, d=0.0)
for people, share in (((0, 1, 2), 2 / 3), ((0, 1), 1 / 3)):
    for said, p in true_shares(people).items():
        m, y = len(said), sum(said)
        mean["y"] += share * p * y
        mean["d"] += share * p * 2 * y * (m - y) / (m - 1)
true_alpha = 1 - mean["d"] * mean["m"] / (2 * mean["y"] * (mean["m"] - mean["y"]))
held, found, widths = [0, 0], ([], []), [0.0, 0.0]
for _ in range(600):
    cells, papers = [0, 0, 0, 0], {}
    for _ in range(60):
        trait = random.random() < 0.15
        said = [trait != (random.random() < w) for w in wrong]
        cells[(not said[0]) * 2 + (not said[1])] += 1
        if random.random() < 1 / 3:
            said.pop()
        key = len(said), sum(said)
        papers[key] = papers.get(key, 0) + 1
    for n, (got, true) in enumerate(((agree.kappa(*cells), true_kappa), (agree.alpha(papers), true_alpha))):
        held[n] += got[1] <= true <= got[2]
        found[n].append(got[0])
        widths[n] += (got[2] - got[1]) / 600
check("the 95% intervals of kappa and alpha hold the true value in about 95% of 600 samples", min(held) >= 552, held)
spread = [2 * 1.96 * statistics.stdev(x) for x in found]
check("... and are not much wider than the values found in these samples are spread", all(w < 1.15 * s for w, s in zip(widths, spread)), (widths, spread))

row = agree.pair_row([(True, True)] * 6 + [(True, False)] * 3 + [(False, True)] + [(False, False)] * 10 + [(None, True), (False, None)])
check("two people: the counts, and unclear apart",
      [row[c] for c in ("judged", "unclear_or_na", "papers", "both_yes", "first_only", "second_only", "both_no")] == [22, 2, 20, 6, 3, 1, 10]
      and close(row["agreement"][0], 0.8) and row["agreement"][1:] == exact(16, 20), row)
# all: (T T T) 3 pairs alike, (T T F) 1 alike and 2 not, (F F) 1 alike, (T unclear F) 1 not
row = agree.all_row([[True, True, True], [True, True, False], [False, False], [True, None, False], [None, True]])
check("all people: the agreement of the pairs of answers, without an interval",
      (row["judged"], row["unclear_or_na"], row["papers"]) == (5, 2, 4) and close(row["agreement"][0], 5 / 8)
      and close(row["agreement_yes"][0], 8 / 11) and close(row["agreement_no"][0], 2 / 5) and len(row["agreement"]) == 1, row)

check("no answer of anybody is final only when all say that the paper is not eligible",
      agree.settle([None, None]) == ("discussion", None) and agree.settle([None, None], asked=False) == ("agreement", None))

SPEC = {"version": "1.0", "items": [
    dict(id="target", group="who", label="The paper is a trial", reported_if="It is one.", not_if="", status="active", eligibility=True),
    dict(id="cup", group="what", label="Cups", reported_if="They are named.", not_if="", status="active", match={"dimension": "cups"}),
    dict(id="sieve", group="tools", label="Sieve software", reported_if="It is named.", not_if="", status="active",
         match={"dimension": "software", "use": "sieving"})]}
IDS = [i["id"] for i in SPEC["items"]]


def write(tmp, name, answers, spec="own.yaml", papers="papers"):
    """A file of annotate: answers = {paper: "answer answer answer"}; "yes+" is yes with the use stated, "-" none."""
    path = tmp / f"{name}.csv"
    items, whole = annotate.load_items(tmp / spec)
    rows = annotate.new_rows([(p, tmp / papers / f"{p}.xml") for p in answers], items, path, str(tmp / spec), whole["version"])
    records = RecordsFile(path, rows)
    for paper, said in answers.items():
        for item, value in zip(IDS, said.split()):
            if value != "-":
                more = {"use_basis": "stated"} if value == "yes+" else {}
                if value.startswith("yes") and name != "AB":
                    more.update(section="Brewing", evidence_note=f"{item} by {name}")
                records.save(paper, item, dict(more, reported=value.strip("+")), name, "2026-12-01T00:00:00Z")
    return path


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "papers").mkdir()
    for k in range(1, 9):
        (tmp / "papers" / f"p{k}.xml").write_text(f"<article><body><p>Tea {k}.</p></body></article>", encoding="utf-8")
    (tmp / "own.yaml").write_text(yaml.safe_dump(SPEC), encoding="utf-8")
    #                          both     cup differs  not eligible  eligible differs  use differs    unclear      one person        nobody
    ab = write(tmp, "AB", dict(p1="yes yes no", p2="yes yes no", p3="no - -", p4="yes yes yes", p5="yes no yes+", p6="yes unclear no", p7="yes unclear no", p8="- - -"))
    cd = write(tmp, "CD", dict(p1="yes yes no", p2="yes no no", p3="no yes -", p4="no - -", p5="yes no yes", p6="yes unclear no", p8="- - -"))
    before = ab.read_bytes(), cd.read_bytes()
    said, stop = run(agree.main, ab, cd, "--out", tmp / "a.csv", "--final", tmp / "out" / "final.csv")
    rows = {(r["item_id"], r["mode"]): r for r in read(tmp / "a.csv")}
    check("agree: a row for each item, tool items strict too", stop is None and list(rows) == [
        ("target", "all"), ("cup", "all"), ("sieve", "lenient"), ("sieve", "strict")] and all(r["people"] == "AB, CD" for r in rows.values()), (said, stop))
    counts = {k: [r[c] for c in ("judged", "unclear_or_na", "papers", "both_yes", "first_only", "second_only", "both_no")] for k, r in rows.items()}
    check("agree: counts of the papers both judged; the other items only where both say eligible", counts == {
        ("target", "all"): ["6", "0", "6", "4", "1", "0", "1"], ("cup", "all"): ["4", "1", "3", "1", "1", "0", "1"],
        ("sieve", "lenient"): ["4", "0", "4", "1", "0", "0", "3"], ("sieve", "strict"): ["4", "0", "4", "0", "1", "0", "3"]}, counts)
    check("agree: it says who judged how many", "AB 7, CD 6; by two or more: 6." in said, said)
    final = read(tmp / "out" / "final.csv")
    at = {(r["paper_id"], r["item_id"]): r for r in final}
    check("final: the papers somebody judged, in their order", list(dict.fromkeys(r["paper_id"] for r in final)) == [f"p{k}" for k in range(1, 8)])
    ways = {p: [at[p, i]["settled_by"] for i in IDS] for p in dict.fromkeys(r["paper_id"] for r in final)}
    A, D, O = "agreement", "discussion", "one person"
    check("final: how each answer became final", ways == dict(p1=[A, A, A], p2=[A, D, A], p3=[A, A, A], p4=[D, D, D], p5=[A, A, D], p6=[A, D, A], p7=[O, O, O]), ways)
    check("final: what all gave is filled in, what is open is empty", [at["p2", i]["reported"] for i in IDS] == ["yes", "", "no"]
          and [at["p7", i]["reported"] for i in IDS] == ["yes", "unclear", "no"] and at["p3", "cup"]["reported"] == "")
    check("final: the evidence of the one who gave some", at["p1", "cup"]["evidence_note"] == "cup by CD" and at["p1", "cup"]["annotator"] == "AB + CD"
          and at["p7", "target"]["annotator"] == "AB" and at["p2", "cup"]["annotator"] == "" == at["p2", "cup"]["saved_at"], at["p1", "cup"])
    check("final: what each had said stands beside it", (at["p2", "cup"]["person1_annotator"], at["p2", "cup"]["person1_reported"], at["p2", "cup"]["person2_annotator"],
          at["p2", "cup"]["person2_reported"]) == ("AB", "yes", "CD", "no") and at["p5", "sieve"]["person1_use_basis"] == "stated"
          and at["p5", "sieve"]["person2_evidence_note"] == "sieve by CD", at["p2", "cup"])
    check("final: the paper is found from the folder of the new file", at["p1", "cup"]["file"] == "../papers/p1.xml", at["p1", "cup"]["file"])
    check("agree: what is left to settle, a dispute on eligibility as one", "To settle: 4 answers in 4 papers." in said
          and f"methodtrace annotate {tmp / 'out' / 'final.csv'} --annotator \"AB + CD\"" in said, said)
    check("the files of the two are as they were", (ab.read_bytes(), cd.read_bytes()) == before)

    # the page and compare
    job = annotate.go_on(type("Options", (), dict(records=str(tmp / "out" / "final.csv"), items=None, annotator="AB + CD", folder=None))())
    data = job.data()
    check("the page is told the names and what each had said", data["decide"]["names"] == ["AB", "CD"]
          and data["decide"]["papers"]["p2"]["cup"] == {"settled_by": D, "said": [{"reported": "yes"}, {"reported": "no"}]}, data["decide"]["papers"]["p2"])
    job.save({"paper": "p2", "item": "cup", "values": {"reported": "no", "comment": "a mug"}})
    after = {(r["paper_id"], r["item_id"]): r for r in read(tmp / "out" / "final.csv")}
    check("a final answer is saved beside those of the two", (after["p2", "cup"]["reported"], after["p2", "cup"]["annotator"], after["p2", "cup"]["person1_reported"])
          == ("no", "AB + CD", "yes") and {k: r for k, r in after.items() if k != ("p2", "cup")} == {k: r for k, r in at.items() if k != ("p2", "cup")})
    task = annotate.task(job, "x.csv")
    check("the page as a file has the answers that are final, not those given on the page", task["records"] == {} and "cup" not in task["final"]["p2"]
          and task["final"]["p1"]["cup"]["values"]["reported"] == "yes" and task["final"]["p1"]["cup"]["annotator"] == "AB + CD"
          and task["columns"] == CSV_COLUMNS + decision_columns(2), task["final"]["p2"])
    for p in ("p1", "p2"):
        (tmp / f"{p}.csv").write_text("paper_id\n", encoding="utf-8")
    said, stop = run(compare.main, tmp / "out" / "final.csv", tmp / "p1.csv", "--items", tmp / "own.yaml", "--reference-table", tmp / "ref.csv")
    check("compare writes no reference while answers are not settled", "5 answers in 3 papers are not settled yet" in (stop or "")
          and "--allow-unsettled" in stop and not (tmp / "ref.csv").exists(), (said, stop))
    stops = {}
    for option in ("--results", "--pair-errors", "--group-results"):
        more = ["--by", "year", "--groups", tmp / "years.csv"] if option == "--group-results" else []
        (tmp / "years.csv").write_text("paper_id,year\np1,2020\np2,2021\np3,2021\np4,2020\n", encoding="utf-8")
        stops[option] = [run(compare.main, tmp / "out" / "final.csv", tmp / "p1.csv", "--items", tmp / "own.yaml", option, tmp / "no.csv", *more)[1] or "", (tmp / "no.csv").exists()]
    check("... nor the errors of the tool that map corrects rates with", all("not settled yet" in s and not there for s, there in stops.values()), stops)
    # "discussion" as a spreadsheet or a person may have changed it
    changed = (tmp / "out" / "final.csv").read_text(encoding="utf-8-sig").replace(",discussion,", ", Discussion ,")
    (tmp / "changed.csv").write_text(changed, encoding="utf-8-sig")
    _, stop = run(compare.main, tmp / "changed.csv", tmp / "p1.csv", "--items", tmp / "own.yaml", "--reference-table", tmp / "ref.csv")
    check("... nor when the word is written otherwise", " Discussion " in changed and "5 answers in 3 papers are not settled yet" in (stop or ""), stop)
    check("... and the page knows it", "cup" not in annotate.task(annotate.go_on(type("Options", (), dict(
        records=str(tmp / "changed.csv"), items=None, annotator="AB + CD", folder=None))()), "x.csv")["final"]["p2"])
    said, stop = run(compare.main, tmp / "out" / "final.csv", tmp / "p1.csv", "--items", tmp / "own.yaml", "--reference-table", tmp / "ref.csv", "--allow-unsettled")
    check("compare takes the final file and says what is not settled (eligibility first)", stop is None
          and "5 answers in 3 papers are not settled yet" in said, (said, stop))
    check("... and the reference values are the final ones", [(r["paper_id"], r["target"], r["cup"]) for r in read(tmp / "ref.csv")][:3]
          == [("p1", "1", "1"), ("p2", "1", "0"), ("p3", "0", "")], read(tmp / "ref.csv")[:3])
    job.save({"paper": "p4", "item": "target", "values": {"reported": "no"}})
    said, stop = run(compare.main, tmp / "out" / "final.csv", tmp / "p1.csv", "--items", tmp / "own.yaml")
    check("... a paper that is not eligible has nothing left to settle", "2 answers in 2 papers are not settled yet" in said, said)
    said, stop = run(upgrade_workbook.main, tmp / "out" / "final.csv", tmp / "up.csv", "--items", tmp / "own.yaml")
    check("final answers are not moved to other items", "holds final answers" in (stop or "") and not (tmp / "up.csv").exists(), stop)

    # three people
    ef = write(tmp, "EF", dict(p2="yes yes no", p5="yes no yes+", p7="yes yes no"))
    said, stop = run(agree.main, ab, cd, ef, "--out", tmp / "b.csv", "--final", tmp / "three.csv")
    cup = [r for r in read(tmp / "b.csv") if r["item_id"] == "cup"]
    check("three people: all of them first, then each two", [r["people"] for r in cup] == ["all", "AB, CD", "AB, EF", "CD, EF"], cup)
    # cup, yes or no: p1 yes yes; p2 yes no yes; p5 no no no: 8 answers, 4 yes, 4 no, d = 2
    check("three people: alpha of all, and no kappa", close(cup[0]["alpha"], 1 - 7 * 2 / (2 * 4 * 4)) and cup[0]["kappa"] == "" != cup[1]["kappa"]
          and (cup[0]["judged"], cup[0]["unclear_or_na"], cup[0]["papers"]) == ("5", "2", "3"), cup[0])
    at = {(r["paper_id"], r["item_id"]): r for r in read(tmp / "three.csv")}
    check("three people: two against one is not final", at["p2", "cup"]["settled_by"] == D and at["p2", "cup"]["reported"] == ""
          and [at["p2", "cup"][f"person{n}_reported"] for n in (1, 2, 3)] == ["yes", "no", "yes"], at["p2", "cup"])
    check("three people: those who did not judge the paper do not count", at["p1", "cup"]["settled_by"] == A and at["p1", "cup"]["person3_reported"] == ""
          and at["p7", "sieve"]["settled_by"] == A and at["p7", "sieve"]["annotator"] == "AB + EF", at["p7", "sieve"])
    check("three people: read again with all columns", RecordsFile(tmp / "three.csv").columns == CSV_COLUMNS + decision_columns(3)
          and len(decision_columns(3)) == 1 + 3 * (1 + len(FILLED)))
    check("three people: alpha in the table printed", " alpha " in said and "kappa" not in said, said)

    # an answer that the only one who judged the paper left out
    said, stop = run(agree.main, ab, write(tmp, "MN", dict(p1="yes yes no", p8="yes - no")), "--final", tmp / "gap.csv")
    gap = {r["item_id"]: (r["settled_by"], r["reported"]) for r in read(tmp / "gap.csv") if r["paper_id"] == "p8"}
    check("an answer left out by the only one who judged the paper is to settle, too", gap == {
        "target": (O, "yes"), "cup": (D, ""), "sieve": (O, "no")} and "To settle: 1 answers in 1 papers." in said, (gap, said))

    # two files with one name in them
    same = [tmp / "first.csv", tmp / "second.csv"]
    for path in same:
        path.write_text(ab.read_text(encoding="utf-8"), encoding="utf-8")
    judges = agree.load(same, tmp / "own.yaml", [])[0]
    check("two people with the same name: both go by their files", [j.name for j in judges] == ["first", "second"], [j.name for j in judges])

    # what is refused, and what is warned of
    for name, args, words in (
            ("one file", [ab], "two or more"), ("the same file twice", [ab, ab], "the same file twice"),
            ("a file of final answers", [ab, tmp / "three.csv"], "holds final answers"),
            ("a final file that is there", [ab, cd, "--final", tmp / "three.csv"], "exists already"),
            ("--folder without --final", [ab, cd, "--folder", tmp], "goes with --final"),
            ("a final file that is no CSV", [ab, cd, "--final", tmp / "x.xlsx"], "must be a .csv"),
            ("no paper in common", [ab, write(tmp, "GH", dict(p8="yes no no"))], "No paper was judged by two people")):
        said, stop = run(agree.main, *args)
        check(f"refused: {name}", stop is not None and words in said + stop, (said, stop))
    fewer = dict(SPEC, items=SPEC["items"][:2])
    (tmp / "fewer.yaml").write_text(yaml.safe_dump(fewer), encoding="utf-8")
    said, stop = run(agree.main, ab, write(tmp, "IJ", dict(p1="yes yes"), "fewer.yaml"))
    check("refused: other items", "do not have the same items (sieve)" in (stop or ""), stop)
    SPEC["items"][1]["reported_if"] = "A cup or a mug is named."
    (tmp / "own2.yaml").write_text(yaml.safe_dump(SPEC), encoding="utf-8")
    (tmp / "other").mkdir()
    for k in (1, 2):
        (tmp / "other" / f"p{k}.xml").write_text("<article/>", encoding="utf-8")
    kl = write(tmp, "KL", dict(p1="yes yes no", p2="yes yes no"), "own2.yaml", "other")
    said, stop = run(agree.main, ab, kl)
    check("warned of: other definitions and other files", stop is None and "different definitions of cup:" in said
          and "p1: the people were given different files" in said, said)

    # files without the folder of the papers, as the page without Python saves them
    (tmp / "sent").mkdir()
    for path in (ab, cd):
        rows = read(path)
        with open(tmp / "sent" / path.name, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            w.writeheader()
            w.writerows(dict(r, file=Path(r["file"]).name, annotator="" if path == ab else r["annotator"]) for r in rows)
    said, stop = run(agree.main, tmp / "sent" / "AB.csv", tmp / "sent" / "CD.csv", "--final", tmp / "sent" / "final.csv", "--folder", tmp / "papers")
    got = read(tmp / "sent" / "final.csv")[0]
    check("--folder: the papers are found by name; a file without a name is called after itself", got["file"] == "../papers/p1.xml"
          and got["person1_annotator"] == "AB", (stop, got["file"]))

    one = type("One", (), dict(path=tmp / "none" / "x.csv", records={"old-p1": {"cup": {"file": "p1.xml"}}, "p2": {"cup": {"file": ""}},
                                                                     "gone": {"cup": {"file": "gone.xml"}}}))
    check("--folder: a paper is found by its name or by its id", agree.find_papers([one], str(tmp / "papers"))
          == {"old-p1": tmp / "papers" / "p1.xml", "p2": tmp / "papers" / "p2.xml"})

    # a workbook and a CSV
    try:
        import openpyxl  # noqa: F401
        from make_workbook import make_workbook
    except ImportError:
        pass
    else:
        book = tmp / "mn.xlsx"
        make_workbook(book, ["p1", "p2"], items_path=tmp / "own.yaml")
        wb = openpyxl.load_workbook(book)
        head = [c.value for c in wb["Records"][1]]
        for r in wb["Records"].iter_rows(min_row=2):
            r[head.index("reported")].value = {"target": "Yes ", "cup": "no", "sieve": "no"}[r[1].value]
            r[head.index("page")].value = 3
        wb.save(book)
        said, stop = run(agree.main, book, ab, "--items", tmp / "own.yaml", "--final", tmp / "book.csv", "--folder", tmp / "papers")
        got = read(tmp / "book.csv")
        check("a workbook and a CSV", stop is None and "mn 2, AB 7; by two or more: 2." in said and (got[0]["page"], got[0]["file"], got[0]["reported"])
              == ("3", "papers/p1.xml", "yes") and got[1]["settled_by"] == D, (said, stop, got[:2]))
        second = tmp / "op.xlsx"
        second.write_bytes(book.read_bytes())
        said, stop = run(agree.main, book, second, "--items", tmp / "own.yaml", "--final", tmp / "books.csv")
        job = annotate.go_on(type("Options", (), dict(records=str(tmp / "books.csv"), items=str(tmp / "own.yaml"), annotator="", folder=str(tmp / "papers")))())
        check("two workbooks, settled without --folder: annotate --folder finds the papers", stop is None and {r["file"] for r in read(tmp / "books.csv")} == {""}
              and [p["file"] for p in job.data()["papers"]] == ["p1.xml", "p2.xml"], (said, stop, job.data()["papers"]))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
