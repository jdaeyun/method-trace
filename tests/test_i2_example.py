"""The example of a profile of one's own (examples/i2): a run gives what its
README says, and its rule book can be made.

    python tests/test_i2_example.py
"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "src" / "cli.py"
EX = ROOT / "examples" / "i2"
checks = []


def check(name, ok, got=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {got}"))


def run(*args):
    done = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


readme = (EX / "README.md").read_text(encoding="utf-8")
rows = [[cell.strip().strip("*") for cell in line.strip("|").split("|")] for line in
        re.findall(r"^\| i2_\w \|.*\|$", readme, re.M)]
said = {row[0]: row[1:] for row in rows if len(row) == 4}
notes = {row[0]: row[1] for row in rows if len(row) == 2}
papers = sorted(path.stem for path in (EX / "papers").glob("*.xml"))
check("the README has a line for every paper in both tables", sorted(said) == sorted(notes) == papers, (said, notes, papers))

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "results"
    code, text = run("batch", EX / "i2.yaml", EX / "papers", "--out", out)
    check("batch runs, with the items file beside the profile", code == 0, text)
    table = {r["paper_id"]: r["random_effects"] for r in read(out / "paper_item_table.csv")}
    numbers = {r["paper_id"]: r["I2"] for r in read(out / "paper_values.csv")}
    check("random_effects as in the README", table == {p: row[0] for p, row in said.items()}, table)
    check("I2 as in the README", numbers == {p: row[1] for p, row in said.items()}, numbers)
    wrong = [p for p, row in said.items() if row[1] != row[2]]
    check("the wrong number is the one that the README explains",
          wrong == [p for p, note in notes.items() if "A wrong number" in note] == ["i2_e"], wrong)
    cut_offs = {(r["paper_id"], r["used"]) for r in read(out / "values.csv") if r["relation"] == ">"}
    check("the cut-offs of three papers are in values.csv, and not used",
          cut_offs == {("i2_a", ""), ("i2_c", ""), ("i2_d", "")}, cut_offs)

    code, text = run("rulebook", EX / "i2.yaml", "--out", Path(tmp) / "book.md")
    book = (Path(tmp) / "book.md").read_text(encoding="utf-8") if code == 0 else text
    check("the rule book has both items", "### Random-effects model used" in book
          and "### I2 of the main meta-analysis" in book, book[:500])

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
