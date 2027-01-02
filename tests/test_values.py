"""Test values.py: numbers taken out of made-up sentences and tables
(values.csv). All sentences are made up."""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from matcher import load_profile  # noqa: E402
from run import resolve_profile, run  # noqa: E402
from values import VALUE_COLUMNS, extract_values  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("OK  " if ok else "NG  ") + name + ("" if ok else f"  {detail}"))


I2 = r"\bI\s?(²|2|\^2)(?![\d.])|\bI-squared\b"
PROFILE = {"version": "0.0.1", "scope_rules": {"clause_delimiters": [";"]},
           "values": [{"name": "I2", "pattern": I2}]}


def values(sentence, entry=None, part="results"):
    profile = dict(PROFILE, values=[entry] if entry else PROFILE["values"])
    item = dict(page=3, part=part, section="Results", sentence=sentence)
    return [(r["value"], r["lower"], r["upper"], r["unit"], r["raw"])
            for r in extract_values([item], [], profile)]


cases = [
    ("I2 = 75.3%", "Heterogeneity was high (I2 = 75.3%).", [("75.3", "", "", "%", "75.3%")]),
    ("words between", "Heterogeneity was high (I2 of 80%).", [("80", "", "", "%", "80%")]),
    ("superscript sign", "I² was 45%.", [("45", "", "", "%", "45%")]),
    ("I-squared", "The I-squared statistic was 12 %.", [("12", "", "", "%", "12 %")]),
    ("interval in brackets",
     "I2 = 75% (95% CI 60–85) for the main analysis.", [("75", "60", "85", "%",
                                                            "75% (95% CI 60–85)")]),
    ("interval after a comma", "I2 was 64%, 95% CI 40 to 79.",
     [("64", "40", "79", "%", "64%, 95% CI 40 to 79")]),
    ("range from to", "I2 values ranged from 0% to 85%.", [("", "0", "85", "%", "0% to 85%")]),
    ("whole-number interval in square brackets", "I2 = 75% [60–85] in all.",
     [("75", "60", "85", "%", "75% [60–85]")]),
    ("interval labels ignore case", "I2 was 40% (95% ci 20 to 60).",
     [("40", "20", "60", "%", "40% (95% ci 20 to 60)")]),
    ("prediction interval after a comma, level with a decimal", "I2 was 40%, 95.0% PI 10–70.",
     [("40", "10", "70", "%", "40%, 95.0% PI 10–70")]),
    ("range with a hyphen", "I2 ranged 0%-85%.", [("", "0", "85", "%", "0%-85%")]),
    ("a spaced hyphen is not a range", "I2 was 40 -2 here.", [("40", "", "", "", "40")]),
    ("middle dot decimal", "I2 = 0·45 in the subgroup.", [("0.45", "", "", "", "0·45")]),
    ("number before the name is not taken", "A 75% I2 was seen.", []),
    ("too many words between",
     "I2 is a measure that we report in the next table with 4 columns.", []),
    ("not past a clause delimiter", "I2 was not given; 40 studies were pooled.", []),
    ("two values, one each", "I2 = 30% in adults and I2 = 60% in children.",
     [("30", "", "", "%", "30%"), ("60", "", "", "%", "60%")]),
    ("the 2 of a second name is not a value", "The I2 statistic (I2 = 45%) was used.",
     [("45", "", "", "%", "45%")]),
]
for name, sentence, want in cases:
    got = values(sentence)
    check(f"text: {name}", got == want, got)

check("a numbered citation is not a value",
      values("We used the I2 statistic [27] and I2 = 40%.") == [("40", "", "", "%", "40%")]
      and values("Heterogeneity was assessed with I2 [3, 4].") == [],
      values("We used the I2 statistic [27] and I2 = 40%."))
check("a whole-number bracket that does not hold the value is a citation",
      values("I2 was 0.8 [3, 4].") == [("0.8", "", "", "", "0.8")]
      and values("I2 = 75% [3-5].") == [("75", "", "", "%", "75%")],
      (values("I2 was 0.8 [3, 4]."), values("I2 = 75% [3-5].")))
check("the level of an interval is skipped whatever its case",
      values("I2 at the 95% Confidence level: 40%.") == [("40", "", "", "%", "40%")],
      values("I2 at the 95% Confidence level: 40%."))
rel = extract_values([dict(page=1, part="results", section="", sentence="An I2 > 50% was high and I2 = 30% low; I2 \u2265 94.7 in all; I2 of 12%.")], [], PROFILE)
check("relation: the sign before the number",
      [r["relation"] for r in rel] == [">", "=", "\u2265", ""], [(r["relation"], r["value"]) for r in rel])
rel = extract_values([dict(page=1, part="results", section="", sentence=(
    "An I2 greater than 50% was high; I2 of less than 25% low; I2 was at least 40%; "
    "I2 no more than 10%; I2 was greater than or equal to 75%; I2 of approximately 60%; "
    "I2 Above 30%; I2 in the hangover 5%."))], [], PROFILE)
check("relation: words read as the sign they stand for",
      [(r["relation"], r["value"]) for r in rel] ==
      [(">", "50"), ("<", "25"), (">=", "40"), ("<=", "10"), (">=", "75"), ("~", "60"),
       (">", "30"), ("", "5")], [(r["relation"], r["value"]) for r in rel])
check("relation words keep the offsets of the number",
      all(r["sentence"][int(r["start"]):int(r["end"])].startswith(r["value"]) for r in rel),
      [(r["start"], r["end"], r["raw"]) for r in rel])
check("the level of an interval is not a value",
      values("We will use the I2 statistic with 95 % confidence intervals.") == [],
      values("We will use the I2 statistic with 95 % confidence intervals."))
check("decimal comma only when the entry asks",
      values("I2 = 75,3%.") == [("75", "", "", "", "75")]
      and values("I2 = 75,3%.", dict(PROFILE["values"][0], decimal_comma=True))
      == [("75.3", "", "", "%", "75,3%")],
      (values("I2 = 75,3%."), values("I2 = 75,3%.", dict(PROFILE["values"][0], decimal_comma=True))))
check("Unicode minus", values("I2 = −0.5 here.") == [("-0.5", "", "", "", "−0.5")],
      values("I2 = −0.5 here."))
check("references are not read by default", values("I2 = 50%.", part="references") == [])
check("parts of the entry", values("I2 = 50%.", dict(PROFILE["values"][0], parts=["methods"])) == []
      and values("I2 = 50%.", dict(PROFILE["values"][0], parts=["results"])) != [])

row = extract_values([dict(page=3, part="results", section="Pooled", sentence="So I2 = 75%.")],
                     [], PROFILE, dict(paper_id="p1", file_sha256="abc"))[0]
check("row columns: offsets, source, ids, versions",
      set(row) == set(VALUE_COLUMNS) and row["sentence"][row["start"]:row["end"]] == "75%"
      and row["source"] == "text" and row["paper_id"] == "p1" and row["sentence_no"] == 0
      and row["profile_version"] == "0.0.1" and row["tool_version"], row)


def cell(row, col, text, role="body", header="", label=""):
    return dict(row=row, col=col, row_span=1, col_span=1, role=role, text=text,
                header=header, row_label=label)


table = dict(table="Table 2", page=5, caption="Pooled estimates", cells=[
    cell(1, 1, "Outcome", "header"), cell(1, 2, "OR", "header"), cell(1, 3, "I2 (%)", "header"),
    cell(2, 1, "Pain", label="Pain"), cell(2, 2, "1.4 (1.1-1.9)", header="OR", label="Pain"),
    cell(2, 3, "30", header="I2 (%)", label="Pain"),
    cell(3, 1, "Heterogeneity I2", label="Heterogeneity I2"),
    cell(3, 2, "12% (0-40)", header="OR", label="Heterogeneity I2"),
    cell(4, 1, "Mood", label="Mood"), cell(4, 2, "I2 = 55%", header="OR", label="Mood"),
    cell(5, 1, "I2, heterogeneity; OR, odds ratio.", "note")])
rows = extract_values([dict(page=5, part="tables_figures", section="Table 2",
                            sentence="Pain | 1.4 (1.1-1.9) | 30", in_table=True)],
                      [table], PROFILE)
got = sorted((r["row"], r["col"], r["value"], r["lower"], r["upper"], r["row_label"]) for r in rows)
check("table: name in the heading, the row label or the cell; rows marked in_table skipped",
      got == [(2, 3, "30", "", "", "Pain"), (3, 2, "12", "0", "40", "Heterogeneity I2"),
              (4, 2, "55", "", "", "Mood")], got)
r = next(r for r in rows if r["row"] == 2)
check("table row: source, caption, cell text as unit with offsets",
      r["source"] == "table" and r["table_caption"] == "Pooled estimates"
      and r["sentence"] == "Pain | I2 (%): 30" and r["sentence"][r["start"]:r["end"]] == "30",
      r)

rows = extract_values([dict(page=3, part="results", section="Pooled", sentence="So I2 = 75%.")],
                      [dict(table, check="no grid")], PROFILE)
check("table row: says when the table is doubtful, a value of the text does not",
      [(r["source"], r["table_check"]) for r in rows] == [("text", "")] + [("table", "no grid")] * 3, rows)
rows = extract_values([dict(page=3, part="results", section="Pooled", sentence="So I2 = 75%.")],
                      [dict(table, level="ordinary")], PROFILE)
check("table row: ... and how plain its layout is", [r["table_level"] for r in rows] == [""] + ["ordinary"] * 3, rows)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta><title-group><article-title>A made-up meta-analysis</article-title></title-group></article-meta></front>
<body><sec><title>Methods</title><p>We used a random-effects model and I<sup>2</sup> to describe heterogeneity.</p></sec>
<sec><title>Results</title><p>Heterogeneity was moderate (I<sup>2</sup> = 48%; 95% CI 20&#8211;70).</p>
<table-wrap id="t1"><label>Table 1</label><caption><p>Pooled estimates.</p></caption>
<table><thead><tr><th>Outcome</th><th>I<sup>2</sup></th></tr></thead>
<tbody><tr><td>Pain</td><td>30%</td></tr></tbody></table></table-wrap>
</sec></body></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "made_up.xml"
    path.write_text(XML, encoding="utf-8")
    prof = Path(tmp) / "meta.yaml"
    prof.write_text((ROOT / "tests/profiles/thematic_synthesis.yaml").read_text(encoding="utf-8")
                    + "\nvalues:\n  - name: I2\n    phrases: [I2, I-squared]\n"
                    "    parts: [results, tables_figures]\n", encoding="utf-8")
    (Path(tmp) / "items_ts.yaml").write_text((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    found = []
    run(load_profile(prof), path, values=found)
    got = sorted((r["source"], r["value"], r["lower"], r["upper"]) for r in found)
    check("run on XML with phrases: the Results sentence (with its interval after ';') "
          "and the table cell, not the Methods",
          got == [("table", "30", "", ""), ("text", "48", "20", "70")], got)

    from batch import batch  # noqa: E402
    out = Path(tmp) / "out"
    batch(prof, [path], out, log=None)
    with open(out / "values.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    check("batch writes values.csv when the profile has values",
          len(rows) == 2 and rows[0]["paper_id"] == "made_up" and rows[0]["file_sha256"], rows)
    check("the tables of XML papers have no check and no level",
          {(r["source"], r["table_check"], r["table_level"]) for r in rows} == {("table", "", ""), ("text", "", "")}, rows)
    out2 = Path(tmp) / "out2"
    batch(ROOT / "tests/profiles/thematic_synthesis.yaml", [path], out2, log=None)
    check("no values.csv without values in the profile", not (out2 / "values.csv").exists())

    from rulebook import rulebook  # noqa: E402
    book = rulebook(prof, ROOT / "tests" / "profiles" / "items_ts.yaml")
    check("the rule book lists the values", "## Values taken out" in book and "### I2" in book)

    from rulebook import value_lines  # noqa: E402
    got = [[line for line in value_lines({"values": [dict(name="I2", pattern="I2", **parts)]}, {}) if "arts" in line]
           for parts in ({}, dict(not_parts=["discussion", "abstract"]), dict(parts=["results"], not_parts=["abstract"]))]
    check("... with the parts that are left out",
          got == [["- Parts: all but `references`"],
                  ["- Parts: all but `references`", "- Never in the parts: `discussion`, `abstract`"],
                  ["- Parts: `results`", "- Never in the parts: `abstract`"]], got)

    bad = Path(tmp) / "bad.yaml"
    bad.write_text((ROOT / "tests/profiles/thematic_synthesis.yaml").read_text(encoding="utf-8")
                   + "\nvalues:\n  - name: I2\n", encoding="utf-8")
    try:
        load_profile(bad)
        refused = False
    except MethodTraceError:
        refused = True
    check("a value entry without a pattern is refused", refused)

# scope_rules.bracket_keeps_clause: a ";" inside brackets does not end the clause
from matcher import clauses  # noqa: E402

TAU = {"name": "tau2", "pattern": r"\btau2\b"}
text = "Pooled effects differed (tau2 reported; 0.04 for pain); 0.9 overall."
check("brackets: off, ';' in brackets ends the clause (no value)", values(text, TAU) == [])
kept = dict(PROFILE, scope_rules={"clause_delimiters": [";"], "bracket_keeps_clause": True}, values=[TAU])
got = [r["value"] for r in extract_values([dict(page=1, part="results", section="", sentence=text)], [], kept)]
check("brackets: on, the clause runs on inside the brackets", got == ["0.04"], got)
sent = "Data were coded (in NVivo; QSR) by two authors; Excel was used."
check("clauses: off splits inside brackets",
      [sent[a:b] for a, b in clauses(sent, [";"])][0] == "Data were coded (in NVivo")
check("clauses: on keeps the brackets, splits outside",
      [sent[a:b].strip() for a, b in clauses(sent, [";"], keep_brackets=True)]
      == ["Data were coded (in NVivo; QSR) by two authors", "Excel was used."])

from values import check_values  # noqa: E402
try:
    check_values({"values": [{"name": "I2", "pattern": "I2", "window": True}]})
    refused = False
except ValueError:
    refused = True
check("window: true is refused (not a number of words)", refused)

from values import fmt, relation  # noqa: E402
for text, want in (("I2 >=   50%", ">="), ("I2 < [12] 50%", "<"), ("x>=5", ">="),
                   ("I2 above [27] 50%", ">"), ("I2 of 50%", ""), ("I2 [3] 50%", ""),
                   ("I2 = 50%", "=")):
    got = relation(text, text.rindex("5"))
    check(f"relation of {text!r}", got == want, got)
# the 60-character window starts between ">" and "=": not read as "="
split = "I2 >=" + " " * 59 + "50%"
got = relation(split, split.rindex("5"))
check("relation: '=' of a '>=' cut by the window is not '='", got != "=", got)
cited = dict(table="Table 3", page=6, caption="", cells=[
    cell(1, 1, "Outcome", "header"), cell(1, 2, "I2 (%)", "header"),
    cell(2, 1, "Pain", label="Pain"), cell(2, 2, "[12] 75", header="I2 (%)", label="Pain")])
got = [r["value"] for r in extract_values([], [cited], PROFILE)]
check("table: a numbered citation in a cell is not its value", got == ["75"], got)
check("fmt of an infinite value", fmt(float("inf")) == "inf" and fmt(float("nan")) == "nan"
      and fmt(3.0) == "3", (fmt(float("inf")), fmt(float("nan"))))

# commas between groups of three digits are thousands separators
from values import ValueReader as _Reader  # noqa: E402
_plain, _comma = _Reader({}), _Reader({"decimal_comma": True})
_read = lambda t: tuple(_plain.read(t, 0)[k] for k in ("value", "lower", "upper"))  # noqa: E731
check("thousands separators", _read("1,234") == (1234, None, None)
      and _read("12,345.6 kg")[0] == 12345.6 and _read("1,234,567")[0] == 1234567
      and _read("1,234 (95% CI 1,100-1,400)") == (1234, 1100, 1400), _read("1,234 (95% CI 1,100-1,400)"))
check("no thousands separator: other groups, an interval, a decimal comma",
      _read("1,23")[0] == 1 and _read("60 (60,850)") == (60, 60, 850)
      and _comma.read("75,3", 0)["value"] == 75.3)
_dc = lambda t: tuple(_comma.read(t, 0)[k] for k in ("value", "lower", "upper"))  # noqa: E731
check("decimal comma with three decimals", _dc("0,123")[0] == 0.123 and _dc("1,234")[0] == 1.234
      and _dc("1,234,567")[0] == 1234567 and _dc("60 (60,850)") == (60, 60, 850)
      and _dc("0,750 (0,600-0,905)") == (0.75, 0.6, 0.905), _dc("0,750 (0,600-0,905)"))
_unit = lambda t: _plain.read(t, 0)["unit"]  # noqa: E731
check("the % of \"95% CI\" is not the unit of the value",
      [_unit(t) for t in ("0.75 (95% CI 0.60-0.90)", "0.75, 95% CI 0.60 to 0.90", "0.75 [0.6, 0.9]")]
      == ["", "", ""]
      and [_unit(t) for t in ("75% (95% CI 60-85)", "75 (95% CI 60%-85%)", "75 (95% CI 60-85%)",
                              "0 to 85%", "48%; 95% CI 20-70")] == ["%"] * 5)


# The group of a row goes with its value
rows = extract_values([], [dict(table="Table 3", page=6, caption="Guests", cells=[
    dict(cell(2, 2, "I2 = 41%", label="Male"), row_group="Sex"), dict(cell(3, 2, "I2 = 42%", label="Age"), row_group="")])], PROFILE)
got = [(r["row_group"], r["row_label"], r["value"]) for r in rows]
check("a value of a table has the group of its row", got == [("Sex", "Male", "41"), ("", "Age", "42")], got)

# parts and not_parts of an entry
_said = "I2 = 40% in all."
for _part, _rule, _want in (("results", {}, True), ("references", {}, False),
                            ("results", {"not_parts": ["results"]}, False), ("methods", {"not_parts": ["results"]}, True),
                            ("references", {"not_parts": ["results"]}, False),
                            ("references", {"parts": ["references"]}, True), ("methods", {"parts": ["results"]}, False),
                            ("results", {"parts": ["results", "methods"], "not_parts": ["results"]}, False)):
    _got = values(_said, {"name": "I2", "pattern": I2, **_rule}, _part)
    check(f"a value in {_part} with {_rule or 'no parts'}", [v[0] for v in _got] == (["40"] if _want else []), _got)

# Powers of ten, as the readers write them
for _text, _want in [("I2 = 1.2 \u00d7 10^-5 here", ("0.000012", "", "")), ("I2 = 5x10^6 here", ("5000000", "", "")),
                     ("I2 = 10^3 here", ("1000", "", "")), ("I2 = 3\u00b710^2 here", ("300", "", "")),
                     ("I2 = 0.00001 \u00d7 10^3 here", ("0.01", "", "")), ("I2 = 10^0.5 here", ("3.1622776601683795", "", "")),
                     ("I2 from 10^2 to 10^4 here", ("", "100", "10000")),
                     ("I2 = 2 \u00d7 10^3 (95% CI 1 \u00d7 10^3 to 4 \u00d7 10^3)", ("2000", "1000", "4000")),
                     ("I2 = 3 \u00d7 10 here", ("3", "", "")), ("I2 = 9 \u00d7 10^400 here", None)]:
    _got = [tuple(float(x) if x else "" for x in v[:3]) for v in values(_text)]
    check(f"power of ten: {_text}", _got == ([tuple(float(x) if x else "" for x in _want)] if _want else []), _got)
for _text, _want in [("I2 = 10^3-4 here", (None, 1000, 10000)), ("I2 = 1.2 \u00d7 10^3\u20134 here", (None, 1200, 12000)),
                     ("I2 = 10^3\u2013500 here", (None, 1000, 500)), ("I2 = 10^4-3 here", (10000, None, None)), ("I2 = 10^3\u20133 here", (1000, None, None)), ("I2 = 10^2\u201310^3 here", (None, 100, 1000)),
                     ("I2 = 5.25^a here", (5.25, None, None)), ("I2 = 5.0^2 here", (5, None, None))]:
    _got = [tuple(float(x) if x else None for x in v[:3]) for v in values(_text)]
    check(f"... {_text}", _got == [_want], _got)
from values import to_float  # noqa: E402
_got = [to_float(x) for x in ("+10^5", "-10^5", "--10^5", "10^999999999999", "lamps 10^3", "lamps 10^2.5")]
check("a sign alone before a power of ten, and what is no number", _got == [100000, -100000, None, None, None, None], _got)
check("a power of ten with a decimal comma",
      [v[0] for v in values("I2 = 4,5 \u00d7 10^2 here", {"name": "I2", "pattern": I2, "decimal_comma": True})] == ["450"])
check("... and raw is the whole number as written", values("I2 = 1.2 \u00d7 10^5 here")[0][4] == "1.2 \u00d7 10^5")

# A number with a footnote or citation number after it, as in the cells of tables
for _text, _want in [("I2 = 4^1 here", (4, None, None, "")), ("I2 = 0.47^2 (0.30-0.61)", (0.47, 0.3, 0.61, "")),
                     ("I2 = 0.47^2 (95% CI 0.30 to 0.61)", (0.47, 0.3, 0.61, "")), ("I2 = 0.47 (0.30^1-0.61^2)", (0.47, 0.3, 0.61, "")),
                     ("I2 = 12%^3 here", (12, None, None, "%")), ("I2 = 12^3% here", (12, None, None, "%")),
                     ("I2 = 36^1,2 (30-41)", (36, 30, 41, "")), ("I2 of 2.5^3 to 4.1^3", (None, 2.5, 4.1, "")),
                     ("I2 with ^3 = 7", (7, None, None, "")), ("I2 = 10^5 (10^4-10^6)", (100000, 10000, 1000000, ""))]:
    _got = [(*(float(x) if x else None for x in v[:3]), v[3]) for v in values(_text)]
    check(f"a raised number after it: {_text}", _got == [_want], _got)

# Several footnotes, and a range of them: before the value, and after it
for _text, _want in [("I2^1,2 = 47%", (47, None, None, "%")), ("I2 with ^1,2 = 7", (7, None, None, "")),
                     ("I2^1-3 = 47%", (47, None, None, "%")), ("I2 = 12^1-2 here", (12, None, None, "")),
                     ("I2 = 12^1\u20133 here", (12, None, None, "")), ("I2 = 4^1-2 (1-9)", (4, 1, 9, "")),
                     ("I2 = 12%^1-2 here", (12, None, None, "%")), ("I2 = 12^1,3-5 (10-14)", (12, 10, 14, "")),
                     ("I2 = 2.5^1-3 here", (2.5, None, None, "")), ("I2 = 50-60^1-2 here", (None, 50, 60, "")),
                     ("I2 = 12^1-47 here", (None, 12, 47, "")), ("I2 = 12%^1-47% here", (None, 12, 47, "%")),
                     ("I2 = -5^1-3 here", (None, -5, 3, "")),
                     ("I2 = 0.30^1-0.61^2 here", (None, 0.3, 0.61, "")), ("I2 = 5 \u00d7 10^3-4 here", (None, 5000, 50000, ""))]:
    _got = [(*(float(x) if x else None for x in v[:3]), v[3]) for v in values(_text)]
    check(f"several raised numbers: {_text}", _got == [_want], _got)
_noted = dict(table="Table 3", page=6, caption="", cells=[
    dict(row=k, col=2, role="body", header="I2", row_label="Hall", text=text) for k, text in enumerate(("12^1-2", "4%^1,2", "12^1-47"), 2)])
_got = [(r["value"], r["lower"], r["upper"], r["raw"]) for r in extract_values([], [_noted], PROFILE)]
check("... in a cell whose column has the name", _got == [("12", "", "", "12"), ("4", "", "", "4%"), ("", "12", "47", "12^1-47")], _got)
_got = [values(t)[0][4] for t in ("I2 of 2.5 to 4.1 here", "I2 of 2.5 to 4.1 % here", "I2 = 12^1-2 here")]
check("raw ends with the value, not with the space after it", _got == ["2.5 to 4.1", "2.5 to 4.1 %", "12"], _got)

# a power too large for a number, alone and as an end of a range
_got = [values(f"I2 = {t} here") for t in ("10^500", "10^2 to 10^500", "3 to 10^500", "10^500-3")]
check("no row without a number", _got == [[]] * 4, _got)
_got = [v[:3] for v in values("I2 = 10^500 here; I2 = 48% here")]
check("... the next value of the sentence has one", _got == [("48", "", "")], _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
