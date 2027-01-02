"""Test src/export_json.py (the JSON for the browser viewer) on the
made-up example papers, and the viewer page with the data inside it."""
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def run(*args):
    r = subprocess.run([sys.executable] + [str(a) for a in args], capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


sys.path.insert(0, str(ROOT / "src"))
from export_json import spans  # noqa: E402

check("span of a match", spans("Records went into EndNote X9.", "EndNote") == [[18, 25]])
check("spans of two matches, case ignored",
      spans("NVivo, then nvivo again", "NVivo") == [[0, 5], [12, 17]])
check("overlapping spans merged",
      spans("analytical themes", "analytical themes; themes") == [[0, 17]])
check("no match, no span", spans("Nothing here.", "") == [])
check("a short name is not marked inside a longer word",
      spans("Diagnoses were appraised with the NOS.", "NOS") == [[34, 37]])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    code, out = run(ROOT / "src" / "cli.py", "batch", ROOT / "tests/profiles/thematic_synthesis.yaml",
                    ROOT / "tests" / "ts_example" / "papers", "--out", tmp / "out")
    check("batch on the examples", code == 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--items", ROOT / "tests/profiles/items_ts.yaml")
    check("export without --out or --html refused", code != 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "nothing", "--out", tmp / "x.json", "--items", ROOT / "tests/profiles/items_ts.yaml")
    check("export of a folder without papers.csv refused", code != 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--out", tmp / "r.json", "--items", ROOT / "tests/profiles/items_ts.yaml",
                    "--html", tmp / "new" / "r.html")
    check("export writes JSON and HTML (making a new folder)",
          code == 0 and (tmp / "new" / "r.html").exists(), out)
    data = json.loads((tmp / "r.json").read_text(encoding="utf-8"))
    check("format and schema version",
          data["format"] == "methodtrace-review" and data["schema_version"] == 5)
    check("modes carry the measured accuracy (empty without --accuracy), no tier",
          data["items"][0]["modes"][0].get("se") == "" and "tier" not in json.dumps(data["items"])
          and all("tier" not in r for p in data["papers"] for r in p["results"]),
          data["items"][0])
    check("versions", all(data["versions"].get(k) for k in ("tool", "profile", "items")),
          data["versions"])
    check("four papers", [p["id"] for p in data["papers"]] ==
          ["example_a", "example_b", "example_c", "example_d"])
    # the batch records its items file; export, map and compare use it
    # when --items is not given
    with open(tmp / "out" / "papers.csv", encoding="utf-8-sig") as f:
        recorded = {r["items_file"] for r in csv.DictReader(f)}
    check("papers.csv records an items file that is not bundled by its path",
          recorded == {str(ROOT / "tests" / "profiles" / "items_ts.yaml")}, recorded)
    code, out = run(ROOT / "src" / "cli.py", "batch", "transparency", ROOT / "examples" / "papers", "--out", tmp / "bundled")
    with open(tmp / "bundled" / "papers.csv", encoding="utf-8-sig") as f:
        recorded = {r["items_file"] for r in csv.DictReader(f)}
    check("papers.csv records the items file by its bundled name", recorded == {"items_transparency"}, recorded)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--out", tmp / "rec.json")
    rec = json.loads((tmp / "rec.json").read_text(encoding="utf-8")) if code == 0 else {}
    check("export without --items uses the recorded items file",
          code == 0 and rec.get("items") == data["items"], out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--out", tmp / "w.json",
                    "--items", "items_transparency")
    check("export with another items file than the recorded one warns",
          code == 0 and f"Warning: the batch run used the items file {ROOT / 'tests' / 'profiles' / 'items_ts.yaml'}" in out, out)
    code, out = run(ROOT / "src" / "cli.py", "map", tmp / "out" / "paper_item_table.csv",
                    "--out", tmp / "map")
    with open(tmp / "map" / "rates.csv", encoding="utf-8-sig") as f:
        notes = {r["item_id"]: r["note"] for r in csv.DictReader(f)} if code == 0 else {}
    check("map without --items uses the recorded items file (person_decides known)",
          "person_decides" in notes.get("q_reflexivity", ""), (out, notes.get("q_reflexivity")))
    sys.path.insert(0, str(ROOT / "src"))
    from paths import items_for_output, items_label  # noqa: E402
    check("items_label: a bundled file by name, another file by its path",
          items_label(ROOT / "annotation" / "items_transparency.yaml") == "items_transparency"
          and items_label(tmp / "mine.yaml") == str(tmp / "mine.yaml"))
    check("items_for_output: no papers.csv, the default",
          items_for_output(None, tmp / "none.csv")[1] == "default")
    # a recorded items path not found from here: the message says where it
    # came from and how to give another (review 15)
    from errors import MethodTraceError  # noqa: E402
    (tmp / "rec_papers.csv").write_text("paper_id,items_file\np1,my/items.yaml\n",
                                        encoding="utf-8")
    try:
        items_for_output(None, tmp / "rec_papers.csv")
        _msg = ""
    except MethodTraceError as _e:
        _msg = str(_e)
    check("items_for_output: a recorded file not found names papers.csv and --items",
          "rec_papers.csv" in _msg and "--items" in _msg, _msg)
    with open(tmp / "out" / "paper_item_table.csv", encoding="utf-8-sig") as f:
        table = {r["paper_id"]: r for r in csv.DictReader(f)}
    differ = [(p["id"], r["column"]) for p in data["papers"] for r in p["results"]
              if str(int(r["found"])) != table[p["id"]][r["column"]]]
    check("same judgements as paper_item_table.csv", not differ, differ[:5])
    a = data["papers"][0]
    ref = next(r for r in a["results"] if r["column"] == "tool_reference_management")
    ev = a["evidence"][ref["evidence"][0]]
    check("evidence of a found item, with its span",
          ref["found"] and "EndNote" in ev["sentence"]
          and [ev["sentence"][s:e] for s, e in ev["spans"]] == ["EndNote"], ev)
    found_without_evidence = [(p["id"], r["column"]) for p in data["papers"]
                              for r in p["results"] if r["found"] and not r["evidence"]]
    check("every found item points to evidence", not found_without_evidence)
    b = next(p for p in data["papers"] if p["id"] == "example_b")
    cerqual = next(r for r in b["results"] if r["item_id"] == "confidence_cerqual")
    check("negated row kept apart (example_b: CERQual not used)",
          not cerqual["found"] and cerqual["negated_evidence"]
          and b["evidence"][cerqual["negated_evidence"][0]]["negation_suspected"], cerqual)
    check("items carry their definitions",
          all(i["label"] and "reported_if" in i for i in data["items"]))
    check("evidence rows carry table, row and column (empty in text)",
          all(e["table"] == e["row"] == e["col"] == "" for p in data["papers"]
              for e in p["evidence"] if e["part"] != "tables_figures"))
    check("no values.csv: every paper has an empty values list",
          all(p["values"] == [] for p in data["papers"]))
    # a made-up values.csv next to the batch output
    sys.path.insert(0, str(ROOT / "src"))
    from values import VALUE_COLUMNS  # noqa: E402
    made_up = [dict(paper_id="example_a", item="I2", relation="<", value="50", unit="%",
                    raw="< 50%", source="text", part="methods", section="Synthesis",
                    sentence="Heterogeneity was low (I2 < 50%).", start="26", end="31"),
               dict(paper_id="example_c", item="I2", value="87", unit="%", raw="87%",
                    source="table", table="Table 2", row="4", col="3", row_group="Letters", row_label="Gamma",
                    sentence="Gamma | I2: 87%", start="12", end="15")]
    with open(tmp / "out" / "values.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=VALUE_COLUMNS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in VALUE_COLUMNS} for r in made_up)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--out", tmp / "v.json", "--items", ROOT / "tests/profiles/items_ts.yaml")
    with_values = json.loads((tmp / "v.json").read_text(encoding="utf-8"))
    vals = {p["id"]: p["values"] for p in with_values["papers"]}
    check("values.csv rows go to their paper",
          code == 0 and len(vals["example_a"]) == 1 and len(vals["example_c"]) == 1
          and vals["example_b"] == [], (out, vals))
    va = vals["example_a"][0] if vals["example_a"] else {}
    check("a value keeps its name, relation, number, unit and offsets",
          va.get("name") == "I2" and va.get("relation") == "<" and va.get("value") == "50"
          and va.get("sentence", "")[int(va.get("start", 0)):int(va.get("end", 0))] == "< 50%",
          va)
    vc = vals["example_c"][0] if vals["example_c"] else {}
    check("a table value keeps its table, row, column and row label",
          (vc.get("table"), vc.get("row"), vc.get("col"), vc.get("row_label")) ==
          ("Table 2", "4", "3", "Gamma"), vc)
    check("... and its group", vc.get("row_group") == "Letters", vc)
    page = (tmp / "new" / "r.html").read_text(encoding="utf-8")
    check("viewer page carries the data",
          '<script id="embedded-data" type="application/json">' in page
          and "methodtrace-review" in page)
    inside = page.split('type="application/json">', 1)[1].split("</script>", 1)[0]
    check("no '<' inside the embedded data", "<" not in inside)
    check("embedded data is the same JSON", json.loads(inside) == data)
    # "<!--" and "</script>" in a paper's text cannot break the element
    from export_json import html_page  # noqa: E402
    tricky = {"text": "a <!-- b <script> c </script> d"}
    block = html_page(tricky).split('type="application/json">', 1)[1].split("</script>", 1)[0]
    check("'<!--' and '</script>' in the data escaped",
          "<" not in block and json.loads(block) == tricky, block)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
