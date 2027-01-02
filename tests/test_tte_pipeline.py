"""The target trial emulation profile from start to end, with a made-up
paper: batch (its own items file found from the profile, another
method's items refused), the availability section read outside the
Methods, a table cited from the Methods, then export_json, make_map and
compare.py with a TTE workbook."""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "annotation"))
from batch import batch  # noqa: E402
from errors import MethodTraceError  # noqa: E402
from export_json import export  # noqa: E402
from make_map import make_map  # noqa: E402
from paths import resolve_items  # noqa: E402

import yaml  # noqa: E402
from compare import compare, read_hits, read_records  # noqa: E402
from make_workbook import make_workbook  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

PROFILE = ROOT / "tests/profiles/target_trial_emulation.yaml"
TTE_ITEMS = ROOT / "tests/profiles/items_tte.yaml"
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


PAPER = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta>
  <title-group><article-title>A made-up emulation</article-title></title-group>
</article-meta></front>
<body>
  <sec sec-type="intro"><title>Introduction</title>
    <p>Many studies use an E-value.</p></sec>
  <sec sec-type="methods"><title>Methods</title>
    <p>The protocol of the target trial and its emulation are summarised in
    <xref ref-type="table" rid="t1">Table 1</xref>.</p>
    <p>Follow-up started at time zero, the date of the first prescription.</p></sec>
  <sec sec-type="results"><title>Results</title><p>We found a lower risk.</p></sec>
  <sec><title>Data availability</title>
    <p>Individual-level data cannot be shared because of privacy rules.</p></sec>
</body>
<floats-group>
  <table-wrap id="t1"><label>Table 1</label><caption><p>Specification of the target trial.</p></caption>
    <table><tr><td>Eligibility criteria</td><td>Adults with type 2 diabetes</td></tr></table>
  </table-wrap>
</floats-group>
</article>
"""
PLAIN = """<?xml version="1.0"?>
<article><body><sec sec-type="methods"><title>Methods</title>
<p>Hazard ratios were estimated with Cox regression.</p></sec></body></article>
"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    (tmp / "in" / "tte_a.xml").write_text(PAPER, encoding="utf-8")
    (tmp / "in" / "tte_b.xml").write_text(PLAIN, encoding="utf-8")
    papers = sorted((tmp / "in").glob("*.xml"))

    # batch without --items: the profile names items_tte.yaml
    batch(ROOT / "tests/profiles/target_trial_emulation.yaml", papers, tmp / "out", log=None)
    with open(tmp / "out" / "paper_item_table.csv", encoding="utf-8-sig") as f:
        table = list(csv.DictReader(f))
    ids = [i["id"] for i in yaml.safe_load(TTE_ITEMS.read_text(encoding="utf-8"))["items"]
           if i.get("status") == "active"]
    columns = [c for c in table[0] if c in ids]
    check("batch: the TTE items, without --items", columns == ids, list(table[0]))
    check("batch: no thematic synthesis column", "stage_1" not in table[0], list(table[0]))
    by = {r["paper_id"]: r for r in table}
    check("a component in a table cited from the Methods counts",
          by["tte_a"]["protocol_eligibility"] == "1", by["tte_a"])
    check("time zero found in the Methods", by["tte_a"]["protocol_time_zero"] == "1")
    check("the availability section is read, outside the Methods",
          by["tte_a"]["code_or_data_available"] == "1", by["tte_a"])
    check("the E-value in the introduction is not counted", by["tte_a"]["e_value"] == "0")
    check("the other paper: statistical analysis only",
          by["tte_b"]["protocol_statistical_analysis"] == "1"
          and by["tte_b"]["protocol_time_zero"] == "0", by["tte_b"])

    # another method's items file is refused, by path or by bundled name
    for given in (ROOT / "tests/profiles/items_ts.yaml", "items_transparency"):
        try:
            batch(PROFILE, papers, tmp / "refused", items_path=given, log=None)
            said = ""
        except MethodTraceError as e:
            said = str(e)
        check(f"batch: the items of another profile are refused ({Path(given).name})",
              "does not fit" in said, said)
    batch("transparency", papers, tmp / "named", items_path="items_transparency", log=None)
    check("batch: --items by bundled name", (tmp / "named" / "paper_item_table.csv").exists())
    try:
        batch(PROFILE, papers, tmp / "missing", items_path="items_none", log=None)
        said = ""
    except MethodTraceError as e:
        said = str(e)
    check("batch: an unknown items name is refused with the bundled names",
          "not found" in said and "items_transparency" in said, said)
    check("resolve_items: a bundled name with or without .yaml",
          resolve_items("items_transparency") == resolve_items("items_transparency.yaml") is not None)

    # export for the viewer, and the map
    data = export(tmp / "out", TTE_ITEMS)
    check("export: the TTE items", [i["id"] for i in data["items"]][:2] == ids[:2],
          [i.get("id") for i in data["items"]][:3])
    rates, _ = make_map(tmp / "out" / "paper_item_table.csv", tmp / "map", items_path=TTE_ITEMS)
    check("make_map: a rate per TTE item", {r["item_id"] for r in rates} >= set(ids[:3]),
          sorted({r["item_id"] for r in rates})[:5])

    # compare.py with a TTE workbook
    book = tmp / "standard.xlsx"
    make_workbook(book, ["tte_a", "tte_b"], items_path=TTE_ITEMS)
    wb = load_workbook(book)
    ws = wb["Records"]
    names = [c.value for c in ws[1]]
    gold = {("tte_a", "protocol_time_zero"): "yes", ("tte_b", "protocol_time_zero"): "no",
            ("tte_a", "code_or_data_available"): "yes",
            ("tte_b", "code_or_data_available"): "yes"}
    for r in range(2, ws.max_row + 1):
        key = (ws.cell(row=r, column=1).value, ws.cell(row=r, column=2).value)
        if key in gold:
            ws.cell(row=r, column=names.index("reported") + 1, value=gold[key])
    wb.save(book)
    records = read_records(book)
    hits = read_hits(sorted((tmp / "out" / "hits").glob("*.csv")), ["tte_a", "tte_b"])
    items = yaml.safe_load(TTE_ITEMS.read_text(encoding="utf-8"))["items"]
    results, disagreements = compare(records, hits, items)
    by_item = {r["item_id"]: r for r in results}
    tz = by_item.get("protocol_time_zero", {})
    check("compare: time zero TP 1, TN 1", (tz.get("TP"), tz.get("TN")) == (1, 1), tz)
    check("compare: one false negative (availability in paper b)",
          [(d["paper_id"], d["item_id"], d["kind"]) for d in disagreements]
          == [("tte_b", "code_or_data_available", "FN")], disagreements)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
