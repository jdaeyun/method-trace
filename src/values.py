"""Take numbers out of papers: one row per value (values.csv).

The tool takes numbers out; it does no statistics. A profile lists its values under `values`:

    values:
      - name: I2
        pattern: '\\bI\\s?(\\u00b2|2|\\^2)(?![\\d.])|\\bI-squared\\b'   # or phrases
        parts: [abstract, results, tables_figures]   # default: all but references
        window: 4            # words allowed between the name and the number
        decimal_comma: false # read "75,3" as 75.3
        p_values: false      # true: take the number of "p = 0.02" after the name too
        per_paper: ...       # one number per paper (paper_values.py)

In the text, a value is the first number after the name, in the same
clause (not past a clause delimiter of the profile or the end of the
sentence), with at most `window` words between them ("I2 = 75%",
"I2 of 80%", "I2 was 0.45"). A number before the name is not taken,
nor a numbered citation in square brackets ("I2 statistic [27]"),
nor the level of an interval ("95% CI", any case). Two whole numbers
in square brackets right after a value that lies between them are an
interval, not a citation ("75% [60-85]").
Other matches of the name are masked first, so the "2" of a second
"I2" is not a value. Right after the number may come an interval in
brackets ("(95% CI 60-85)", "[0.7, 0.9]") or after a comma or
semicolon ("75%, 95% CI 60 to 85", "48%; 95% CI 20-70", across a
clause delimiter): lower and upper. "from 0% to 85%", "0%-85%"
(number to number; a hyphen only with no space on either side) is a
range, and so is "between 0% and 85%": value empty, lower and upper
given. A P value after the name ("I2 (p = 0.02)") is not its value,
unless the entry has p_values: true (for a name such as "significant").
`relation` is
the comparison written right before the number ("I2 > 50%": a
bound or cut-off, not an estimate; "=" when written): a sign as
written, or words given as a sign (RELATION_WORDS: "greater than" >,
"at least" >=, "no more than" <=, "approximately" ~ ...). The words of
the relation do not count in `window` ("I2 was greater than or equal
to 50%").

In tables (the cells of run.read_paper's tables, whatever table_text
says), a body cell gives a value if the name is in its column heading,
its row label or its own text: the first number of the cell (after the
name, if the name is in the cell).

Which analysis a value belongs to is not guessed: the section, the
caption, the row label and the sentence are given as clues. Numbers are
read with a Unicode minus, an en dash or hyphen before a number at the
start, a middle dot as decimal point, and with a power of ten
("1.2 \u00d7 10^-5" is 0.000012); `raw` keeps the text as written.
"""
import csv
import re
from decimal import Decimal

if __package__:
    from .matcher import bracketed, rx
    from .profile_options import check_parts, scope_rule
    from .sentences import TIMES
    from .version import __version__
else:
    from matcher import bracketed, rx
    from profile_options import check_parts, scope_rule
    from sentences import TIMES
    from version import __version__

VALUE_COLUMNS = ["paper_id", "item", "relation", "value", "lower", "upper", "unit", "raw",
                 "source",
                 "page", "part", "section", "sentence_no", "start", "end", "sentence",
                 "table", "table_caption", "row", "col", "row_group", "row_label", "file_sha256",
                 "tool_version", "profile_version", "table_check", "table_level", "used"]

MINUS = "\u2212"
DASHES = "\u2013\u2014\u2012"
# a numbered citation ("[27]", "[75, 76]", "[3-5]"): whole numbers only, so
# an interval in square brackets ("[0.7, 0.9]", "[95% CI ...]") is kept
CITATION = re.compile(r"\[\s*\d+(?:\s*[,\u2013\u2014-]\s*\d+)*\s*\]")
# ... unless it is an interval of whole numbers right after a value that
# lies inside it ("75% [60-85]"); "0.8 [3, 4]" stays a citation
WHOLE_INTERVAL = re.compile(r"\[\s*(\d+)\s*[-,\u2013\u2014]\s*(\d+)\s*\]")
VALUE_BEFORE = re.compile(r"(?<![\w.])(\d+(?:[.·]\d+)?)\s?%?\s*$")
# a comparison sign written right before the number ("I2 > 50%"): the
# value is then a bound or a cut-off, not an estimate (column relation)
# Between the sign (or words) and the number only spaces and numbered
# citations ("I2 < [12] 50%", "I2 >=   50%")
RELATION_GAP = r"(?:\s|\[\s*\d+(?:\s*[,\u2013\u2014-]\s*\d+)*\s*\])"
# "=" not as the second half of ">=" or "<=" (the window may start
# between the two characters; search with pos sees the one before)
RELATION = re.compile(r"(<=|>=|[<>\u2264\u2265\u2248~]|(?<![<>])=)" + RELATION_GAP + "*$")
# the same in words, as the sign they stand for; longer phrases first
# (the earliest start wins: "no less than" before "less than")
RELATION_WORDS = [
    (">=", r"greater than or equal to|more than or equal to|higher than or equal to"
           r"|at least|no less than|not less than|no lower than|not lower than"
           r"|no fewer than|not fewer than"),
    ("<=", r"less than or equal to|lower than or equal to|smaller than or equal to"
           r"|at most|no more than|not more than|no greater than|not greater than"
           r"|no higher than|not higher than|not exceeding"),
    (">", r"greater than|more than|higher than|larger than|above|over|exceeding|exceeded"),
    ("<", r"less than|lower than|smaller than|fewer than|below|under"),
    ("=", r"equal to|equals|equalled|equaled"),
    ("~", r"approximately|about|around|roughly|circa|nearly"),
]
RELATION_WORD = re.compile(
    r"(?<![\w-])(?:" + "|".join(f"(?P<r{i}>{words})" for i, (_, words) in
                                 enumerate(RELATION_WORDS)) + r")\s" + RELATION_GAP + "*$",
    re.IGNORECASE)


# "P =", "p value of", "P-value <" right before a number: it is a P value,
# not a value of the name before it ("I2 (p = 0.02)"), unless in percent
P_VALUE = re.compile(r"(?<![\w-])p(?:\s?[-\u2010\u2011\u2013]?\s?values?)?(?:\s+(?:of|was|were|is|are))?\s*$",
                     re.IGNORECASE)


def is_p_value(text, v, pos):
    """True if the number v (ValueReader.read) is written as a P value
    after pos in text."""
    sign, begin = relation_span(text, v["start"])
    p = P_VALUE.search(text[pos:max(pos, begin)])
    # a bare "p" needs a sign after it ("I2 p 45" is no P value)
    return bool(p and not v["unit"] and (sign or len(p[0].strip()) > 1))


# "1,234", "12,345,678": commas between groups of three digits
THOUSANDS = r"[1-9]\d{0,2}(?:,\d{3})+(?!\d)"
# with decimal_comma only two groups or more: "1,234" is 1.234 there
MILLIONS = r"[1-9]\d{0,2}(?:,\d{3}){2,}(?!\d)"
# a power of ten, as the readers write it ("10^5", "10^-5"), and what stands
# between it and the number before it ("1.2 \u00d7 10^-5", "5x10^6")
POWER = r"10\^[-+]?\d{1,3}(?:\.\d+)?"
BEFORE_POWER = rf"\s?[{TIMES}]\s?"
# a footnote or citation number after a number in a cell ("0.47^2", "12%^1,2")
NOTE_MARK = r"\^\d{1,3}(?:,\d{1,3})*(?![\w.])"
# footnotes, also with a range among them ("^1-3", "^1,3-5"), and the last number of it (mask_notes)
NOTE_LIST = re.compile(rf"\^\d{{1,3}}(?:[-{MINUS}{DASHES},]\d{{1,3}})*(?![\w.%^])")
NOTE_RANGE = re.compile(rf"[-{MINUS}{DASHES}](\d+)$")
FIRST_NOTE = re.compile(r"\^\d+")
ENDS_IN_TEN = re.compile(r"(?<!\d)10$")
# the second of two exponents: "10^3-4" is from 10^3 to 10^4
NEXT_EXPONENT = re.compile(rf"[-{MINUS}{DASHES}](\d{{1,2}})(?![\w.,^]|\s?[{TIMES}%])")


def number_regex(decimal_comma=False):
    """A number: optional sign, digits, optional decimals (point, middle
    dot, and with decimal_comma a comma: "75,3", "0,123"). Commas between
    groups of three digits are thousands separators ("1,234"; with
    decimal_comma only "1,234,567"). A power of ten after it is part of it."""
    dec = r"(?!·10\^)(?:[.·]" + (r"|," if decimal_comma else "") + r")\d+"      # "3·10^2" is 300
    whole = rf"(?:{MILLIONS if decimal_comma else THOUSANDS}|\d+)"
    return rf"(?<![\w.^])[-{MINUS}{DASHES}]?(?:{POWER}|{whole}(?:{dec})?(?:{BEFORE_POWER}{POWER})?)(?![\w])"


def to_float(text, decimal_comma=False):
    """The value of a number as written ("75,3" only after number_regex
    allowed it)."""
    t = text.strip()
    for d in MINUS + DASHES:
        t = t.replace(d, "-")
    power = re.search(rf"(?:{BEFORE_POWER})?10\^(.+)$", t)
    if power:       # as decimals: 1.2 x 0.00001 is not quite 0.000012
        number = t[:power.start()]
        number = to_float(number + "1" if number in ("", "-", "+") else number, decimal_comma)
        if number is None:
            return None
        try:
            value = (number * 10 ** float(power[1]) if "." in power[1]
                     else float(Decimal(repr(number)).scaleb(int(power[1]))))
        except (ValueError, ArithmeticError):        # no number, or too large a power
            return None
        return value if abs(value) < float("inf") else None
    if not decimal_comma or t.count(",") > 1:
        t = t.replace(",", "")                   # thousands separators
    t = t.replace("·", ".").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def fmt(x):
    """A float as text without a needless ".0"."""
    if x is None:
        return ""
    return str(int(x)) if abs(x) < 1e15 and x == int(x) else repr(x)


class ValueReader:
    """The number forms of one value entry."""

    def __init__(self, entry):
        self.decimal_comma = bool(entry.get("decimal_comma", False))
        num = number_regex(self.decimal_comma)
        self.num = re.compile(num)
        pct = rf"(?:{NOTE_MARK})?(?:\s?%)?(?:{NOTE_MARK})?"
        sep = rf"\s*(?:to|[-{DASHES},;])\s*"
        label = (r"(?:\d{2}(?:[.·]\d)?\s?%\s*)?(?:CI|CrI|UI|PI|confidence\s+intervals?|"
                 r"credible\s+intervals?|uncertainty\s+intervals?|prediction\s+intervals?)?"
                 r"\s*[:=,]?\s*")
        # an interval right after the value: in brackets, or after ", 95% CI"
        self.interval = re.compile(
            rf"{pct}\s*(?:[(\[]\s*{label}(?P<lo>{num}){pct}{sep}(?P<hi>{num}){pct}\s*[)\]]"
            rf"|[,;]\s*\d{{2}}(?:[.·]\d)?\s?%\s*(?:CI|CrI|UI|PI|confidence\s+intervals?|"
            rf"credible\s+intervals?|uncertainty\s+intervals?|prediction\s+intervals?)"
            rf"\s*[:=,]?\s*(?P<lo2>{num}){pct}{sep}(?P<hi2>{num}){pct})", re.IGNORECASE)
        # a range: "to", a dash, or a hyphen with no space on either side
        # ("0%-85%"; "40 -2" is two numbers)
        self.range = re.compile(
            rf"{pct}\s*(?:to|[{DASHES}]|(?<!\s)-(?!\s))\s*(?P<hi>{num}){pct}", re.IGNORECASE)
        # "between 81% and 88%"
        self.between = re.compile(rf"{pct}\s+and\s+(?P<hi>{num}){pct}", re.IGNORECASE)
        self.unit = re.compile(rf"(?:{NOTE_MARK})?\s?%")
        self.before_note = re.compile(rf"({num})(?:\s?%)?\s?$")      # the number before a note (mask_notes)

    def number(self, text):
        return to_float(text, self.decimal_comma)

    def read(self, text, pos, limit=None):
        """The first number at or after pos in text (starting before
        limit, if given): dict with value, lower, upper, unit, start, end
        (offsets of the whole value as written), or None. The interval
        after it may run past limit ("48%; 95% CI 20-70")."""
        m = self.num.search(text, pos)
        # the level of an interval ("95% CI", "95 % confidence") is not a value
        while m and LEVEL.match(text, m.end()):
            m = self.num.search(text, m.end())
        if not m or (limit is not None and m.start() >= limit):
            return None
        out = dict(value=self.number(m.group(0)), lower=None, upper=None, unit="",
                   start=m.start(), end=m.end())
        ends = []
        u = self.unit.match(text, m.end())
        if u:
            out["unit"] = "%"
        iv = self.interval.match(text, m.end())
        rg = self.range.match(text, m.end()) if not iv else None
        if not iv and not rg and BETWEEN.search(text, max(0, m.start() - 12), m.start()):
            rg = self.between.match(text, m.end())
        begin, caret, power = m.group(0).partition("10^")
        higher = NEXT_EXPONENT.match(text, m.end()) if power.isdigit() else None
        if higher and int(higher[1]) <= int(power):     # "10^3-1" is no range: the power alone
            return out if out["value"] is not None else None
        if higher:
            out.update(lower=out["value"], upper=self.number(begin + caret + higher[1]), value=None, end=higher.end())
        elif iv:
            lo, hi = ("lo", "hi") if iv.group("lo") else ("lo2", "hi2")
            out.update(lower=self.number(iv.group(lo)), upper=self.number(iv.group(hi)),
                       end=iv.end())
            ends = [iv.end(lo), iv.end(hi)]
        elif rg:
            out.update(lower=out["value"], upper=self.number(rg.group("hi")), value=None,
                       end=rg.end())
            ends = [rg.end("hi")]
        elif u:
            out["end"] = u.end()
        # "%" after a number of the interval, not the one of "95% CI"
        if any(self.unit.match(text, e) for e in ends):
            out["unit"] = "%"
        # a power that no number holds ("10^500") is none, nor is a range with such an end
        return None if out["value"] is None and (out["lower"] is None or out["upper"] is None) else out


LEVEL = re.compile(r"\s?%\s*(?:CI|CrI|UI|PI|C\.I\.|confidence|credible|prediction|"
                   r"uncertainty)\b", re.IGNORECASE)
WORD = re.compile(r"[^\W\d_]+")
BETWEEN = re.compile(r"\bbetween\s*$", re.IGNORECASE)


def clause_end(text, pos, delimiters, keep_brackets=False):
    """Where the clause that starts at pos ends (a delimiter or the end).
    keep_brackets: a delimiter inside brackets opened before it does not
    end the clause (scope_rules.bracket_keeps_clause)."""
    inside = bracketed(text) if keep_brackets else None
    ends = []
    for d in delimiters:
        e = text.find(d, pos)
        while e >= 0 and inside and inside[e]:
            e = text.find(d, e + 1)
        if e >= 0:
            ends.append(e)
    return min(ends) if ends else len(text)


def values_in_text(text, entry, reader, delimiters, keep_brackets=False):
    """Values of one entry in a sentence: list of (name match span, value dict)."""
    pattern = rx(entry["pattern"], entry.get("case_sensitive", False))
    names = list(pattern.finditer(text))
    if not names:
        return []
    # mask every name match, so its own digits are not values, and
    # numbered citations ("I2 statistic [27]")
    masked = mask_notes(mask_spans(text, [n.span() for n in names] + citation_spans(text)), reader)
    window = entry.get("window", 4)
    out, used = [], set()
    for n in names:
        end = clause_end(masked, n.end(), delimiters, keep_brackets)
        v = reader.read(masked, n.end(), end)
        if not v or not entry.get("p_values") and is_p_value(masked, v, n.end()):
            continue
        # the words of a relation ("greater than") do not count in window
        between = masked[n.end():max(n.end(), relation_span(masked, v["start"])[1])]
        if len(WORD.findall(between)) > window or v["start"] in used:
            continue
        used.add(v["start"])
        out.append(((n.start(), n.end()), v))
    return out


def citation_spans(text):
    """Spans of the numbered citations in text ("[27]"), not intervals
    right after a value ("75% [60-85]")."""
    return [c.span() for c in CITATION.finditer(text) if not interval_after_value(text, c)]


def mask_spans(text, spans):
    """text with the characters of spans as spaces (same length)."""
    masked = list(text)
    for span in spans:
        for i in range(*span):
            masked[i] = " "
    return "".join(masked)


def mask_notes(text, reader):
    """text without the numbers of footnotes that could be read as values: all
    of them where they stand after no number ("I2^1,2 = 47%", the name
    masked before), and after a number the range among them ("12^1-2").
    "12^1-47" may be a range of values, from 12 (note 1) to 47: the last number
    is a note's if it is not larger than the value, or if the value has
    decimals and it has none."""
    spans = []
    for m in NOTE_LIST.finditer(text):
        if ENDS_IN_TEN.search(text[:m.start()]):      # a power of ten ("5x10^6", "10^3-4")
            continue
        before = reader.before_note.search(text, 0, m.start())
        last = NOTE_RANGE.search(m.group(0))
        if not before:
            spans.append(m.span())
        elif last:
            value = reader.number(before.group(1))
            if value is not None and (int(last.group(1)) <= value or value != int(value)):
                spans.append((FIRST_NOTE.match(text, m.start()).end(), m.end()))      # "12^1" is left
    return mask_spans(text, spans)


def interval_after_value(text, citation):
    """True if a CITATION match is an interval of whole numbers right
    after a value inside it ("75% [60-85]", "75 [60, 85]")."""
    m = WHOLE_INTERVAL.fullmatch(citation.group(0))
    v = VALUE_BEFORE.search(text, max(0, citation.start() - 20), citation.start())
    if not m or not v:
        return False
    return int(m.group(1)) <= to_float(v.group(1)) <= int(m.group(2))


def relation_span(text, start):
    """The comparison right before a number at start: (sign, where it
    starts), or ("", start). A sign as written ("<", ">=", "\u2264",
    "=" included); words as the sign they stand for ("greater than" >)."""
    # search with pos, not a slice, so that ">=" is not read as "=" when
    # the window starts between its two characters
    lead = max(0, start - 60)
    m = RELATION.search(text, lead, start)
    if m:
        return m.group(1), m.start(1)
    # search with pos, not a slice: the look-behind sees the letter
    # before lead ("hangover 5" is not "over")
    m = RELATION_WORD.search(text, lead, start)
    if m:
        k = next(i for i in range(len(RELATION_WORDS)) if m.group(f"r{i}"))
        return RELATION_WORDS[k][0], m.start()
    return "", start


def relation(text, start):
    """The comparison right before a number (see relation_span), or ""."""
    return relation_span(text, start)[0]


def value_row(entry, v, text, **fields):
    return dict(fields, item=entry["name"], relation=relation(text, v["start"]),
                value=fmt(v["value"]), lower=fmt(v["lower"]),
                upper=fmt(v["upper"]), unit=v["unit"], raw=text[v["start"]:v["end"]],
                start=v["start"], end=v["end"], sentence=text)


def entry_parts(entry):
    """A function: whether the entry reads a part (its parts, else all but
    the references; never its not_parts)."""
    parts, never = entry.get("parts"), entry.get("not_parts") or []
    return lambda p: (p in parts if parts else p != "references") and p not in never


def extract_values(items, tables, profile, meta=None):
    """Value rows (VALUE_COLUMNS) of one paper. items: the sentence
    dicts of run.read_paper (rows marked in_table are left to the
    tables); tables: its tables with cells; meta: paper_id,
    file_sha256 and other columns for every row."""
    meta = dict(meta or {}, tool_version=__version__,
                profile_version=str(profile.get("version", "")))
    delimiters = scope_rule(profile, "clause_delimiters")
    keep_brackets = bool(scope_rule(profile, "bracket_keeps_clause"))
    rows = []
    for entry in profile.get("values") or []:
        reader = ValueReader(entry)
        part_ok = entry_parts(entry)
        for i, it in enumerate(items):
            if it.get("in_table") or not part_ok(it["part"]):
                continue
            for _, v in values_in_text(it["sentence"], entry, reader, delimiters, keep_brackets):
                rows.append(value_row(entry, v, it["sentence"], source="text",
                                      page=it["page"], part=it["part"],
                                      section=it["section"], sentence_no=i))
        if not part_ok("tables_figures"):
            continue
        pattern = rx(entry["pattern"], entry.get("case_sensitive", False))
        for t in tables or []:
            for c in t["cells"]:
                if c["role"] != "body" or not c["text"]:
                    continue
                head = c["header"].rstrip(": ")
                unit = f"{head}: {c['text']}" if head else c["text"]
                if c["row_label"] and c["col"] != 1:
                    unit = f"{c['row_label']} | {unit}"
                offset = len(unit) - len(c["text"])
                if pattern.search(c["text"]):
                    found = [v for _, v in values_in_text(c["text"], entry, reader, delimiters, keep_brackets)]
                elif pattern.search(head) or (c["col"] != 1 and pattern.search(c["row_label"])):
                    # a numbered citation in the cell is not its value
                    # ("[12] 75%"), as in running text
                    masked = mask_notes(mask_spans(c["text"], citation_spans(c["text"])), reader)
                    v = reader.read(masked, 0)
                    found = [v] if v and (entry.get("p_values") or not is_p_value(masked, v, 0)) else []
                else:
                    found = []
                for v in found:
                    v = dict(v, start=v["start"] + offset, end=v["end"] + offset)
                    rows.append(value_row(entry, v, unit, source="table", page=t["page"],
                                          part="tables_figures", section=t["table"],
                                          table=t["table"], table_caption=t["caption"],
                                          row=c["row"], col=c["col"],
                                          row_group=c.get("row_group", ""), row_label=c["row_label"],
                                          table_check=t.get("check", ""), table_level=t.get("level", "")))
    return [{k: dict(r, **meta).get(k, "") for k in VALUE_COLUMNS} for r in rows]


def check_values(profile, where="profile"):
    """Refuse value entries without a name or a pattern, or with a bad
    pattern (load_profile calls this)."""
    for entry in profile.get("values") or []:
        if not entry.get("name") or not entry.get("pattern"):
            raise ValueError(f"{where}: each entry in values needs a name and a pattern (or phrases)")
        if not isinstance(entry["pattern"], str):
            raise ValueError(f"{where}: values {entry['name']}: pattern must be text (got {entry['pattern']!r})")
        re.compile(entry["pattern"])
        window = entry.get("window", 4)
        # (True is an int in Python: refused too)
        if not isinstance(window, int) or isinstance(window, bool) or window < 0:
            raise ValueError(f"{where}: values {entry['name']}: window must be a whole number >= 0")
        if not isinstance(entry.get("p_values", False), bool):
            raise ValueError(f"{where}: values {entry['name']}: p_values must be true or false")
        check_parts(entry, "values")
        # imported here: paper_values imports this module
        if __package__:
            from .paper_values import check_per_paper
        else:
            from paper_values import check_per_paper
        check_per_paper(entry, where)


def write_values(rows, stream):
    writer = csv.DictWriter(stream, fieldnames=VALUE_COLUMNS)
    writer.writeheader()
    for r in rows:
        writer.writerow({k: r.get(k, "") for k in VALUE_COLUMNS})
