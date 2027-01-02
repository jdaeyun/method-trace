"""Checks for the reference standard items and the workbook maker."""
import sys
import tempfile
from pathlib import Path

import yaml
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "annotation"))
from make_workbook import make_workbook  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


TS_ITEMS = ROOT / "tests/profiles/items_ts.yaml"
items = yaml.safe_load((TS_ITEMS).read_text(encoding="utf-8"))["items"]
ids = [i["id"] for i in items]
check("item ids are unique", len(ids) == len(set(ids)), ids)
for item in items:
    missing = [f for f in ("id", "group", "label", "reported_if", "not_if", "tool_output",
                           "status") if f not in item]
    check(f"item {item.get('id')} has all fields", not missing, missing)
    check(f"item {item.get('id')} status", item.get("status") in ("active", "draft", "retired"))
    if item.get("group") == "q_markers":
        check(f"item {item.get('id')} orientation",
              item.get("orientation") in ("small_q", "big_q", "procedure"))

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "test.xlsx"
    n = make_workbook(out, ["paper-a", "paper-b"], items_path=TS_ITEMS)
    wb = load_workbook(out)
    active = [i for i in items if i["status"] != "retired"]
    check("rows = papers x items (retired items left out)", n == 2 * len(active), n)
    check("sheets", wb.sheetnames == ["How to use", "Items", "Papers", "Records", "Summary"],
          wb.sheetnames)
    guide = [c.value for c in wb["How to use"]["A"]]
    check("How to use says Authors' contributions count for checking items",
          "Authors' contributions" in guide, guide)
    records = wb["Records"]
    check("first record", [records["A2"].value, records["B2"].value] == ["paper-a", ids[0]])
    check("last record", [records.cell(row=n + 1, column=1).value,
                          records.cell(row=n + 1, column=2).value] == ["paper-b", ids[-1]])
    check("use_basis column", records["G1"].value == "use_basis", records["G1"].value)
    lists = {dv.formula1: str(dv.sqref) for dv in records.data_validations.dataValidation}
    check("use_basis choices", lists.get('"stated,context"', "").startswith("G2"), lists)
    check("analysis_step column after comment", records["L1"].value == "analysis_step",
          records["L1"].value)
    check("outside_methods column last", records["M1"].value == "outside_methods",
          records["M1"].value)
    check("analysis_step choices",
          any(f.startswith('"coding,') and q.startswith("L2") for f, q in lists.items()), lists)
    summary = wb["Summary"]
    row = ids.index("tool_analysis") + 2
    check("strict count for tool items", "stated" in str(summary.cell(row=row, column=8).value))
    row = ids.index("stage_1") + 2
    check("no strict count for other items", summary.cell(row=row, column=8).value is None)

# an items file may leave out the group of an item
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    spec = yaml.safe_load(TS_ITEMS.read_text(encoding="utf-8"))
    lone = next(i for i in spec["items"] if i["group"] != "tools")
    del lone["group"]
    (tmp / "items.yaml").write_text(yaml.safe_dump(spec), encoding="utf-8")
    make_workbook(tmp / "no_group.xlsx", ["paper-a"], items_path=tmp / "items.yaml")
    summary = load_workbook(tmp / "no_group.xlsx")["Summary"]
    row = next(r for r in summary.iter_rows(min_row=2) if r[0].value == lone["id"])
    check("an item without a group has a row and no strict count", row[7].value is None, row[7].value)

# a workbook for another items file: its own guide, no tool or analysis-step columns
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    spec = {"version": "9.9", "annotation_guide": {
        "scope": "Only the made-up part.",
        "notes": [{"label": "Extra note", "text": "Something to know."}],
        "example": {"item_id": "thing_a", "evidence_note": "Made-up reason"}},
        "items": [{"id": "thing_a", "group": "things", "label": "Thing A",
                   "reported_if": "a", "not_if": "b", "tool_output": "-", "status": "active"},
                  {"id": "thing_b", "group": "things", "label": "Thing B",
                   "reported_if": "a", "not_if": "b", "tool_output": "-", "status": "draft"}]}
    other = tmp / "items_other.yaml"
    other.write_text(yaml.safe_dump(spec), encoding="utf-8")
    n = make_workbook(tmp / "other.xlsx", ["paper-a"], items_path=other)
    wb = load_workbook(tmp / "other.xlsx")
    check("other items: rows", n == 2, n)
    names = [c.value for c in wb["Records"][1]]
    check("other items: no tool or analysis-step columns",
          not {"tool_names", "use_basis", "analysis_step"} & set(names), names)
    check("other items: outside_methods kept", names[-1] == "outside_methods", names)
    guide = {r[0]: r[1] for r in wb["How to use"].iter_rows(values_only=True) if r[0]}
    check("other items: scope from the items file", guide.get("Scope") == "Only the made-up part.",
          guide.get("Scope"))
    check("other items: extra note", guide.get("Extra note") == "Something to know.", guide)
    check("other items: no guidance for missing columns",
          not {"tool_names", "use_basis", "analysis_step", "Authors' contributions"} & set(guide),
          sorted(guide))
    check("other items: reported choices in the reported column",
          any(str(dv.sqref).startswith("E2") and "unclear" in dv.formula1
              for dv in wb["Records"].data_validations.dataValidation))
    row = [r for r in wb["How to use"].iter_rows(values_only=True) if r[1] == "example-paper"]
    check("other items: example row from the guide",
          row and "thing_a" in row[0] and "Made-up reason" in row[0], row)
    check("other items: no strict-count headers", wb["Summary"]["H1"].value is None,
          wb["Summary"]["H1"].value)
    # an upgrade keeps the filled cells in the narrower columns
    ws = wb["Records"]
    ws.cell(row=2, column=names.index("reported") + 1, value="yes")
    ws.cell(row=2, column=names.index("comment") + 1, value="my note")
    wb.save(tmp / "other.xlsx")
    spec["items"].append(dict(spec["items"][0], id="thing_c", label="Thing C"))
    other.write_text(yaml.safe_dump(spec), encoding="utf-8")
    from upgrade_workbook import upgrade as upgrade_other  # noqa: E402
    upgrade_other(tmp / "other.xlsx", tmp / "other2.xlsx", other)
    ws2 = load_workbook(tmp / "other2.xlsx")["Records"]
    rows2 = {(r[0], r[1]): r for r in ws2.iter_rows(min_row=2, values_only=True)}
    kept = rows2.get(("paper-a", "thing_a"))
    check("other items: upgrade keeps reported and comment",
          kept and kept[names.index("reported")] == "yes"
          and kept[names.index("comment")] == "my note", kept)
    check("other items: upgrade adds the new item", ("paper-a", "thing_c") in rows2)

# the TTE items file has a guide of its own
with tempfile.TemporaryDirectory() as tmp:
    make_workbook(Path(tmp) / "tte.xlsx", ["paper-a"], items_path=ROOT / "tests/profiles/items_tte.yaml")
    guide = {r[0]: r[1] for r in load_workbook(Path(tmp) / "tte.xlsx")["How to use"]
             .iter_rows(values_only=True) if r[0]}
    check("TTE workbook: scope names the protocol table", "protocol" in guide.get("Scope", ""))
    check("TTE workbook: availability section note", "Availability section" in guide)

# compare.py and upgrade_workbook.py, with made-up records and hits
import csv  # noqa: E402

from compare import compare, hits_files, read_hits, read_records  # noqa: E402
from upgrade_workbook import DroppedRows, upgrade  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    book = tmp / "filled.xlsx"
    make_workbook(book, ["paper-a", "paper-b"], items_path=TS_ITEMS)
    wb = load_workbook(book)
    ws = wb["Records"]
    filled = {("paper-a", "tool_screening"): ("yes", "stated"),
              ("paper-b", "tool_screening"): ("no", None),
              ("paper-a", "stage_1"): ("yes", None),
              ("paper-b", "stage_1"): ("yes", None),
              ("paper-a", "registration"): ("n/a", None),
              ("paper-a", "guideline_entreq"): ("Yes ", None),
              ("paper-b", "guideline_entreq"): ("maybe", None),
              ("paper-a", "confidence_cerqual"): ("no", None)}
    for r in range(2, ws.max_row + 1):
        key = (ws.cell(row=r, column=1).value, ws.cell(row=r, column=2).value)
        if key in filled:
            ws.cell(row=r, column=5, value=filled[key][0])
            ws.cell(row=r, column=7, value=filled[key][1])
    wb.save(book)

    def hits_file(name, rows):
        path = tmp / f"{name}.csv"
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["paper_id", "dimension", "item", "use",
                                              "use_basis", "part", "sentence",
                                              "negation_suspected"])
            w.writeheader()
            for row in rows:
                w.writerow({**dict(paper_id=name, part="methods", sentence="s", use="",
                                   use_basis=""), **row})
        return path

    a = hits_file("x-paper-a", [
        dict(dimension="tools", item="Covidence", use="reference_management|screening",
             use_basis="stated"),
        dict(dimension="citations", item="Thomas & Harden"),
        dict(dimension="guidelines", item="ENTREQ"),
        dict(dimension="assessments", item="GRADE-CERQual", negation_suspected="True")])
    b = hits_file("paper-b", [dict(dimension="tools", item="Rayyan", use="screening",
                                   use_basis="stated")])
    warnings = []
    records = read_records(book, warnings)
    check("reported read without case or spaces",
          records[("paper-a", "guideline_entreq")]["reported"] == "yes")
    check("value not allowed: warning, left out",
          records[("paper-b", "guideline_entreq")]["reported"] is None and len(warnings) == 1,
          warnings)
    hits = read_hits([a, b], ["paper-a", "paper-b"])
    # the hits/ folder of a run in place of its files (a long list of files is too long a command on Windows)
    runs = Path(tmp) / "run_hits"
    (runs / "empty").mkdir(parents=True)
    for name in ("b.csv", "a.csv", "notes.txt"):
        (runs / name).write_text("paper_id\n", encoding="utf-8")
    check("a folder stands for its hits files, a file for itself", hits_files([str(runs), a]) == [runs / "a.csv", runs / "b.csv", Path(a)],
          hits_files([str(runs), a]))
    try:
        hits_files([runs / "empty"])
        said = "not refused"
    except SystemExit as e:
        said = str(e)
    check("a folder without hits files is refused", "without hits files" in said, said)
    try:
        read_hits([a, b, hits_file("y-paper-b", [])], ["paper-a", "paper-b"])
        check("two hits files for one paper refused", False)
    except SystemExit:
        check("two hits files for one paper refused", True)
    check("hits files linked to papers (also with a prefix)", sorted(hits) == ["paper-a", "paper-b"])
    exact = read_hits([hits_file("paper-1", []), hits_file("sub-paper-1", [])],
                      ["paper-1", "sub-paper-1"])
    check("an exact id is taken before a prefixed one", sorted(exact) == ["paper-1", "sub-paper-1"],
          exact)
    try:
        make_workbook(tmp / "dup.xlsx", ["a", "A"], items_path=TS_ITEMS)
        check("same paper id twice refused in a workbook", False)
    except ValueError:
        check("same paper id twice refused in a workbook", True)
    results, dis = compare(records, hits, items)
    res = {(r["item_id"], r["mode"]): r for r in results}
    check("tool with several uses matches each use",
          res[("tool_screening", "lenient")]["TP"] == 1)
    check("false positive counted", res[("tool_screening", "lenient")]["FP"] == 1
          and res[("tool_screening", "lenient")]["precision"] == "0.50")
    check("missed stage counted", res[("stage_1", "all")]["FN"] == 2
          and res[("stage_1", "all")]["recall"] == "0.00")
    check("n/a rows left out", res[("registration", "all")]["n"] == 0)
    check("retired item not scored", ("cites_thomas_harden", "all") not in res)
    check("disagreements listed, strict ones too",
          sorted((d["item_id"], d["mode"]) for d in dis) == [
              ("stage_1", "all"), ("stage_1", "all"),
              ("tool_screening", "lenient"), ("tool_screening", "strict")], dis)
    check("negated row is not found", res[("confidence_cerqual", "all")]["TN"] == 1, res.get(("confidence_cerqual", "all")))
    _, dis2 = compare(records, hits, items, keep_negated=True)
    check("--keep-negated counts it", any(d["item_id"] == "confidence_cerqual" for d in dis2))
    check("ENTREQ 'Yes ' counted", res[("guideline_entreq", "all")]["TP"] == 1)
    from compare import missing_use_basis  # noqa: E402
    gaps = missing_use_basis({("p", "tool_analysis"): {"reported": "yes", "use_basis": None},
                              ("p", "tool_screening"): {"reported": "yes", "use_basis": "stated"},
                              ("p", "stage_1"): {"reported": "yes", "use_basis": None},
                              ("p", "check_selection_independent"): {"reported": "yes",
                                                                    "use_basis": None}}, items)
    check("tool item yes without use_basis warned", len(gaps) == 1 and "tool_analysis" in gaps[0],
          gaps)
    # The command itself, with --pair-errors and --out (review, December 2026:
    # the by_reference column made the CSV writer fail)
    import contextlib  # noqa: E402
    import io  # noqa: E402
    from compare import main as compare_main  # noqa: E402
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        compare_main([str(book), str(a), str(b), "--pair-errors", str(tmp / "pairs.csv"),
                      "--out", str(tmp / "dis.csv"), "--results", str(tmp / "results.csv"),
                      "--reference-table", str(tmp / "ref.csv"), "--items", str(TS_ITEMS)])
    with open(tmp / "pairs.csv", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
    check("compare --pair-errors writes its CSV, mode and by_reference included",
          header[2] == "mode" and header[-1] == "by_reference", header)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        compare_main([str(book), str(a), str(b), "--pair-errors", str(tmp / "pairs_s.csv"),
                      "--strict", "--items", str(TS_ITEMS)])
    check("compare --pair-errors --strict writes its CSV", (tmp / "pairs_s.csv").exists())
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            compare_main([str(book), str(a), "--strict", "--items", str(TS_ITEMS)])
        strict_alone = False
    except SystemExit:
        strict_alone = True
    check("compare --strict without --pair-errors is refused", strict_alone)
    from accuracy import load_accuracy  # noqa: E402
    with contextlib.redirect_stderr(io.StringIO()):     # small sample: a warning
        readable = bool(load_accuracy(tmp / "results.csv"))
    check("compare --results gives a file that --accuracy reads", readable)
    with open(tmp / "ref.csv", encoding="utf-8-sig") as f:
        ref = {r["paper_id"]: r for r in csv.DictReader(f)}
    check("reference table: one row per paper, reference values as 1 / 0 / empty",
          sorted(ref) == ["paper-a", "paper-b"]
          and ref["paper-a"]["guideline_entreq"] == "1"
          and ref["paper-b"]["guideline_entreq"] == ""
          and all(v in ("0", "1", "") for r in ref.values() for k, v in r.items()
                  if k != "paper_id"), ref)
    # --papers: a paper the batch could not read is left out (review 6)
    (tmp / "papers.csv").write_text("paper_id,error\nrun-paper-a,no text found\npaper-b,\n",
                                    encoding="utf-8")
    _out = io.StringIO()
    with contextlib.redirect_stdout(_out), contextlib.redirect_stderr(io.StringIO()):
        compare_main([str(book), str(a), str(b), "--papers", str(tmp / "papers.csv")])
    check("compare --papers leaves out unreadable papers",
          "1 papers compared" in _out.getvalue()
          and "could not read (left out): paper-a" in _out.getvalue(), _out.getvalue()[-300:])
    # --by YEAR --groups: Se / Sp per group to --group-results
    (tmp / "meta.csv").write_text("paper_id,year\nx-paper-a,2016\npaper-b,2020\n",
                                  encoding="utf-8")
    _out = io.StringIO()
    with contextlib.redirect_stdout(_out), contextlib.redirect_stderr(io.StringIO()):
        compare_main([str(book), str(a), str(b), "--by", "year", "--groups",
                      str(tmp / "meta.csv"), "--group-results", str(tmp / "groups.csv")])
    with open(tmp / "groups.csv", encoding="utf-8-sig") as f:
        grows = list(csv.DictReader(f))
    check("compare --by writes Se / Sp per group",
          {r["group"] for r in grows} == {"2016", "2020"} and "flag" in grows[0]
          and "Se / Sp by year: 2 groups" in _out.getvalue(), _out.getvalue()[-300:])
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            compare_main([str(book), str(a), str(b), "--by", "year"])
        refused = False
    except SystemExit:
        refused = True
    check("compare --by without --groups is refused", refused)

    # --supplement-hits: for items with supplements: true (PRISMA), supplement
    # rows with supplement_cue yes count; a row without the cue does not
    book2 = tmp / "prisma.xlsx"
    make_workbook(book2, ["paper-a", "paper-b"], items_path=TS_ITEMS)
    wb = load_workbook(book2)
    ws = wb["Records"]
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=2).value == "guideline_prisma":
            ws.cell(row=r, column=5,
                    value="yes" if ws.cell(row=r, column=1).value == "paper-a" else "no")
    wb.save(book2)
    supp = tmp / "supplement_hits"
    supp.mkdir()
    for name, cue in (("paper-a", "yes"), ("paper-b", "no")):
        with open(supp / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["paper_id", "dimension", "item", "part", "file",
                                              "sentence", "supplement_cue"])
            w.writeheader()
            w.writerow(dict(paper_id=name, dimension="guidelines", item="PRISMA",
                            part="supplement", file="S1.docx", sentence="s",
                            supplement_cue=cue))
    records2 = read_records(book2, [])
    text_only = {r["item_id"]: r for r in compare(records2, hits, items)[0]}
    with_supp, dis3 = compare(records2, hits, items,
                              supplements=read_hits(sorted(supp.glob("*.csv")),
                                                     ["paper-a", "paper-b"]))
    with_supp = {r["item_id"]: r for r in with_supp}
    check("compare: a supplement row with the cue counts for PRISMA, one without does not",
          (text_only["guideline_prisma"]["FN"], text_only["guideline_prisma"]["TN"]) == (1, 1)
          and (with_supp["guideline_prisma"]["TP"], with_supp["guideline_prisma"]["TN"])
          == (1, 1) and with_supp["tool_screening"] == text_only["tool_screening"],
          (text_only["guideline_prisma"], with_supp["guideline_prisma"]))
    _out = io.StringIO()
    with contextlib.redirect_stdout(_out), contextlib.redirect_stderr(io.StringIO()):
        compare_main([str(book2), str(a), str(b), "--supplement-hits", str(supp),
                      "--items", str(TS_ITEMS)])
    check("compare --supplement-hits on the command line",
          "guideline_prisma,all,2,1,0,0,1" in _out.getvalue(), _out.getvalue()[:400])

    # upgrade: change one definition and add one item
    spec = yaml.safe_load((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"))
    spec["items"][0]["reported_if"] = "Changed wording."
    spec["items"].append(dict(id="new_item", group="flags", label="New", reported_if="x",
                              not_if="", tool_output="none", status="draft"))
    new_items = tmp / "items.yaml"
    new_items.write_text(yaml.safe_dump(spec), encoding="utf-8")
    new_book = tmp / "upgraded.xlsx"
    copied, changed, added, _ = upgrade(book, new_book, items_path=new_items)
    check("upgrade copies filled rows", copied == 8, copied)
    check("upgrade finds the new item", added == ["new_item"], added)
    check("upgrade finds the changed definition", changed == [spec["items"][0]["id"]], changed)
    try:
        upgrade(book, book, items_path=new_items)
        check("same file refused", False)
    except ValueError:
        check("same file refused", True)
    try:
        upgrade(book, tmp / "new.csv", items_path=new_items)
        check("NEW that is not .xlsx refused", False)
    except ValueError:
        check("NEW that is not .xlsx refused", not (tmp / "new.csv").exists())
    # remove an item that has a filled row
    spec2 = dict(spec, items=[i for i in spec["items"] if i["id"] != "stage_1"])
    fewer = tmp / "fewer.yaml"
    fewer.write_text(yaml.safe_dump(spec2), encoding="utf-8")
    try:
        upgrade(book, tmp / "x.xlsx", items_path=fewer)
        check("filled rows of a removed item stop the upgrade", False)
    except DroppedRows as e:
        check("filled rows of a removed item stop the upgrade",
              sorted(e.args[0]) == [("paper-a", "stage_1"), ("paper-b", "stage_1")], e.args)
    *_, dropped = upgrade(book, tmp / "x.xlsx", items_path=fewer, drop=True)
    check("--drop drops them", len(dropped) == 2)
    # rename an item that has filled rows: rows move, with a note
    spec3 = yaml.safe_load((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"))
    for i in spec3["items"]:
        if i["id"] == "stage_1":
            i["id"], i["renamed_from"] = "stage_one", ["stage_1"]
    renamed = tmp / "renamed.yaml"
    renamed.write_text(yaml.safe_dump(spec3), encoding="utf-8")
    copied3, _, added3, dropped3 = upgrade(book, tmp / "r.xlsx", items_path=renamed)
    check("renamed item: not dropped, not new", not dropped3 and "stage_one" not in added3,
          (dropped3, added3))
    rr = load_workbook(tmp / "r.xlsx")["Records"]
    moved = [(rr.cell(row=r, column=5).value, rr.cell(row=r, column=11).value)
             for r in range(2, rr.max_row + 1) if rr.cell(row=r, column=2).value == "stage_one"]
    check("renamed item: filled rows moved with a note",
          sum(1 for v, c in moved if v and c and "Moved from stage_1" in c) == 2, moved)
    # two old ids for one item: an empty row of the first does not block
    # the filled row of the second (review 0.1.0)
    old_rr = load_workbook(book)["Records"]
    order, filled = [], set()
    for r in range(2, old_rr.max_row + 1):
        iid = old_rr.cell(row=r, column=2).value
        if iid not in order:
            order.append(iid)
        if any(old_rr.cell(row=r, column=c).value not in (None, "") for c in range(5, 12)):
            filled.add(iid)
    empty_first = next(i for i in order[:order.index("stage_1")] if i not in filled)
    spec4 = yaml.safe_load((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"))
    spec4["items"] = [i for i in spec4["items"] if i["id"] != empty_first]
    for i in spec4["items"]:
        if i["id"] == "stage_1":
            i["id"], i["renamed_from"] = "stage_one", [empty_first, "stage_1"]
    two = tmp / "two.yaml"
    two.write_text(yaml.safe_dump(spec4), encoding="utf-8")
    upgrade(book, tmp / "two.xlsx", items_path=two)
    rr = load_workbook(tmp / "two.xlsx")["Records"]
    moved = [rr.cell(row=r, column=5).value for r in range(2, rr.max_row + 1)
             if rr.cell(row=r, column=2).value == "stage_one"]
    check("renamed from two old ids: the filled one moves", all(moved) and len(moved) == 2,
          (empty_first, moved))
    # an items file of one's own without a version
    own = yaml.safe_load((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"))
    del own["version"]
    for i in own["items"]:
        if i["id"] == "stage_1":
            i["id"], i["renamed_from"] = "stage_one", ["stage_1"]
    (tmp / "own.yaml").write_text(yaml.safe_dump(own), encoding="utf-8")
    upgrade(book, tmp / "own.xlsx", items_path=tmp / "own.yaml")
    own_book = load_workbook(tmp / "own.xlsx")
    guide = [(r[0].value, r[1].value) for r in own_book["How to use"].iter_rows(max_col=2)]
    notes = [r[10].value for r in own_book["Records"].iter_rows() if r[1].value == "stage_one" and r[10].value]
    check("items file without a version: a workbook can be made and upgraded", ("Items version", "not given") in guide
          and len(notes) == 2 and all("Moved from stage_1 (new items file): " in n for n in notes), (guide[:4], notes))
    # retired items: only those the old workbook has are kept
    spec5 = yaml.safe_load((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"))
    for i in spec5["items"]:
        if i["id"] == "stage_1":
            i["status"] = "retired"
    ret = tmp / "ret.yaml"
    ret.write_text(yaml.safe_dump(spec5), encoding="utf-8")
    upgrade(book, tmp / "ret.xlsx", items_path=ret)
    ids = {r[1] for r in load_workbook(tmp / "ret.xlsx")["Records"].iter_rows(min_row=2, values_only=True)}
    check("retired item in the old workbook kept, other retired items not",
          "stage_1" in ids and "cites_thomas_harden" not in ids, sorted(ids)[:5])
    up = load_workbook(new_book)["Records"]
    vals = {(up.cell(row=r, column=1).value, up.cell(row=r, column=2).value):
            up.cell(row=r, column=5).value for r in range(2, up.max_row + 1)}
    check("upgraded values kept", vals[("paper-a", "registration")] == "n/a"
          and vals[("paper-b", "new_item")] is None)

# pair errors (check of the independence behind the corrected co-occurrence)
from compare import pair_errors  # noqa: E402

ITEMS2 = [dict(id="x", status="active", match=dict(dimension="d", item="X")),
          dict(id="y", status="active", match=dict(dimension="d", item="Y"))]
recs = {}
hits2 = {}
for k in range(10):
    p = f"p{k}"
    recs[(p, "x")] = dict(reported="yes")
    recs[(p, "y")] = dict(reported="yes")
    # the tool misses both items in p0 and p1, only x in p2
    rows = [] if k < 2 else [dict(dimension="d", item="Y", sentence="s")] if k == 2 else \
        [dict(dimension="d", item="X", sentence="s"), dict(dimension="d", item="Y", sentence="s")]
    hits2[p] = rows
pe = pair_errors(recs, hits2, ITEMS2)
check("pair errors counted",
      len(pe) == 1 and (pe[0]["errors_a"], pe[0]["errors_b"], pe[0]["errors_both"]) == (3, 2, 2),
      pe)
check("expected and chance", pe[0]["expected_both"] == "0.60" and pe[0]["p_at_least"] == "0.067",
      pe)
# found both in 7 papers; with 7 found for x and 8 for y in 10 papers,
# 5.6 expected, and 7 is as unlikely as anything (8 / 120 of the draws)
check("tool both and two-sided chance",
      (pe[0]["tool_both"], pe[0]["tool_both_expected"], pe[0]["p_two_sided"]) == (7, "5.60", "0.067"),
      pe)

# --strict: tool items in strict mode. Ten papers whose reference says
# yes for both tool items, use stated in p0-p4 and from context in p5-p9;
# the tool finds both everywhere, with use stated only in p0-p2. Lenient:
# no errors, so no pair. Strict: p5-p9 are no in the reference, and the
# tool errs on both items in p3 and p4 (stated in the reference, not by
# the tool)
TOOL_ITEMS = [dict(id="ta", status="active", match=dict(dimension="tools", use="screening")),
              dict(id="tb", status="active", match=dict(dimension="tools", use="analysis"))]
recs_s, hits_s = {}, {}
for k in range(10):
    p = f"s{k}"
    basis = "stated" if k < 5 else "context"
    recs_s[(p, "ta")] = dict(reported="yes", use_basis=basis)
    recs_s[(p, "tb")] = dict(reported="yes", use_basis=basis)
    tool_basis = "stated" if k < 3 else "context"
    hits_s[p] = [dict(dimension="tools", use=u, use_basis=tool_basis, sentence="s")
                 for u in ("screening", "analysis")]
check("pair errors: lenient by default (no errors here)", pair_errors(recs_s, hits_s, TOOL_ITEMS) == [])
pe_s = pair_errors(recs_s, hits_s, TOOL_ITEMS, strict=True)
check("pair errors --strict: use_basis stated on both sides",
      len(pe_s) == 1 and pe_s[0]["mode"] == "strict"
      and (pe_s[0]["papers"], pe_s[0]["errors_a"], pe_s[0]["errors_both"]) == (10, 2, 2)
      and pe_s[0]["by_reference"].startswith("11: 5 papers, 2/2/2"), pe_s)

# pair errors are judged within reference groups: 50 papers yes / yes and
# 50 no / no, Se 0.70 for both items, Sp 1.00; 5 papers missed by both.
# Pooled, 15 x 15 / 100 = 2.25 would be expected and 5 would look
# dependent; within the yes / yes group 15 x 15 / 50 = 4.5 are expected.
recs, hits3 = {}, {}
for k in range(100):
    p, yes = f"q{k}", k < 50
    recs[(p, "x")] = recs[(p, "y")] = dict(reported="yes" if yes else "no")
    miss_x = yes and (k < 15)
    miss_y = yes and (k < 5 or 15 <= k < 25)
    hits3[p] = ([dict(dimension="d", item="X", sentence="s")] if yes and not miss_x else []) + \
        ([dict(dimension="d", item="Y", sentence="s")] if yes and not miss_y else [])
pe = pair_errors(recs, hits3, ITEMS2)[0]
check("pair errors: expected within reference groups",
      (pe["errors_a"], pe["errors_b"], pe["errors_both"], pe["expected_both"]) == (15, 15, 5, "4.50"),
      pe)
check("pair errors: no sign of dependence within groups", float(pe["p_at_least"]) > 0.3, pe)
check("pair errors: groups listed", pe["by_reference"].startswith("11: 50 papers, 15/15/5"), pe)

# errors that never fall on the same paper: in 20 yes / yes papers the
# tool misses x in the first 10 and y in the other 10. Errors on both:
# none, so the one-sided chance of "at least" is 1; but the tool finds
# both items in no paper when 5 are expected, which the two-sided check
# flags (too few both-found papers bias the co-occurrence as well).
recs, hits4 = {}, {}
for k in range(20):
    p = f"r{k}"
    recs[(p, "x")] = recs[(p, "y")] = dict(reported="yes")
    hits4[p] = [dict(dimension="d", item="Y" if k < 10 else "X", sentence="s")]
pe = pair_errors(recs, hits4, ITEMS2)[0]
check("pair errors: avoided errors not flagged one-sided",
      pe["errors_both"] == 0 and pe["p_at_least"] == "1.000", pe)
check("pair errors: avoided errors flagged two-sided",
      (pe["tool_both"], pe["tool_both_expected"]) == (0, "5.00") and float(pe["p_two_sided"]) < 0.001,
      pe)

# an unknown items name: the message lists the bundled ones (review 15)
from make_workbook import main as workbook_main  # noqa: E402
try:
    workbook_main([str(Path(tempfile.gettempdir()) / "never.xlsx"), "p1", "--items", "items_nope"])
    _msg = ""
except SystemExit as _e:
    _msg = str(_e)
check("workbook: unknown items name lists the bundled ones", "items_transparency" in _msg, _msg)

# ids: an exact id first, then a suffix (as read_hits), review 15
import tempfile as _tf  # noqa: E402
from compare import read_groups, unreadable  # noqa: E402
with _tf.TemporaryDirectory() as _d:
    _g = Path(_d) / "g.csv"
    _g.write_text("paper_id,year\npaper-1,2016\nsub-paper-1,2020\nrun-paper-2,2018\n",
                  encoding="utf-8")
    _groups = read_groups(_g, "year", ["paper-1", "paper-2"])
    _pc = Path(_d) / "papers.csv"
    _pc.write_text("paper_id,error\npaper-1,\nsub-paper-1,no text\nrun-paper-2,no text\n",
                   encoding="utf-8")
    _bad = unreadable(_pc, {"paper-1": [], "paper-2": []})
check("read_groups: exact id wins over a longer id ending with it",
      _groups == {"paper-1": "2016", "paper-2": "2018"}, _groups)
check("unreadable: an unread 'sub-paper-1' does not make 'paper-1' unread",
      _bad == ["paper-2"], _bad)

# Se / Sp by group (compare --by): 40 yes and 40 no papers in each of
# two years; the tool finds x in 36 of 40 yes papers of 2016 but only 20
# of 40 in 2020, and never in a no paper
from compare import group_results, newcombe  # noqa: E402

recs, hits5, years = {}, {}, {}
for year, found_yes in (("2016", 36), ("2020", 20)):
    for k in range(80):
        p, yes = f"y{year}-{k}", k < 40
        recs[(p, "x")] = dict(reported="yes" if yes else "no")
        hits5[p] = [dict(dimension="d", item="X", sentence="s")] if yes and k < found_yes else []
        years[p] = year
gr = [r for r in group_results(recs, hits5, ITEMS2, years) if r["item_id"] == "x"]
check("group results: one row per group",
      [(r["group"], r["TP"], r["FN"], r["TN"], r["FP"]) for r in gr]
      == [("2016", 36, 4, 40, 0), ("2020", 20, 20, 40, 0)], gr)
check("group results: Se difference flagged, Sp not",
      gr[1]["se_diff"] == "-0.40" and gr[1]["flag"] == "se" and gr[1]["sp_diff"] == "+0.00"
      and gr[0]["se_diff"] == "" and gr[0]["flag"] == "", gr)
lo, hi = newcombe(36, 40, 20, 40)
check("Newcombe interval holds the difference and leaves out 0", lo < -0.40 < hi < 0, (lo, hi))
lo, hi = newcombe(5, 10, 5, 10)
check("Newcombe interval of equal shares is symmetric", abs(lo + hi) < 1e-12 and lo < -0.3, (lo, hi))
# a small difference is not flagged even when the interval leaves out 0
recs6 = {k: v for k, v in recs.items()}
years6 = {p: ("2016" if p.startswith("y2016") else "2020") for p in hits5}
hits6 = {p: ([dict(dimension="d", item="X", sentence="s")] if r else []) for p, r in hits5.items()}
for k in range(40):
    hits6[f"y2020-{k}"] = [dict(dimension="d", item="X", sentence="s")] if k < 34 else []
gr = [r for r in group_results(recs6, hits6, ITEMS2, years6) if r["item_id"] == "x"]
check("group results: difference under 0.10 not flagged", gr[1]["se_diff"] == "-0.05"
      and gr[1]["flag"] == "", gr)

# reference values for items that the rules do not look for (no match):
# another tool or an LLM may judge them
from compare import reference_table  # noqa: E402
_items = [dict(id="found", group="g", status="active", match=dict(dimension="d")),
          dict(id="paused", group="g", status="on_hold", match=dict(dimension="d")),
          dict(id="read_only", group="g")]
_rows = reference_table({("p1", i["id"]): dict(reported=v) for i, v in zip(_items, ("yes", "yes", "no"))}
                        | {("p2", "read_only"): dict(reported="unclear")}, _items)
check("reference table: active items, and items without match",
      _rows == [dict(paper_id="p1", found="1", read_only="0"),
                dict(paper_id="p2", found="", read_only="")], _rows)
_rows = reference_table({("p1", "read_only"): dict(reported="no"), ("p1", "old"): dict(reported="yes")},
                        [*_items, dict(id="old", group="g", status="retired")])
check("... not a retired item", _rows == [dict(paper_id="p1", found="", read_only="0")], _rows)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
