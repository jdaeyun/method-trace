"""The first pages of a PDF: title page, abstract and keywords, also when
no heading names them.
"""
import re
from collections import Counter

if __package__:
    from .pdf_headings import ADDRESS_NOTE, close_size, FINISHED, in_small_print, spaced_line
    from .section_names import common_part
    from .sentences import BREAK, join_break, normalise_hyphens, split_sentences
else:
    from pdf_headings import ADDRESS_NOTE, close_size, FINISHED, in_small_print, spaced_line
    from section_names import common_part
    from sentences import BREAK, join_break, normalise_hyphens, split_sentences


def mark_parts(out):
    """The parts that are seen only in the whole text: the abstract, the
    end of the keywords, an introduction without a heading."""
    end_keywords(out)
    mark_unheaded_abstract(out)
    mark_structured_abstract(out)
    mark_plain_abstract(out)
    for r in out:
        r.pop("size", None)
        r.pop("body", None)
    end_abstract(out)
    out = split_statements(out)
    mark_unheaded_introduction(out)
    for r in out:
        r.pop("address", None)
    return out


BLOCK_WORDS = (60, 600)     # words of an abstract set as a block of its own
BLOCK_LINE = 40             # characters of a line of running text
SMALL_WORDS = 0.6           # share of the words of a text that start with a small letter

# words of a licence, a note or a statement, not of an abstract
NOT_ABSTRACT = re.compile(r"creative commons|open[- ]access|licen[cs]e|copyright|"
                          r"(conflicts? of|competing) interest|authors? declare|original article|@", re.I)


def abstract_words(rows):
    return sum(len(r["sentence"].split()) for r in rows
               if r["part"] == "abstract" and not r["is_heading"])


def abstract_block(flat, styles):
    """The lines of page 1 that are the abstract by their letters: the
    longest run of lines in one size that is set in another size or font
    than the running text and reads as text (sentences, most words with a
    small first letter: not names, affiliations or keywords). (start,
    end), or None."""
    best, start = None, 0
    last = next((i for i, (page, _) in enumerate(flat) if page > 1), len(flat))
    for i in range(1, last + 1):
        size, first = (styles[i].get("size") if i < last else None), styles[start].get("size")
        if i < last and size and first and close_size(first, size):
            continue
        k = start
        while k < i and not flat[k][1][:1].isupper() or (k < i and len(flat[k][1]) < BLOCK_LINE
                                                         and not styles[k].get("run_in")):
            k += 1          # keywords before it in the same letters
        lines = [ln for _, ln in flat[k:i]]
        text = " ".join(lines)
        words = text.split()
        letters = [w for w in words if w[:1].isalpha()]
        long_lines = [st for (_, ln), st in zip(flat[k:i], styles[k:i]) if len(ln) >= BLOCK_LINE]
        if (BLOCK_WORDS[0] <= len(words) <= BLOCK_WORDS[1] and long_lines
                and sum(st.get("styled") is not False for st in long_lines) > len(long_lines) / 2
                and sum(w[0].islower() for w in letters) >= SMALL_WORDS * len(letters)
                and text.count(". ") >= 2 and not NOT_ABSTRACT.search(text)
                and (best is None or len(words) > best[2])):
            best = (k, i, len(words))
        start = i
    return best and best[:2]


def block_rows(lines, vocab):
    """The sentences of the abstract that stands in these lines."""
    text = ""
    for _, line in lines:
        if text.endswith(BREAK) or (text.endswith("-") and line[:1].islower()):
            text = join_break(text[:-1], line, vocab)
        else:
            text = (text + " " + line).strip()
    text = normalise_hyphens(text.replace(BREAK, "-"))
    return [{"page": 1, "part": "abstract", "section": "Abstract", "sentence": s, "is_heading": False}
            for _, s in split_sentences(text)]


KEYWORDS_LINE = re.compile(r"^(key\s?words):\s+(\S.*)", re.I)

# How the notes at the foot of the first pages start
FOOT_NOTE = re.compile(
    r"(partly |partially )?(supported|funded|sponsored|financed) (in part )?by\b|"
    r"(grant |financial |funding )?support\w*:|"
    r"(this|the|our) (work|study|research|project|article)( was|'s)? (partly |partially |also )?"
    r"(supported|funded|financed)|(financial )?disclosures?\b|"
    r"(potential )?(conflicts? of|competing) interests?|fund(ing|ed)\b|submitted\b|"
    r"(the institutions? of |each |all |one |no )(one or more of the |of the )?authors?\b|the authors?\b", re.I)

# ... and a statement of interests among them, whose own words name it
INTERESTS_NOTE = re.compile(
    r"one or more of the authors? ha(s|ve) (declared|disclosed) .*\bconflicts? of interest", re.I)
KEYWORDS_START = re.compile(r"key\s*words?\b", re.I)
KEYWORDS_LINES = 7      # the keywords take at most so many lines


def mark_first_heading(flat, styles):
    """The styles with the line of page 1 marked ("first") that is the
    first heading of the text after the keywords: in letters larger than
    the running text and than all lines from "Keywords" on, with the space
    of a heading over it (spaced_line), and not at the top of a column (the
    title of the paper, given after the abstract)."""
    for i, (page, _) in enumerate(flat):
        if page > 1:
            break
        size = styles[i].get("size") or 0
        if (size <= 1.03 * (styles[i].get("body") or 0) or not styles[i].get("above")
                or not spaced_line(flat, styles, i, True)):
            continue
        for k in range(i - 1, max(-1, i - 1 - KEYWORDS_LINES), -1):
            if (styles[k].get("size") or 0) > size:
                break
            if KEYWORDS_START.match(flat[k][1]):
                return styles[:i] + [dict(styles[i], first=True)] + styles[i + 1:]
            if styles[k].get("above") is None and not styles[k].get("rest"):
                break       # the top of a column
    return styles


def title_page_end(flat):
    """The line of page 1 with the heading of the abstract or of the
    introduction: what stands before it is the title page (title, authors,
    addresses, dates). 0 without one."""
    return next((i for i, (page, line) in enumerate(flat)
                 if page == 1 and common_part(line.rstrip(".:\u2014 ")) in ("abstract", "introduction")), 0)


TITLE_PAGE_NOTE = re.compile(
    r"^\W*(?:address(?:es)?\b.*(?:correspond|reprint)|correspond(?:ence|ing (?:authors?|address))\b|"
    r"(?:(?:article|date) )?(?:received|accepted|revised|submitted|published(?: online)?)\b.*\d{4}|"
    r"journal homepage|(?:\u00a9|\(c\)|copyright)|this is an open[- ]access|open access|"
    r"(?:edited|reviewed|approved) by\b|e-?mail\b|tel\b|orcid)|"
    r"\S@\w|orcid\.org|creative ?commons|contributed equally|wileyonlinelibrary\.com", re.I)


def title_page_note(line):
    return bool(ADDRESS_NOTE.search(line) or TITLE_PAGE_NOTE.search(line))


def title_page_notes(flat, styles):
    """The lines of page 1 that are notes of the title page (addresses,
    correspondence, dates, licence) but come after the heading of the
    abstract or the introduction, because they stand at the foot of the
    page or beside the text: lines of one size, in small print, from the
    first that reads like such a note (or the start of the lines, if that
    is at most NOTE_LEAD lines before it) to the next heading, keywords,
    or statement (FOOT_NOTE). Where the abstract is set in the same small
    print, only from a line that reads like a note after a full stop,
    before another such line, or by its first word. After a statement in
    the same letters ("Funding: ...") only a line that starts like a note
    after a full stop: the statement goes on until then."""
    start = title_page_end(flat)
    if not start:
        return []
    own = [st["size"] for (page, line), st in list(zip(flat, styles))[start + 1:start + 12]
           if page == 1 and len(line) >= SIZED_LINE and st.get("size")][:5]
    own = [size for size, _ in Counter(own).most_common(1)]     # a note may stand among these lines
    if common_part(flat[start][1].rstrip(".:\u2014 ")) != "abstract":
        own = []

    def other(line):
        return (common_part(line.rstrip(".:\u2014 ")) or KEYWORDS_LINE.match(line) or FOOT_NOTE.match(line)
                or INTERESTS_NOTE.match(line) or ABSTRACT_LABEL.match(line))

    def statement(line):
        return (common_part(line.rstrip(".:\u2014 ")) == "back_matter" or FOOT_NOTE.match(line)
                or INTERESTS_NOTE.match(line))

    found, i = [], start + 1
    stated = None       # the letter size of a statement that goes on
    while i < len(flat) and flat[i][0] == 1:
        line, size = flat[i][1], styles[i].get("size")
        if stated and not (size and close_size(size, stated)):
            stated = None
        if not in_small_print(styles[i]) or other(line):
            if in_small_print(styles[i]):
                stated = size if statement(line) else None
            i += 1
            continue
        end = i + 1
        while (end < len(flat) and flat[end][0] == 1 and in_small_print(styles[end])
               and close_size(styles[end]["size"], styles[i]["size"]) and not other(flat[end][1])):
            end += 1
        like_abstract = any(close_size(z, styles[i]["size"]) for z in own)
        for k in range(i, end):
            line = flat[k][1]
            if stated:
                if ((ADDRESS_NOTE.match(line) or TITLE_PAGE_NOTE.match(line))
                        and FINISHED.search(flat[k - 1][1])):
                    found.extend(range(k, end))
                    break
            elif title_page_note(line) and (
                    not like_abstract or FINISHED.search(flat[k - 1][1]) or TITLE_PAGE_NOTE.match(line)
                    or (k + 1 < end and title_page_note(flat[k + 1][1]))):
                found.extend(range(i if k - i <= NOTE_LEAD and not like_abstract else k, end))
                break
        i = end
    return found


NOTE_LEAD = 3       # lines of a note before the one that shows what it is


def notes_to_title_page(flat, styles):
    """The lines with the notes of title_page_notes moved to the end of the
    title page: the sentence that they interrupted goes on. The line after
    them is marked (after_note): keywords do not go on there."""
    notes = title_page_notes(flat, styles)
    if not notes:
        return flat, styles
    start, moved = title_page_end(flat), set(notes)
    order = (list(range(start)) + notes + [i for i in range(start, len(flat)) if i not in moved])
    return [flat[i] for i in order], [dict(styles[i], after_note=True) if i - 1 in moved and i not in moved
                                      else styles[i] for i in order]


TEXT_LINES = 3      # so many lines in the running text's style show that it has started


def text_after_abstract(flat, styles, i, styled):
    """Whether line i, in the running text's style, starts the text after
    an abstract with letters of the same size: all lines of the abstract
    (styled) are in another font, or the line starts with a drop capital
    (its letters are not in one style) right after a note of the title
    page. The lines after it are running text too."""
    after = list(zip(flat, styles))[i + 1:i + 1 + TEXT_LINES]
    if len(after) < TEXT_LINES or any(page != flat[i][0] or st["styled"] is not False for (page, _), st in after):
        return False
    return all(styled) or styles[i]["key"] is None and bool(styles[i].get("after_note"))


# Labels of a structured abstract written inside the text, with a period
# or colon ("Background. Tuberculosis remains ...", "Methods: We searched")
ABSTRACT_LABEL = re.compile(
    r"^(Background|Objectives?|Aims?|Purpose|Context|Introduction|Methods?|Design|"
    r"Data sources|Review methods|Results|Findings|Conclusions?|Implications|"
    # BMJ, JAMA, Lancet, Cochrane labels (run-in headings since
    # split_run_in): they must not end the abstract
    r"Settings?|Participants|Patients|Interventions?|Exposures?|Main outcomes?(?: measures?)?|"
    r"Outcomes?(?: measures?)?|Measurements|Study selection|Data extraction|Data synthesis|"
    r"Eligibility criteria|Interpretation|Limitations|Funding|Trial registration|Registration|"
    r"Search methods|Selection criteria|Main results|Data collection and analysis|"
    r"Authors['\u2019] conclusions)\s*[.:](\s|$)")
ABSTRACT_AFTER_LABEL = 3  # sentences after the last label


def is_label_heading(row):
    """A run-in heading split off its line that is an abstract label
    ("Methods:")."""
    return row["is_heading"] and bool(ABSTRACT_LABEL.match(row["sentence"])) \
        and row["sentence"].rstrip()[-1:] in ".:"


def mark_unheaded_abstract(rows):
    """An abstract without an "Abstract" heading (Hindawi and others): on
    the first page, before any heading that sets a part, sentences that
    start with two or more different abstract labels ("Background.",
    "Methods.") are an abstract: part "unknown" becomes "abstract" from
    the first label to at most ABSTRACT_AFTER_LABEL sentences after the
    last one (the end of its section is not marked; an introduction
    without a heading may follow), stopping at a heading, "Keywords" or
    the end of the page."""
    labels, first, last = set(), None, None
    for k, r in enumerate(rows):
        if r["part"] != "unknown" or r["page"] != 1:
            break
        m = ABSTRACT_LABEL.match(r["sentence"])
        if m and (not r["is_heading"] or is_label_heading(r)):
            labels.add(m.group(1).lower().rstrip("s"))
            first = k if first is None else first
            last = k
    if len(labels) < 2:
        return
    for k in range(first, len(rows)):
        r = rows[k]
        if (r["part"] != "unknown" or r["page"] != 1
                or (r["is_heading"] and not is_label_heading(r)) or k > last + ABSTRACT_AFTER_LABEL or r["sentence"].lower().startswith("keywords")):
            break
        r["part"] = "abstract"


PROSE_WORDS = 10  # words of a full sentence after the keywords
FRONT_NOTE = re.compile(r"@|\b(received|accepted|copyright|licen[sc]e|correspond\w+)\b", re.I)


def end_keywords(rows):
    """The running text after the keywords, without a heading (SAGE,
    Wiley), is not part of them: from the first full sentence after the
    list on, the rows are "unknown" (then see
    mark_unheaded_introduction)."""
    start, prose = None, False
    for k, r in enumerate(rows):
        if r["part"] != "keywords":
            start = None
            continue
        if start is None:
            start, prose = k, False
        if (k > start + 1 and not r["is_heading"] and r["sentence"][-1:] in ".?!"
                and len(r["sentence"].split()) >= PROSE_WORDS
                and not FRONT_NOTE.search(r["sentence"])):
            prose = True
        if prose:
            r["part"] = "unknown"
            if r["section"] == rows[start]["section"]:
                r["section"] = ""


# Labels of a structured abstract, with a colon, on lines of their own or
# at the start of a sentence
STRUCTURED_LABEL = re.compile(
    r"^(Background|Introduction|Objectives?|Aims?|Purpose|Context|Study Design|Design|Setting|"
    r"Methods?|Materials? and Methods|Patients and Methods|Results|Findings|Conclusions?|"
    r"Interpretation|Discussion(?:\s*/\s*Conclusions?)?)\s*:(\s|$)", re.I)
STRUCTURED_LABELS = 3  # different labels on page 1


def mark_structured_abstract(rows):
    """A structured abstract without an "Abstract" heading that was read
    as another part ("BACKGROUND:" as the introduction): three or more
    different labels on page 1, a methods or results label among them.
    Part "abstract" from the first label to at most ABSTRACT_AFTER_LABEL
    sentences after the last one, stopping at a heading or the keywords."""
    page1 = [r for r in rows if r["page"] == 1]
    if any(r["is_heading"] and r["part"] == "abstract"
           and common_part(r["sentence"]) == "abstract" for r in page1):
        return
    labels, places = set(), []
    for k, r in enumerate(page1):
        m = STRUCTURED_LABEL.match(r["sentence"])
        if m:
            labels.add(m.group(1).lower().split()[-1].rstrip("s"))
            places.append(k)
    if len(labels) < STRUCTURED_LABELS or not labels & {"method", "result"}:
        return
    for k in range(places[0], min(len(page1), places[-1] + ABSTRACT_AFTER_LABEL + 1)):
        r = page1[k]
        if (r["part"] in ("back_matter", "keywords", "tables_figures", "references")
                or (r["is_heading"] and k > places[-1])
                or re.match(r"key\s*words", r["sentence"], re.I)):
            break
        r["part"] = "abstract"


KEYWORDS_ROW = re.compile(r"key\s*words?\b", re.I)
ABSTRACT_PAGES = 2  # an abstract ends on the page it starts on or the next


def end_abstract(rows):
    """End an abstract that goes on into the paper because the headings
    after it have names we do not know ("Definition of the disease"):
    at the first heading after its keywords, or where it reaches a third
    page (ABSTRACT_PAGES), at the last heading before that (also one of
    a note that interrupted it). The rest,
    up to the next part of the text, is "other". Notes and keywords
    inside the abstract do not end it; a second abstract further on in
    the paper is left alone."""
    start = next((k for k, r in enumerate(rows) if r["part"] == "abstract"), None)
    if start is None:
        return
    keywords, heading, cut = False, None, None
    for k in range(start + 1, len(rows)):
        r = rows[k]
        if r["part"] in ("back_matter", "keywords", "tables_figures"):
            if r["part"] == "back_matter" and r["is_heading"]:
                heading = k     # the text after a list of abbreviations
            continue
        if r["part"] != "abstract":
            return
        if r["is_heading"] and not KEYWORDS_ROW.match(r["sentence"]):
            if keywords:
                cut = k
                break
            if not is_label_heading(r) and common_part(r["sentence"]) != "abstract":
                heading = k
        keywords = keywords or bool(KEYWORDS_ROW.match(r["sentence"]))
        if r["page"] >= rows[start]["page"] + ABSTRACT_PAGES:
            cut = heading or k
            break
    if cut is not None:
        for r in rows[cut:]:
            if r["part"] == "abstract":
                r["part"] = "other"
            elif r["part"] not in ("back_matter", "keywords", "tables_figures"):
                break


STATEMENT_LABEL = re.compile(r"^([A-Z][\w’'/,& -]{3,60}?)\s*:\s+(?=\S)")


def split_statements(rows):
    """Statements set as running text under another heading of the back
    matter ("Acknowledgments ... Data, code, and materials availability:
    All data ...", Science journals): the label becomes a heading, and
    the text after it is in its section."""
    out, name, old = [], None, None
    for r in rows:
        if r["is_heading"] or r["section"] != old or r["part"] != "back_matter":
            name = None
        old = r["section"]
        if r["part"] == "back_matter" and not r["is_heading"]:
            m = STATEMENT_LABEL.match(r["sentence"])
            if m and common_part(m.group(1)) == "back_matter":
                name = m.group(1)
                out.append(dict(r, section=name, sentence=name + ":", is_heading=True))
                r = dict(r, sentence=r["sentence"][m.end():])
            if name:
                r = dict(r, section=name)
        out.append(r)
    return out


# The word "Abstract" inside a line, read together with the title or the
# authors ("... Smith ABSTRACT: Tin ...", "a b s t r a c t")
ABSTRACT_WORD = re.compile(
    r"(?<!raphical )(?<!RAPHICAL )"
    r"(?:\bABSTRACT\b|\bA B S T R A C T\b|\ba b s t r a c t\b|\b[Aa]bstract\b(?=[:.|]?\s+[A-Z]))"
    r"[\s:.|]*")
FIRST_SECTION = re.compile(r"(1|I)[.\s|]+[A-Za-z]")  # "1. Contracting cardiac muscle"
PLAIN_ABSTRACT_SENTENCES = 3  # full sentences, when the word is not there
PLAIN_ABSTRACT_WORDS = 600
SIZED_LINE = 15       # letters of a line whose size counts (not a drop capital or a mark)


def is_full_sentence(row):
    text = row["sentence"]
    return (not row["is_heading"] and text[-1:] in ".?!" and len(text.split()) >= PROSE_WORDS
            and not FRONT_NOTE.search(text))


def follows_abstract(row):
    """Keywords, the introduction or a heading numbered 1."""
    return (row["part"] == "keywords" or bool(KEYWORDS_ROW.match(row["sentence"]))
            or row["is_heading"] and (common_part(row["sentence"]) == "introduction"
                                      or bool(FIRST_SECTION.match(row["sentence"]))))


def abstract_from_word(rows, page1):
    """The rows from the word "Abstract" inside a line of page 1 to what
    follows an abstract, or []. What stands before the word becomes a row
    of its own. None, and no row changed, when that is too long for an
    abstract (NAMED_ABSTRACT_WORDS)."""
    for k, r in enumerate(page1):
        m = ABSTRACT_WORD.search(r["sentence"])
        if not m or r["part"] != "unknown" or r["is_heading"]:
            continue
        # the word may be the end of the authors' row, the text the next
        inside = len(r["sentence"][m.end():].split()) >= 4
        first = k if inside else k + 1
        end = next((j for j in range(k + 1, len(page1))
                    if page1[j]["is_heading"] or follows_abstract(page1[j])), None)
        if end is None or end <= first or not (follows_abstract(page1[end]) or (
                m.start() == 0 and inside and page1[end]["part"] == "back_matter")):
            return []
        words = sum(len(q["sentence"].split()) for q in page1[first:end])
        if inside:
            words -= len(r["sentence"][:m.end()].split())
        if words > NAMED_ABSTRACT_WORDS:
            return None
        if inside:
            before = r["sentence"][:m.start()].rstrip()
            if before:
                at = next(j for j, q in enumerate(rows) if q is r)
                rows.insert(at, dict(r, sentence=before))
            r["sentence"] = r["sentence"][m.end():]
        return page1[first:end]
    return []


def abstract_from_block(rows, page1):
    """The first block of page 1 (rows of one letter size without a
    heading between them) with PLAIN_ABSTRACT_SENTENCES full sentences
    that is an abstract, or []: keywords, the introduction or a heading
    numbered 1 come after it, or its size is not that of the running text
    and running text follows."""
    start, body_seen = 0, False
    while start < len(page1):
        r, end = page1[start], start
        while (end < len(page1) and page1[end]["part"] == "unknown" and not page1[end]["is_heading"]
               and page1[end].get("size") == r.get("size")
               and not KEYWORDS_ROW.match(page1[end]["sentence"])):
            end += 1
        block = page1[start:end]
        if sum(map(is_full_sentence, block)) >= PLAIN_ABSTRACT_SENTENCES:
            stop = next((q for q in page1[end:] if q["is_heading"] or q["part"] != "unknown"
                         or follows_abstract(q)), None)
            own_size = bool(r.get("size")) and not close_size(r["size"], r["body"])
            text_follows = any(is_full_sentence(q) and (
                q["page"] == 2 or q["page"] == 1 and q.get("size") and close_size(q["size"], q["body"]))
                for q in page1[end:] + [q for q in rows if q["page"] == 2])
            if stop and follows_abstract(stop) or own_size and text_follows and not body_seen:
                while not is_full_sentence(block[0]):
                    block = block[1:]    # a title or author in the same size
                return block
            body_seen = body_seen or not own_size
        start = max(end, start + 1)
    return []


NAMED_ABSTRACT_WORDS = 700      # ... after the word "Abstract"


def mark_plain_abstract(rows):
    """An abstract without a heading and without labels, in a paper where
    no abstract was found: on page 1, after the word "Abstract" inside a
    line (abstract_from_word), or else the first block of text that is
    set or followed like one (abstract_from_block). Another heading
    ("Case report") does not end an abstract: letters and editorials
    start with text and such a heading."""
    if any(r["part"] == "abstract" for r in rows):
        return
    page1 = [r for r in rows if r["page"] == 1]
    found = abstract_from_word(rows, page1)
    if found == []:
        found = abstract_from_block(rows, page1)
        if sum(len(r["sentence"].split()) for r in found) > PLAIN_ABSTRACT_WORDS:
            return
    for r in found or ():
        r["part"] = "abstract"


INTRODUCTION_WORDS = 100


def after_abstract(rows):
    """Without a Methods heading either: only the text between the
    abstract and the first heading after it is the introduction, if a
    heading follows (a letter without headings has none)."""
    k = max(i for i, r in enumerate(rows) if r["part"] == "abstract") + 1
    found, words = [], 0
    for r in rows[k:]:
        if r["is_heading"] and r["part"] in ("references", "back_matter") and r["page"] != 1:
            return          # a text without headings of its own
        if r["is_heading"] and words >= INTRODUCTION_WORDS:
            for q in found:
                q["part"] = "introduction"
            return
        if r["part"] == "back_matter" and r["page"] in (1, 2) or r.get("address"):
            continue        # a list of abbreviations before the text, the authors' addresses
        if r["part"] != "unknown":
            return
        found.append(r)
        words += len(r["sentence"].split())


def mark_unheaded_introduction(rows):
    """A paper without an "Introduction" heading (Nature and other
    journals start the text after the abstract with no heading): if the
    paper has a methods part somewhere and no introduction part, the
    "unknown" sentences before the first body part (title, authors, an
    abstract without a heading, the introduction) become "introduction",
    so they are not searched as if they could be the Methods. A paper
    without a Methods heading keeps its "unknown" text (it may be a
    Methods section with another name). XML / PDF stress test, December
    2026."""
    parts = {r["part"] for r in rows}
    if "abstract" in parts and not parts & {"introduction", "methods"}:
        after_abstract(rows)
        return
    # a short introduction after the first part is a label ("Background" in a figure)
    first = next((k for k, r in enumerate(rows)
                  if r["part"] in ("methods", "results", "discussion")), len(rows))
    if sum(len(r["sentence"].split()) for r in rows
           if r["part"] == "introduction") < INTRODUCTION_WORDS:
        parts = {r["part"] for r in rows[:first]} | ({"methods"} & parts)
    if "methods" not in parts or "introduction" in parts:
        return
    for r in rows:
        if r["part"] == "back_matter" and r["page"] in (1, 2):
            continue        # a list of abbreviations before the text
        if r["part"] not in ("title", "unknown", "abstract", "keywords"):
            break
        if r["part"] == "unknown" and not r.get("address"):
            r["part"] = "introduction"
