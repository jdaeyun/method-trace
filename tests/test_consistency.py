"""Check that each items file and its profile agree (annotation/items.yaml
with thematic_synthesis, annotation/items_tte.yaml with
target_trial_emulation): every `match` must name a dimension, item or use
that exists in the profile. Run after changing either file."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher import load_profile  # noqa: E402
from judge import PART_NAMES  # noqa: E402

PAIRS = [("config/profiles/thematic_synthesis.yaml", "annotation/items.yaml"),
         ("config/profiles/target_trial_emulation.yaml", "annotation/items_tte.yaml")]
checks = []
for profile_file, items_file in PAIRS:
    print(f"-- {items_file} against {profile_file}")
    profile = load_profile(ROOT / profile_file)
    items = yaml.safe_load((ROOT / items_file).read_text(encoding="utf-8"))["items"]

    dimensions = {d: {i["name"] for i in its} for d, its in profile["dimensions"].items()}
    if profile.get("stages_as_items"):
        dimensions["stages"] = {s.get("name", s["id"]) for s in profile.get("stages", [])}

    def uses_of(dimension):
        """The use ids of a dimension: its own word list or tool_uses."""
        vocab = profile.get("use_vocabularies", {}).get(dimension, "tool_uses")
        return {u["id"] for u in profile.get(vocab, [])}

    for item in items:
        match = item.get("match")
        if not match:
            continue
        problems = []
        if match.get("dimension") not in dimensions:
            problems.append(f"dimension {match.get('dimension')!r} is not in the profile")
        elif "item" in match and match["item"] not in dimensions[match["dimension"]]:
            problems.append(f"item {match['item']!r} is not in dimension {match['dimension']!r}")
        if "parts" in match and (not isinstance(match["parts"], list)
                                 or any(p not in PART_NAMES for p in match["parts"])):
            problems.append(f"parts {match['parts']!r} are not part names")
        if "use" in match:
            if match["dimension"] not in profile.get("use_dimensions", []):
                problems.append(f"dimension {match['dimension']!r} has no uses")
            if match["use"] not in uses_of(match["dimension"]):
                problems.append(f"use {match['use']!r} is not a use of {match['dimension']!r}")
        checks.append(not problems)
        print(("ok  " if not problems else "NG  ") + item["id"]
              + ("" if not problems else "\n    " + "; ".join(problems)))

    # an active item without a match would be left out of the table quietly
    unmatched = [i["id"] for i in items if i.get("status") == "active" and not i.get("match")]
    checks.append(not unmatched)
    print(("ok  " if not unmatched else "NG  ") + "every active item has a match"
          + ("" if not unmatched else f"\n    {unmatched}"))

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
ok = (cited == code_version or (dev is not None and re.fullmatch(r"\d+\.\d+\.\d+", cited)
                                 and numbers(dev.group(1)) > numbers(cited))) \
    and citation.get("license") == "MIT"
checks.append(ok)
print(("ok  " if ok else "NG  ") + "CITATION.cff version and license"
      + ("" if ok else f"\n    CITATION.cff {citation.get('version')!r}, "
                       f"src/version.py {code_version!r}"))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
