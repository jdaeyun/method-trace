"""The examples for users. Runs examples/README.md and docs/worked_example.md as
they are written, and compares the numbers on both pages with the run; what the
four papers report, and the truth about the 600, are checked by themselves."""
import csv
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
CLI = ROOT / "src" / "cli.py"
ITEMS = ["coi", "fund", "reg", "data", "code", "reporting"]
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def run(cwd, *args):
    r = subprocess.run([sys.executable] + [str(a) for a in args], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def percent(value):
    """0.5421 as the page has it: 54.2 (halves up, whatever the float)."""
    return f"{int(float(value) * 1000 + 0.5 + 1e-9) / 10:.1f}"


def commands(text):
    """The commands of a page, in order: its lines set in by four spaces,
    with the lines that go on after a backslash."""
    text = re.sub(r" \\\n\s+", " ", text)
    # ("pipx run SCRIPT" is run with this Python, which has the packages)
    return [line.strip().replace("pipx run ", "python ") for line in re.findall(r"^ {4}(\S.*)$", text, re.M)
            if line.split()[0] in ("methodtrace", "python", "cd") or line.startswith("pipx run ")]


page = (ROOT / "docs" / "worked_example.md").read_text(encoding="utf-8")
readme = (EX / "README.md").read_text(encoding="utf-8")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # the four papers
    shutil.copytree(EX / "papers", tmp / "papers")
    for command in commands(readme):
        code, out = run(tmp, CLI, *shlex.split(command)[1:])
        check(f"README: {command}", code == 0, out)
    table = {r["paper_id"]: [r[i] for i in ITEMS] for r in rows(tmp / "results" / "paper_item_table.csv")}
    shown = {m[1]: [v.strip() for v in m[2].split("|")]
             for m in re.finditer(r"^\| (example_\w) \|((?: [01] \|){5} [01]) \|$", readme, re.M)}
    check("README: the table is what the tool gives", len(shown) == 4 and table == shown, (table, shown))
    # by the definitions; the README names the two mistakes
    right = {"example_a": "111111", "example_b": "100000", "example_c": "110100", "example_d": "100000"}
    wrong = [(p, i) for p in right for i, t, v in zip(ITEMS, right[p], table.get(p, [])) if t != v]
    check("the tool is wrong where the README says so, and nowhere else",
          wrong == [("example_c", "data"), ("example_d", "data")], wrong)
    html = (tmp / "review.html").read_text(encoding="utf-8")
    check("review.html has the sentences behind the 1s", "The data are available in a public repository." in html
          and "The authors declare no competing interests." in html)

    # the worked example, command by command
    work = tmp / "work"
    work.mkdir()
    for name in ("make_papers.py", "fill_workbook.py"):
        shutil.copy(EX / name, work)
    here, said = work, ""
    for command in commands(page):
        words = shlex.split(command)
        if words[0] == "cd":
            here = here / words[1]
            continue
        args = [f for w in words[1:] for f in (sorted(str(p.relative_to(here)) for p in here.glob(w)) if "*" in w else [w])]
        code, out = run(here, *([CLI] if words[0] == "methodtrace" else []), *args)
        said += out
        check(f"page: {command[:60]}", code == 0, out[-600:])
    truth = rows(here / "truth.csv")
    found = {r["paper_id"]: r for r in rows(here / "results" / "paper_item_table.csv")}
    check("600 papers, 300 of each year", sorted(r["year"] for r in truth) == ["2015"] * 300 + ["2025"] * 300)
    texts = {r["paper_id"]: (here / "papers" / f"{r['paper_id']}.xml").read_text(encoding="utf-8") for r in truth}
    # the truth by the definition of `data`: the sentences that name a place
    places = ("zenodo.0000000", "supplementary files", "Table S1", "Additional file 2")
    check("truth.csv: data is 1 where a place is named",
          all((r["data"] == "1") == any(p in texts[r["paper_id"]] for p in places) for r in truth))
    check("the year of a paper is the one in its XML",
          all(f"<year>{r['year']}</year>" in texts[r["paper_id"]] for r in truth))

    def share(values, year):
        picked = [int(values[r["paper_id"]]["data"]) for r in truth if r["year"] == year]
        return sum(picked) / len(picked)

    rates = {r["group"]: r for r in rows(here / "map" / "rates_ppi.csv") if r["item_id"] == "data" and r["group_by"] == "year"}
    diff = [r for r in rows(here / "map" / "differences_ppi.csv") if r["item_id"] == "data"][0]
    real = {r["paper_id"]: r for r in truth}
    raw = [share(found, "2015"), share(found, "2025")]
    true = [share(real, "2015"), share(real, "2025")]
    interval = "{} ({} to {})".format
    ppi = [(percent(rates[y]["ppi_rate"]), percent(rates[y]["ppi_ci_low"]), percent(rates[y]["ppi_ci_high"])) for y in ("2015", "2025")]
    change = (percent(diff["difference"]), percent(diff["ci_low"]), percent(diff["ci_high"]))
    lines = [f"| Raw rate | {percent(raw[0])}% | {percent(raw[1])}% | {percent(raw[1] - raw[0])} points |",
             f"| Raw rate | {percent(raw[0])}% | {percent(raw[1])}% | {percent(raw[1] - raw[0])} |",
             "| Corrected (95% interval) | " + " | ".join(interval(p[0] + "%", *p[1:]) for p in ppi) + f" | {interval(*change)} |",
             f"| Truth | {percent(true[0])}% | {percent(true[1])}% | {percent(true[1] - true[0])} |"]
    for line in lines:
        check("page: " + line, line in page, "not on the page")
    flat = re.sub(r"\s+(> )?", " ", page)
    text = (f"rose from {ppi[0][0]}% (95% CI {ppi[0][1]} to {ppi[0][2]}) to {ppi[1][0]}% ({ppi[1][1]} to {ppi[1][2]}), "
            f"a difference of {change[0]} percentage points ({change[1]} to {change[2]})")
    check("page: the sentence for the paper has the same numbers", text in flat, text)
    check("page: the raw change against the true one",
          f"{percent(raw[1] - raw[0])} points instead of {percent(true[1] - true[0])}" in flat)
    low, high = [float(rates[y][c]) for y in rates for c in ("ppi_ci_low",)], [float(rates[y]["ppi_ci_high"]) for y in rates]
    check("page: the truth is in all three intervals",
          all(a < t < b for a, t, b in zip(low, true, high))
          and float(diff["ci_low"]) < true[1] - true[0] < float(diff["ci_high"]))
    gains = sorted(round(float(rates[y]["gain"]), 1) for y in rates)
    check("page: the gain", f"about {gains[0]} to {gains[1]} times" in flat, gains)

    # the 2 x 2 table, counted here from the judged papers
    judged = rows(here / "judged_reference.csv")
    count = {(t, r): sum(1 for j in judged if (found[j["paper_id"]]["data"], j["data"]) == (t, r)) for t in "10" for r in "10"}
    check("200 papers are judged, with the truth", len(judged) == 200
          and all(j[i] == real[j["paper_id"]][i] for j in judged for i in ITEMS))
    check("page: the judged papers", f"| **The tool: 1** | {count['1', '1']} | {count['1', '0']} |" in page
          and f"| **The tool: 0** | {count['0', '1']} | {count['0', '0']} |" in page
          and f"wrong on {count['1', '0'] + count['0', '1']} of 200 papers" in flat, count)

    # what `pipx run` needs to know: the packages a script imports
    script = (EX / "fill_workbook.py").read_text(encoding="utf-8")
    head = re.search(r"^# /// script\n((?:# .*\n)+)# ///$", script, re.M)
    check("the script that `pipx run` starts names its package", "pipx run ../fill_workbook.py" in page and head is not None
          and '# dependencies = ["openpyxl"]' in head.group(1).splitlines(), script[:200])
    alone = re.findall(r"^(?:from|import) (\w+)", (EX / "make_papers.py").read_text(encoding="utf-8"), re.M)
    check("the script started with any Python needs no package", alone and all(m in sys.stdlib_module_names for m in alone)
          if sys.version_info >= (3, 10) else True, alone)
    check("batch_run.json has the versions that the page tells to report",
          {k: json.loads((here / "results" / "batch_run.json").read_text(encoding="utf-8")).get(k)
           for k in ("tool_version", "profile_version", "items_version")}
          == {k: rows(here / "results" / "papers.csv")[0][k] for k in ("tool_version", "profile_version", "items_version")})

    # refused: a folder that is not empty, and a paper without a truth
    code, out = run(work, work / "make_papers.py", "example")
    check("make_papers does not write into a folder with files", code != 0 and "new folder" in out, out)
    (here / "short.csv").write_text("paper_id,data\np001,1\n", encoding="utf-8")
    code, out = run(here, work / "fill_workbook.py", "judged.xlsx", "short.csv")
    check("fill_workbook refuses a paper it has no truth for", code != 0 and "Not in short.csv" in out, out)

print(f"{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
