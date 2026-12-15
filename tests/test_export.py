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
    checks.append(ok)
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
    code, out = run(ROOT / "src" / "cli.py", "batch", "thematic_synthesis",
                    ROOT / "examples" / "papers", "--out", tmp / "out")
    check("batch on the examples", code == 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out")
    check("export without --out or --html refused", code != 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "nothing", "--out", tmp / "x.json")
    check("export of a folder without papers.csv refused", code != 0, out)
    code, out = run(ROOT / "src" / "cli.py", "export", tmp / "out", "--out", tmp / "r.json",
                    "--html", tmp / "new" / "r.html")
    check("export writes JSON and HTML (making a new folder)",
          code == 0 and (tmp / "new" / "r.html").exists(), out)
    data = json.loads((tmp / "r.json").read_text(encoding="utf-8"))
    check("format and schema version",
          data["format"] == "methodtrace-review" and data["schema_version"] == 1)
    check("versions", all(data["versions"].get(k) for k in ("tool", "profile", "items")),
          data["versions"])
    check("four papers", [p["id"] for p in data["papers"]] ==
          ["example_a", "example_b", "example_c", "example_d"])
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
    page = (tmp / "new" / "r.html").read_text(encoding="utf-8")
    check("viewer page carries the data",
          '<script id="embedded-data" type="application/json">' in page
          and "methodtrace-review" in page)
    inside = page.split('type="application/json">', 1)[1].split("</script>", 1)[0]
    check("no '</' inside the embedded data", "</" not in inside)
    check("embedded data is the same JSON",
          json.loads(inside.replace("<\\/", "</")) == data)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
