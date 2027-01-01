"""Citations from a PDF's internal links (pdf_reading.link_citations).

Many publisher PDFs link each in-text citation ("[12]", "Smith et al.,
2010") to its entry in the reference list. Each link has a box on the
page and a destination: a page, sometimes a point on it (x, y), and
often a name ("link_CR12", "bmk_R3", "cite.bib41").

read_links gives the links with the text under their box and some text
around it, so pdf_text can find each link in its sentences
(place_links). resolve_targets gives each destination its reference:
a number for a numbered list, or the text of the entry that starts at
the destination's point. A paper's links are used only if they agree
with their own text for at least LINK_AGREEMENT of the links that can
be checked; otherwise they are
left out and the paper is read as without links.
"""
import ctypes
import re

if __package__:                 # installed (pipx / pip): methodtrace.pdf_links
    from .citations import PLAIN_DIGITS, expand
    from .pdf_doc import opened
    from .sentences import plain_letters, spell_ligatures
else:                           # run as a script
    from citations import PLAIN_DIGITS, expand
    from pdf_doc import opened
    from sentences import plain_letters, spell_ligatures

LINK_AGREEMENT = 0.8   # share of checkable links that must agree with their text
CONTEXT = 30           # characters kept before and after a link's text
ENTRY_LINES = 8        # an entry is at most this many lines
# the reference number in a destination name: the last number after ref /
# bib / CR / CIT / R / B ("link_CR12", "bmk_R3", "Rpone.0127359.ref001",
# "bibCIT0007", "cite.B1-healthcare-04-00032", "cite.bib41", "r55",
# "27ab9333-...-6902629c4c4a.indd:R7:1961")
# (a single R or B only where no letter comes before it: "chapter3" has
# no number)
NAME_NUMBER = re.compile(r"(?i)(?:cite|ref|bib|cr|cit|(?<![a-z])[rb])[._-]?0*(\d{1,4})(?!\d)")
NUMBER_TEXT = re.compile(r"[\[(]?\s*(\d{1,3}(?:\s*[,;–-]\s*\d{1,3}|\s+\d{1,3})*)\s*[\])]?")
YEAR = re.compile(r"\b(1[89]\d\d|20\d\d)")
SURNAME = re.compile(r"[A-Z][A-Za-z\u00C0-\u024F'’-]{1,}")


def _addr(p):
    return ctypes.cast(p, ctypes.c_void_p).value


def named_destinations(pdf, raw):
    """{address of a destination: its name}. An address shared by two
    names (pdfium may give one object for equal destinations) has no
    name: it cannot tell the entries apart."""
    names, shared = {}, set()
    for i in range(raw.FPDF_CountNamedDests(pdf.raw)):
        size = ctypes.c_long(0)
        raw.FPDF_GetNamedDest(pdf.raw, i, None, ctypes.byref(size))
        buf = ctypes.create_string_buffer(max(size.value, 2))
        dest = raw.FPDF_GetNamedDest(pdf.raw, i, buf, ctypes.byref(size))
        if dest:
            key = _addr(dest)
            if key in names:
                shared.add(key)
            names[key] = buf.raw[:size.value].decode("utf-16-le", "ignore").rstrip("\x00")
    return {k: v for k, v in names.items() if k not in shared}


def _destination(pdf, raw, link):
    dest = raw.FPDFLink_GetDest(pdf.raw, link)
    if not dest:
        action = raw.FPDFLink_GetAction(link)
        if action and raw.FPDFAction_GetType(action) == raw.PDFACTION_GOTO:
            dest = raw.FPDFAction_GetDest(pdf.raw, action)
    return dest


def read_links(path):
    """(links, lines): links inside the document, as dicts with page
    (from 1), text (the characters whose centre is in the link's box),
    before / after (text around it on its lines), name (of the
    destination, or ""), dest_page (from 1) and dest_x / dest_y (None
    when the destination gives no point); lines: page_lines of each
    page (pdf_lines.Line), for resolve_targets. path: a file or an
    open pdf_doc.PdfDoc (whose lines are then not read again)."""
    import pypdfium2.raw as raw
    with opened(path) as doc:
        pdf = doc.pdf
        names = named_destinations(pdf, raw)
        links, all_lines = [], []
        for n in range(len(pdf)):
            page = doc.page(n)
            lines = doc.lines(n)
            all_lines.append(lines)
            pos, link = ctypes.c_int(0), raw.FPDF_LINK()
            while raw.FPDFLink_Enumerate(page.raw, ctypes.byref(pos), ctypes.byref(link)):
                dest = _destination(pdf, raw, link)
                if not dest:
                    continue
                rect = raw.FS_RECTF()
                raw.FPDFLink_GetAnnotRect(link, ctypes.byref(rect))
                found = _text_in(lines, rect)
                if found is None:
                    continue
                has = [ctypes.c_int() for _ in range(3)]
                xyz = [ctypes.c_float() for _ in range(3)]
                raw.FPDFDest_GetLocationInPage(dest, *(ctypes.byref(v) for v in has + xyz))
                links.append(dict(
                    page=n + 1, name=names.get(_addr(dest), ""),
                    dest_page=raw.FPDFDest_GetDestPageIndex(pdf.raw, dest) + 1,
                    dest_x=xyz[0].value if has[0].value else None,
                    dest_y=xyz[1].value if has[1].value else None, **found))
        return links, all_lines


def _text_in(lines, rect):
    """text, before and after of the characters whose centre is inside
    rect, on the first line that has any (a link box over two lines is
    usually two links). Some PDFs store the box upside down."""
    left, right = sorted((rect.left, rect.right))
    bottom, top = sorted((rect.bottom, rect.top))
    for k, line in enumerate(lines):
        if line.right < left or line.left > right or line.top < bottom or line.bottom > top:
            continue
        idx = [j for j, c in enumerate(line.chars)
               if left <= (c[1] + c[3]) / 2 <= right
               and bottom <= (c[2] + c[4]) / 2 <= top and not c[0].isspace()]
        if idx:
            a, b = idx[0], idx[-1] + 1
            text = "".join(c[0] for c in line.chars[a:b])
            before = "".join(c[0] for c in line.chars[:a])
            after = "".join(c[0] for c in line.chars[b:])
            if len(before) < CONTEXT and k > 0:
                before = lines[k - 1].text + " " + before
            if len(after) < CONTEXT and k + 1 < len(lines):
                after = after + " " + lines[k + 1].text
            return dict(text=text, before=before[-CONTEXT:], after=after[:CONTEXT])
    return None


def name_number(name):
    """The reference number in a destination name ("link_CR12" -> 12)."""
    found = NAME_NUMBER.findall(name or "")
    return int(found[-1]) if found else None


def link_numbers(text):
    """Reference numbers in a link's own text ("12", "[3–5]"), or set()."""
    m = NUMBER_TEXT.fullmatch(text.translate(PLAIN_DIGITS).strip(" ,;"))
    return expand(re.sub(r"(?<=\d)\s+(?=\d)", ",", m.group(1))) if m else set()


def _entry_start(lines, x, y):
    """Index of the line where an entry at (x, y) starts: the nearest
    line whose top is at most just above y, in the column of x."""
    best = None
    for k, ln in enumerate(lines):
        if not ln.text or ln.top > y + 3:
            continue
        if x is not None and not (x - 15 <= ln.left <= x + 40):
            continue
        if best is None or ln.top > lines[best].top:
            best = k
    return best


def _entry_texts(links, lines):
    """{name: entry text} for destinations with a point: the lines from
    the entry's first line to the next entry (or ENTRY_LINES lines)."""
    starts = {}
    for ln in links:
        if ln["name"] in starts or ln["dest_y"] is None or not ln["name"]:
            continue
        page = ln["dest_page"] - 1
        if not 0 <= page < len(lines):
            continue
        k = _entry_start(lines[page], ln["dest_x"], ln["dest_y"])
        if k is not None:
            starts[ln["name"]] = (page, k)
    taken = set(starts.values())
    out = {}
    for name, (page, k) in starts.items():
        parts = []
        for j in range(k, min(k + ENTRY_LINES, len(lines[page]))):
            if j > k and (page, j) in taken:
                break
            parts.append(lines[page][j].text)
        out[name] = re.sub(r"[\ufffe\x02]\s*", "", " ".join(parts))
    return out


def _agrees_with_entry(text, entry):
    """A link's text agrees with an entry: its number labels the entry,
    or a capitalised word of it (an author) is in the entry's first 40
    characters (where the first author is) and its year, if any, in the
    entry."""
    numbers = link_numbers(text)
    if numbers:
        m = re.match(r"\s*\[?(\d{1,3})\b", entry)
        return bool(m) and int(m.group(1)) in numbers
    words = [w for w in SURNAME.findall(text) if w not in ("And", "The", "In")]
    year = YEAR.search(text)
    if not words and not year:
        return None                      # nothing to check ("a", "et al.,")
    # case left out: an author in capitals ("THOMAS J") is still found
    head = entry[:40].lower()
    return ((not words or any(w.lower() in head for w in words))
            and (not year or year.group(1) in entry))


def resolve_targets(links, lines, numbered, ref_pages=None):
    """{name: ("number", N) or ("entry", text)} for a paper whose links
    agree with their text, else {}. numbered: whether the reference list
    is numbered (citations.numbered_entries found one). In a numbered
    list each name gives its number (the number at the end of the name;
    checked against the link's own text; when too few agree, the
    entries at the points are tried as below); otherwise a destination with
    a point gives the entry starting there (checked against the
    author and year in the link's text). ref_pages: pages of the
    reference list; links to other pages (tables, figures, affiliations)
    are left out."""
    named = [ln for ln in links if ln["name"] and ln["dest_page"] >= 1
             and (ref_pages is None or ln["dest_page"] in ref_pages)]
    if not named:
        return {}
    # a numbered list cited by number: most link texts are numbers (an
    # author-year paper may have a list that looks numbered)
    numeric = sum(bool(link_numbers(ln["text"])) for ln in named)
    if numbered and numeric >= 0.5 * len(named):
        checks = [name_number(ln["name"]) in link_numbers(ln["text"])
                  for ln in named if link_numbers(ln["text"]) and name_number(ln["name"])]
        targets = {ln["name"]: ("number", name_number(ln["name"])) for ln in named
                   if name_number(ln["name"])}
        if checks and sum(checks) >= LINK_AGREEMENT * len(checks):
            return targets
        # the numbers in the names are not the entries' numbers: try the
        # points the names go to
    entries = _entry_texts(named, lines)
    checks = [ok for ln in named if ln["name"] in entries
              for ok in [_agrees_with_entry(ln["text"], entries[ln["name"]])] if ok is not None]
    targets = {name: ("entry", text) for name, text in entries.items()}
    if not checks or sum(checks) < LINK_AGREEMENT * len(checks):
        return {}
    return targets


def _norm(text):
    """Letters and digits only, lower case, with a map back to positions
    (of the text with plain letters, as the sentences have them)."""
    text, keep, where = spell_ligatures(plain_letters(text)), [], []
    for k, ch in enumerate(text.translate(PLAIN_DIGITS)):
        if ch.isalnum():
            keep.append(ch.lower())
            where.append(k)
    return "".join(keep), where


def _widen(sentence, start, end, label):
    """start, end span the link's letters and digits in the sentence;
    widen them over the brackets or other marks the link text has around
    them ("[12]", "(Smith, 2008)"), where the sentence has the same."""
    plain = label.translate(PLAIN_DIGITS)
    head = next((k for k, ch in enumerate(plain) if ch.isalnum()), 0)
    tail = next((k for k, ch in enumerate(reversed(plain)) if ch.isalnum()), 0)
    if head and sentence[max(0, start - head):start] == label[:head]:
        start -= head
    if tail and sentence[end:end + tail] == label[len(label) - tail:]:
        end += tail
    return start, end


def place_links(sentences, links, targets):
    """Add to each sentence dict that holds a link to a resolved target
    `link_cites`: a list of (name, link text, offset in the sentence).
    A link is found by its text with the text around it (letters and
    digits only), in the running text of its page and the page before
    (the text around it may run into the next sentence); a link found
    nowhere, or in two places, is left out."""
    by_page = {}
    for i, s in enumerate(sentences):
        if not s["is_heading"] and s["part"] != "references":
            by_page.setdefault(s["page"], []).append(i)
    streams = {}

    def stream(page):
        """Letters and digits of the sentences of page - 1 and page, with
        (sentence index, offset) for each."""
        if page not in streams:
            flat, where = [], []
            for i in by_page.get(page - 1, []) + by_page.get(page, []):
                text, pos = _norm(sentences[i]["sentence"])
                flat.append(text)
                where += [(i, k) for k in pos]
            streams[page] = ("".join(flat), where)
        return streams[page]
    for ln in links:
        if ln["name"] not in targets:
            continue
        text, _ = _norm(ln["text"])
        if not text:
            continue
        before, after = _norm(ln["before"])[0], _norm(ln["after"])[0]
        flat, where = stream(ln["page"])
        for width in (12, 6):
            lead = before[-width:]
            key = lead + text + after[:width]
            starts = []
            start = flat.find(key)
            while start >= 0 and len(starts) < 2:
                starts.append(start)
                start = flat.find(key, start + 1)
            if len(starts) == 1:
                first = starts[0] + len(lead)
                i, offset = where[first]
                last_i, last = where[first + len(text) - 1]
                sentence = sentences[i]["sentence"]
                end = last + 1 if last_i == i else len(sentence)
                offset, end = _widen(sentence, offset, end, ln["text"].strip())
                cites = sentences[i].setdefault("link_cites", [])
                if all(c[0] != ln["name"] or c[2] != offset for c in cites):
                    # the label as the sentence has it, so offset + its
                    # length is where the citation ends
                    cites.append((ln["name"], sentence[offset:end], offset))
                break
            if len(starts) > 1:
                break
    return sentences
