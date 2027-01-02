"""The names that docs/versions.md promises to keep are in what the tool
writes, and the forms for issues fit the tool.

    python tests/test_versions.py
"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "src" / "cli.py"
checks = []


def check(name, ok, got=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {got}"))


def columns(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


page = (ROOT / "docs" / "versions.md").read_text(encoding="utf-8")
promised = {re.search(r"[\w/]+\.csv", first).group(): re.findall(r"`(\w+)`", rest)
            for first, rest in re.findall(r"^\| (`[\w/]+\.csv`[^|]*) \| (.*) \|$", page, re.M)}
check("the page names the columns of seven files", sorted(promised) ==
      ["differences_ppi.csv", "hits/PAPER_ID.csv", "paper_item_table.csv", "paper_items.csv", "papers.csv", "rates.csv", "rates_ppi.csv"],
      sorted(promised))

items = [item["id"] for item in yaml.safe_load(
    (ROOT / "annotation" / "items_transparency.yaml").read_text(encoding="utf-8"))["items"]]
named = re.findall(r"`(\w+)`", re.search(r"ids of the items of the bundled profile: (.*);", page).group(1))
check("the ids of the items on the page are those of the items file", named == items, (named, items))

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # a judged sample and groups, for the corrected rates and their differences
    ids = [f"p{n:02}" for n in range(60)]
    for name, rows in (("table", [[p, n % 3 == 0, n % 2] for n, p in enumerate(ids)]), ("judged", [[p, n % 4 == 0] for n, p in enumerate(ids[:40])])):
        (tmp / f"{name}.csv").write_text("\n".join([",".join(["paper_id", "fund", "group"][:len(rows[0])])] + [
            ",".join([row[0], *(str(int(v)) for v in row[1:])]) for row in rows]) + "\n", encoding="utf-8")
    for command in (["batch", "transparency", ROOT / "examples" / "papers", "--out", tmp / "out"],
                    ["map", tmp / "out" / "paper_item_table.csv", "--out", tmp / "map"],
                    ["map", tmp / "table.csv", "--reference", tmp / "judged.csv", "--by", "group", "--out", tmp / "ppi"]):
        done = subprocess.run([sys.executable, str(CLI), *map(str, command)], capture_output=True, text=True, encoding="utf-8")
        check(f"{command[0]} runs", done.returncode == 0, done.stderr)
    written = {"hits/PAPER_ID.csv": sorted((tmp / "out" / "hits").glob("*.csv"))[0], "rates.csv": tmp / "map" / "rates.csv",
               **{name: tmp / "ppi" / name for name in ("rates_ppi.csv", "differences_ppi.csv")}}
    for name, wanted in promised.items():
        has = columns(written.get(name, tmp / "out" / name))
        check(f"{name} has the columns that the page promises", wanted and not set(wanted) - set(has), set(wanted) - set(has))
    check("paper_item_table.csv has a column for each item and no other",
          columns(tmp / "out" / "paper_item_table.csv") == ["paper_id"] + items)

# the forms: GitHub leaves out one that it cannot read, without a message
forms = sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("[0-9]*.yml"))
check("three forms for issues", len(forms) == 3, forms)
for path in forms:
    form = yaml.safe_load(path.read_text(encoding="utf-8"))
    check(f"{path.name}: name, description and questions", form["name"] and form["description"] and form["body"])
    asked = [part for part in form["body"] if part["type"] != "markdown"]
    ids = [part["id"] for part in asked]
    check(f"{path.name}: every question has an id of its own", len(set(ids)) == len(ids) > 0, ids)
    check(f"{path.name}: every question has a label", all(part["attributes"]["label"] for part in asked))
    check(f"{path.name}: known kinds of questions, and a list has its choices",
          all(part["type"] in ("input", "textarea") or part["type"] == "dropdown" and len(part["attributes"]["options"]) > 1
              for part in asked))
judgement = yaml.safe_load(forms[0].read_text(encoding="utf-8"))["body"]
example = next(part for part in judgement if part.get("id") == "item")["attributes"]["description"]
check("the form for a wrong judgement names items that there are",
      set(re.findall(r"such as (\w+) or (\w+)", example)[0]) <= set(items), example)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
