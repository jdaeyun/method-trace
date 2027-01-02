"""Check that each items file and its profile agree (tests/profiles/items_ts.yaml
with thematic_synthesis, tests/profiles/items_tte.yaml with
target_trial_emulation, annotation/items_transparency.yaml with
transparency, tests/profiles/items_cerqual.yaml with cerqual): every `match` must name a dimension, item or use
that exists in the profile, and an item with `supplements: true` needs an
entry with a supplement_pattern. Run after changing either file."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher import load_profile  # noqa: E402
from judge import NUMBER, match_problems, supplement_problems  # noqa: E402
from paper_values import numbers_too  # noqa: E402

PAIRS = [("tests/profiles/thematic_synthesis.yaml", "tests/profiles/items_ts.yaml"),
         ("tests/profiles/target_trial_emulation.yaml", "tests/profiles/items_tte.yaml"),
         ("config/profiles/transparency.yaml", "annotation/items_transparency.yaml"),
         ("tests/profiles/cerqual.yaml", "tests/profiles/items_cerqual.yaml")]
checks = []


def unanswered(profile, items):
    """Active items the tool gives nothing for: they would be left out of the
    tables quietly. A number item (kind: number) needs an entry of `values` with
    its id and per_paper, the item on eligibility nothing (a person decides),
    any other a match."""
    return [i["id"] for i in items if i.get("status") == "active" and not i.get("eligibility")
            and not (i["id"] in numbers_too(profile) if i.get("kind") == NUMBER else i.get("match"))]


for profile_file, items_file in PAIRS:
    print(f"-- {items_file} against {profile_file}")
    profile = load_profile(ROOT / profile_file)
    items = yaml.safe_load((ROOT / items_file).read_text(encoding="utf-8"))["items"]

    problems = {}
    for item_id, problem in match_problems(profile, items) + supplement_problems(profile, items):
        problems.setdefault(item_id, []).append(problem)
    for item in items:
        if not item.get("match"):
            continue
        found = problems.get(item["id"], [])
        checks.append(not found)
        print(("ok  " if not found else "NG  ") + item["id"]
              + ("" if not found else "\n    " + "; ".join(found)))

    # the profile names this items file (batch and rulebook use it by default)
    named = profile.get("items") == Path(items_file).name
    checks.append(named)
    print(("ok  " if named else "NG  ") + f"profile names {Path(items_file).name}")

    unmatched = unanswered(profile, items)
    checks.append(not unmatched)
    print(("ok  " if not unmatched else "NG  ") + "every active item has a match, or a number the profile takes out"
          + ("" if not unmatched else f"\n    {unmatched}"))

toy_items = [dict(id="I2", kind="number", status="active"), dict(id="tau2", kind="number", status="active"),
             dict(id="k", kind="number", status="active"), dict(id="is_review", eligibility=True, status="active"),
             dict(id="funding", status="active"), dict(id="data", status="active", match={"dimension": "d"}),
             dict(id="later", status="draft")]
found = unanswered({"values": [dict(name="I2", per_paper={"take": "first"}), dict(name="tau2")]}, toy_items)
ok = found == ["tau2", "k", "funding"]
checks.append(bool(ok))
print(("ok  " if ok else "NG  ") + "an active item needs a match, a number one value per paper, eligibility nothing"
      + ("" if ok else f"\n    {found}"))

# an item counting supplements whose entries have no supplement_pattern
toy = {"dimensions": {"levels": [{"name": "High", "pattern": "high"}]}}
toy_items = [{"id": "high", "supplements": True, "match": {"dimension": "levels", "item": "High"}}]
found = supplement_problems(toy, toy_items)
ok = len(found) == 1 and "supplement_pattern" in found[0][1]
toy["dimensions"]["levels"][0]["supplement_pattern"] = r"\w"
ok = ok and not supplement_problems(toy, toy_items)
checks.append(bool(ok))
print(("ok  " if ok else "NG  ") + "supplements: true needs a supplement_pattern")

# CITATION.cff names the same version as the code (a release updates both).
# Between releases the code is a development version of the next release
# ("0.2.0.dev0"), and CITATION.cff still names the last release.
import re  # noqa: E402
citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
code_version = re.search(r'__version__\s*=\s*"(.+?)"',
                         (ROOT / "src/version.py").read_text(encoding="utf-8")).group(1)
def numbers(v):
    return tuple(int(x) for x in v.split("."))


dev = re.fullmatch(r"(\d+\.\d+\.\d+)\.dev\d+", code_version)
cited = str(citation.get("version"))
# the version of a release, or the one before it: what has to be in CITATION.cff is another thing in each case
fits = (re.fullmatch(r"\d+\.\d+\.\d+", cited) is not None and numbers(dev.group(1)) > numbers(cited)) if dev else cited == code_version
ok = fits and citation.get("license") == "MIT"
checks.append(bool(ok))
print(("ok  " if ok else "NG  ") + "CITATION.cff version and license"
      + ("" if ok else f"\n    CITATION.cff {citation.get('version')!r}, "
                       f"src/version.py {code_version!r}"))

# Every link of the documents to a file of this repository leads to a file
# that git has: one left out by .gitignore is there for its author only.
import subprocess  # noqa: E402
from urllib.parse import unquote  # noqa: E402
OWN = re.compile(r"https://github\.com/jdaeyun/method-trace/(?:blob|tree)/main/")
LINK = re.compile(r"\]\(\s*([^)\s#]+)")
CODE = re.compile(r"^```.*?^```|(`+)(?!`).+?(?<!`)\1(?!`)", re.M | re.S)   # patterns in code look like links
if (ROOT / ".git").exists():
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    known = [ROOT / name for name in listed.stdout.decode("utf-8").split("\0") if name]
else:               # a download without git: only what was published is there
    known = [path for path in ROOT.rglob("*") if path.is_file()]
known = {path.resolve() for path in known}
known |= {folder for path in known for folder in path.parents}
missing, links = [], 0
for page in sorted(path for path in known if path.suffix == ".md" and path.exists()):
    for link in LINK.findall(CODE.sub("", page.read_text(encoding="utf-8"))):
        own = OWN.match(link)
        if not own and re.match(r"[a-z]+:", link):
            continue
        links += 1
        target = ROOT / unquote(link[own.end():]) if own else page.parent / unquote(link)
        if target.resolve() not in known:
            missing.append(f"{page.relative_to(ROOT)}: {link}")
ok = links > 0 and not missing
checks.append(bool(ok))
print(("ok  " if ok else "NG  ") + "links to files of the repository lead to files in git"
      + ("" if ok else "\n    " + "\n    ".join(missing or ["no link found"])))

# A link to a heading ("rates.md#which-one") leads to a heading of that page.
def headings(page):
    """The addresses GitHub gives the headings of a page."""
    text = re.sub(r"^```.*?^```", "", page.read_text(encoding="utf-8"), flags=re.M | re.S)
    names = (re.sub(r"\]\([^)]*\)", "", name).strip().lower() for name in re.findall(r"^#+ (.+)$", text, re.M))
    return {re.sub(r"[^\w\- ]", "", name).replace(" ", "-") for name in names}


missing, links = [], 0
for page in sorted(path for path in known if path.suffix == ".md" and path.exists()):
    for link, name in re.findall(r"\]\(\s*([^)\s#]*)#([^)\s]+)", CODE.sub("", page.read_text(encoding="utf-8"))):
        own = OWN.match(link)
        if not own and re.match(r"[a-z]+:", link):
            continue
        links += 1
        target = ROOT / unquote(link[own.end():]) if own else page.parent / unquote(link) if link else page
        if not target.exists() or name not in headings(target):
            missing.append(f"{page.relative_to(ROOT)}: {link}#{name}")
ok = links > 0 and not missing
checks.append(bool(ok))
print(("ok  " if ok else "NG  ") + "links to a heading lead to a heading of that page"
      + ("" if ok else "\n    " + "\n    ".join(missing or ["no link found"])))

# the versions of the packages: the same limits for pip install methodtrace and for the repository, and the exact ones within them
import re as _re  # noqa: E402


def check(name, ok, got=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {got}"))


def limits(text):
    return {name.lower(): (low, high) for name, low, high in _re.findall(r"^[ \"]*([A-Za-z]\w*)>=([\d.]+)(?:,<([\d.]+))?", text, _re.M)}


def number(version):
    return tuple(int(x) for x in version.split("."))


wanted = limits((ROOT / "requirements.txt").read_text(encoding="utf-8"))
project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
project = {**limits(project), **limits("\n".join(_re.findall(r'annotation = \["(.*)"\]', project)))}
check("requirements.txt and pyproject.toml ask for the same versions", len(wanted) == 4 and wanted == project, (wanted, project))
exact = {n.lower(): v for n, v in _re.findall(r"^(\w+)==([\d.]+)$", (ROOT / "requirements-lock.txt").read_text(encoding="utf-8"), _re.M)}
check("the exact versions are within these limits", set(exact) == set(wanted) and all(
    number(low) <= number(exact[n]) < number(high or "999") for n, (low, high) in wanted.items() if n in exact), exact)
measured = dict(_re.findall(r"(pypdfium2|pypdf) ([\d.]+\d)", (ROOT / "docs" / "pdf_vs_xml.md").read_text(encoding="utf-8")))
check("the exact versions are those of docs/pdf_vs_xml.md", len(measured) == 2 and all(exact[n] == v for n, v in measured.items()), (measured, exact))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
