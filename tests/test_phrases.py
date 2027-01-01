"""Test src/phrases.py: phrases in a profile, turned into patterns."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "thematic_synthesis.yaml"
checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


sys.path.insert(0, str(ROOT / "src"))
from matcher import load_profile, search  # noqa: E402
from phrases import PhraseError, expand_phrases, phrases_regex, to_regex  # noqa: E402


def finds(phrase, text):
    return [m.group(0) for m in re.finditer(to_regex(phrase), text, re.I)]


check("words joined by spaces or hyphens",
      finds("line by line", "coded line-by-line, then line by line") == ["line-by-line", "line by line"])
check("a whole word only", finds("log", "a blog and a log, logging") == ["log"])
check("* takes any ending", finds("cod*", "codes, coding and coded") == ["codes", "coding", "coded"])
check("a/b/c is any one of them",
      finds("screened/screening", "screening was screened") == ["screening", "screened"])
check("[word] may be there or not",
      finds("[the] full text*", "the full texts and full text") == ["the full texts", "full text"])
check("an optional last word",
      finds("studies [included]", "studies included; studies") == ["studies included", "studies"])
check("... allows up to 5 words between, in the sentence",
      finds("excluded ... quality", "excluded on the basis of quality") == ["excluded on the basis of quality"]
      and not finds("excluded ... quality", "excluded. The quality")
      and not finds("excluded ... quality", "excluded for one two three four five six quality"))
check("optional words one after another, also at the end",
      finds("foo [bar] [baz]", "foo. foo bar. foo baz. foo bar baz.")
      == ["foo", "foo bar", "foo baz", "foo bar baz"])
check("a gap between a word and an optional one ends a phrase",
      finds("foo ... bar [baz]", "foo one bar. foo one bar baz.") == ["foo one bar", "foo one bar baz"])
check("optional words before the first word that must be there",
      finds("[a] [b] foo", "a b foo; b foo; foo") == ["a b foo", "b foo", "foo"])
check("...2 allows up to 2 words", finds("excluded ...2 quality", "excluded for low quality")
      and not finds("excluded ...2 quality", "excluded on the basis of quality"))
check("other characters are taken as written", finds("Atlas.ti", "ATLAS.ti and Atlasxti") == ["ATLAS.ti"])
check("several phrases: any of them",
      re.search(phrases_regex(["NVivo", "free cod*"]), "free coding", re.I) is not None)

bad = []
for phrase in ["", "   ", "co*de", "[the]", "... quality", "quality ...", "a//b", "[the", "a]",
               "foo ... [bar]", "[foo] ... bar"]:
    try:
        to_regex(phrase)
        bad.append(phrase)
    except PhraseError:
        pass
check("invalid phrases are refused", not bad, bad)

# entries without phrases are read unchanged; a profile without any
# phrases is read exactly as it is
raw = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
loaded_bundled = load_profile(PROFILE)
PHRASE_KEYS = {"phrases", "unless_phrases", "near_phrases"}
changed = [e["name"] for d, entries in raw["dimensions"].items()
           for e, f in zip(entries, loaded_bundled["dimensions"][d])
           if not PHRASE_KEYS & set(e) and e != f]
check("entries without phrases are read unchanged", not changed, changed)
LISTS = ("stages", "tool_uses", "checking_stages")
changed = [e.get("id") for k in LISTS for e, f in zip(raw.get(k) or [], loaded_bundled.get(k) or [])
           if "phrases" not in e and e != f]
check("stages and use words without phrases are read unchanged", not changed, changed)
plain = {k: v for k, v in raw.items() if k != "dimensions" and k not in LISTS}
check("parts of the profile without phrases are read unchanged",
      all(loaded_bundled[k] == v for k, v in plain.items()))
check("phrases of a stage are added to its patterns",
      all(len(f["exact_patterns"]) == len(e.get("exact_patterns") or []) + len(e.get("phrases") or [])
          for e, f in zip(raw["stages"], loaded_bundled["stages"])))

# phrases in each place they are allowed, in a copy of the bundled profile
profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
profile["dimensions"]["test_phrases"] = [
    {"name": "Card sorting", "phrases": ["card sort*", "[the] pile sort*"],
     "unless_phrases": ["card sort* ... survey"]},
    {"name": "Both", "pattern": r"\bwhiteboards?\b", "phrases": ["flip chart*"]}]
profile["stages"][0]["phrases"] = profile["stages"][0].get("phrases", []) + ["coded each sentence"]
profile["tool_uses"][0]["phrases"] = profile["tool_uses"][0].get("phrases", []) + ["sorted the references"]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "p.yaml"
    path.write_text(yaml.safe_dump(profile, allow_unicode=True), encoding="utf-8")
    loaded = load_profile(path)
    sentences = ["Themes were developed by card sorting with the team.",
                 "A card sort was part of the survey design.",
                 "Codes were drawn on a whiteboard and a flip chart.",
                 "We coded each sentence of the findings.",
                 "We sorted the references in EndNote."]
    rows = search(sentences, loaded)
items = {(r["sentence"][:12], r["item"]) for r in rows}
check("phrases of a dimension entry match", ("Themes were ", "Card sorting") in items, items)
check("unless_phrases leave a sentence out", ("A card sort ", "Card sorting") not in items)
check("pattern and phrases together", ("Codes were d", "Both") in items)
check("phrases of a stage match", ("We coded eac", "Stage 1: line-by-line coding") in items)
endnote = [r for r in rows if r["item"] == "EndNote"]
check("phrases of a use word list decide the use",
      endnote and endnote[0]["use"] == "reference_management", endnote)
check("phrase keys are gone after reading", "phrases" not in loaded["dimensions"]["test_phrases"][0]
      and "unless_phrases" not in loaded["dimensions"]["test_phrases"][0])

try:
    expand_phrases({"dimensions": {"tools": [{"name": "X", "phrases": ["co*de"]}]}})
    message = ""
except PhraseError as e:
    message = str(e)
check("an invalid phrase names where it is", "dimension tools, X" in message, message)
try:
    expand_phrases({"dimensions": {"tools": [{"name": "X"}]}})
    message = ""
except PhraseError as e:
    message = str(e)
check("an entry needs a pattern or phrases", "no pattern" in message, message)

r = subprocess.run([sys.executable, str(ROOT / "src" / "cli.py"), "phrase", "free cod*",
                    "--try", "Free coding was used."], capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
check("methodtrace phrase shows the pattern and tries it",
      r.returncode == 0 and r"\bfree[" in r.stdout and "matches" in r.stdout, r.stdout + r.stderr)

own = expand_phrases({"use_vocabularies": {"checking": "my_words"},
                      "my_words": [{"id": "w", "phrases": ["double check*"]}],
                      "tool_uses": [{"id": "t", "phrases": ["free code*"]}]})
check("phrases of a word list named in use_vocabularies are expanded",
      own["my_words"][0].get("patterns") and "phrases" not in own["my_words"][0]
      and own["tool_uses"][0].get("patterns"), own)

# an empty phrase list is a profile error, not "(?:...)|(?:)", which
# matches every sentence (review 8)
try:
    expand_phrases({"dimensions": {"d": [{"name": "x", "pattern": "abc", "unless": "zzz",
                                          "unless_phrases": []}]}})
    check("empty unless_phrases refused", False)
except PhraseError as e:
    check("empty unless_phrases refused", "empty list" in str(e) and "x" in str(e), e)
try:
    phrases_regex([])
    check("phrases_regex([]) refused", False)
except PhraseError:
    check("phrases_regex([]) refused", True)
try:
    to_regex("a//b")
    check("an empty word between slashes named as such", False)
except PhraseError as e:
    check("an empty word between slashes named as such", "empty word" in str(e), e)

# a run of hyphens after the words before a gap: no exponential backtracking
import time as _time  # noqa: E402
for ph in ("higher order ... theme", "higher ...9 theme"):
    pattern = re.compile(to_regex(ph), re.I)
    started = _time.perf_counter()
    for text in ("higher order " + "-" * 400 + " x", "higher order " + "a-" * 400 + " x"):
        pattern.search(text)
    check(f"{ph}: a run of hyphens is searched quickly", _time.perf_counter() - started < 1,
          _time.perf_counter() - started)
pattern = re.compile(to_regex("higher order ...1 theme"), re.I)
check("a skipped word holds no hyphen: well-known is two words",
      pattern.search("higher order known theme")
      and not pattern.search("higher order well-known theme"))

# one phrase as text is a list of one; null or a number is refused
one = expand_phrases({"stages": [{"id": "s", "phrases": "line by line"}],
                      "dimensions": {"d": [{"name": "x", "phrases": "abc"}]}})
check("one phrase as text: a list of one",
      one["stages"][0]["exact_patterns"] == [to_regex("line by line")]
      and one["dimensions"]["d"][0]["pattern"] == to_regex("abc"), one)
for bad in (None, 5, ["a", None]):
    try:
        expand_phrases({"stages": [{"id": "s", "phrases": bad}]})
        check(f"stage phrases {bad!r} refused", False)
    except PhraseError as e:
        check(f"stage phrases {bad!r} refused", "list of phrases" in str(e), e)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
