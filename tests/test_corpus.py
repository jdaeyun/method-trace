"""Test the OpenAlex sampler with a made-up OpenAlex (no network)."""
import io
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "corpus"))
from sample_openalex import (abstract_text, pmcid_of, row_of, sample,  # noqa: E402
                             without_key)
import fetch_xml  # noqa: E402
from make_screening import hints_for, list_formula, load_config  # noqa: E402
import tempfile  # noqa: E402
import urllib.error  # noqa: E402
from unittest import mock  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


# Abstract from an inverted index
check("abstract rebuilt", abstract_text({"We": [0], "used": [1], "NVivo": [2, 4], "and": [3]})
      == "We used NVivo and NVivo")
check("no abstract", abstract_text(None) == "")

# PMC ids in both forms
check("PMC id from number URL",
      pmcid_of({"pmcid": "https://www.ncbi.nlm.nih.gov/pmc/articles/9730209"}) == "PMC9730209")
check("PMC id already with PMC", pmcid_of({"pmcid": "PMC123"}) == "PMC123")
check("no PMC id", pmcid_of({}) == "")

# One row
work = {"id": "https://openalex.org/W1", "doi": "https://doi.org/10.1/x",
        "ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/55",
                "pmcid": "https://www.ncbi.nlm.nih.gov/pmc/articles/77"},
        "title": "A  thematic\nsynthesis", "publication_year": 2020, "type": "review",
        "primary_location": {"source": {"display_name": "J"}, "pdf_url": None},
        "open_access": {"is_oa": True}}
row = row_of(1, work)
check("row ids", (row["openalex_id"], row["doi"], row["pmid"], row["pmcid"])
      == ("W1", "10.1/x", "55", "PMC77"), row)
check("row title spaces", row["title"] == "A thematic synthesis", row["title"])
check("row XML link", row["europepmc_xml_url"].endswith("/PMC77/fullTextXML"))
check("screening columns empty", row["include"] == row["exclude_reason"] == "")
check("no PMC links without PMC id", row_of(1, {"id": "W2"})["pmc_url"] == "")

# Paging: OpenAlex pages of 200, and a work may come twice across pages
calls = []


def fake_fetch(url):
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    calls.append(query)
    if "cursor" in query:                  # all works, two pages
        cursor = query["cursor"][0]
        if cursor == "*":
            return {"meta": {"next_cursor": "c2"}, "results": [{"id": f"W{i}"} for i in range(5)]}
        return {"meta": {"next_cursor": None}, "results": [{"id": f"W{i}"} for i in range(5, 8)]}
    page, size = int(query["page"][0]), int(query["per-page"][0])
    total = int(query["sample"][0])
    ids = list(range(total))
    if total > 250:
        ids[250] = 10                      # W10 comes twice: one work fewer
    chunk = ids[(page - 1) * size: page * size]
    return {"meta": {"count": total}, "results": [{"id": f"W{i}"} for i in chunk]}


url, works = sample("cites:W9", 450, "3", fetch=fake_fetch, total=3000)
check("a few extra drawn", calls[0]["sample"] == ["472"] and calls[0]["seed"] == ["3"], calls[0])
check("450 different works despite a repeat",
      len(works) == 450 and len({w["id"] for w in works}) == 450)
check("three pages asked", [int(c["page"][0]) for c in calls] == [1, 2, 3], len(calls))
calls.clear()
_, few = sample("x", 5, "1", fetch=fake_fetch, total=3000)
check("small sample: one page", len(calls) == 1 and len(few) == 5, calls)
calls.clear()
sample("x", 5, "1", fetch=fake_fetch, total=6)
check("sample not larger than the population", calls[0]["sample"] == ["6"], calls)
calls.clear()
_, everything = sample("x", 8, "7", fetch=fake_fetch, total=8)
_, again = sample("x", 8, "7", fetch=fake_fetch, total=8)
check("n covers the population: all works, cursor paging",
      sorted(w["id"] for w in everything) == sorted(f"W{i}" for i in range(8))
      and "cursor" in calls[0])
check("same seed, same order", [w["id"] for w in everything] == [w["id"] for w in again])
_, other = sample("x", 8, "8", fetch=fake_fetch, total=8)
check("other seed, other order", [w["id"] for w in everything] != [w["id"] for w in other])
check("api key left out of the record",
      without_key("https://x/works?filter=a:b&api_key=k%2By&mailto=m%40x.org&seed=1")
      == "https://x/works?filter=a:b&seed=1")

# Download: only open access papers are fetched; others are logged
ARTICLE = b"<article><body><p>Text.</p></body></article>"
fetched = []


def fake_search(url):
    return {"resultList": {"result": [{"pmcid": "PMC1", "isOpenAccess": "Y"},
                                      {"pmcid": "PMC2", "isOpenAccess": "N"},
                                      {"pmcid": "PMC4", "isOpenAccess": "Y"}]}}


def fake_download(url):
    fetched.append(url)
    return ("saved", ARTICLE) if "PMC1" in url else ("saved", b"<html>error</html>")


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "PMC5.xml").write_bytes(ARTICLE)
    rows = [{"pmcid": p, "openalex_id": f"W{i}"}
            for i, p in enumerate(["PMC1", "PMC2", "PMC3", "PMC4", "PMC5", ""])]
    log = fetch_xml.fetch_all(rows, folder, fetch=fake_download, search=fake_search, pause=0)
    status = [e["status"] for e in log]
    check("fetch statuses", status == ["saved", "not_open_access", "not_found",
                                       "not_available", "exists", "no_pmcid"], status)
    check("only open access downloaded", len(fetched) == 2, fetched)
    check("non-article answer not saved", not (folder / "PMC4.xml").exists())
    # a lower-case id finds the file saved under the upper-case one; an id
    # that is not a PMC id is not used as a file name
    log = fetch_xml.fetch_all([{"pmcid": "pmc5"}, {"pmcid": "../PMC9"}], folder,
                              fetch=fake_download, search=fake_search, pause=0)
    check("fetch: lower-case id finds the saved file; a bad id is refused",
          [e["status"] for e in log] == ["exists", "bad_pmcid"], log)

# fetch_aws: ids that are not PMC ids are skipped before anything is listed,
# and folder keys are not written as files
import fetch_aws  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "ids.txt").write_text("../evil\npmc7\n", encoding="utf-8")
    listed = []
    real_versions, real_get = fetch_aws.latest_version, fetch_aws.get

    def fake_versions(pmcid):
        listed.append(pmcid)
        return f"{pmcid}.1", [(f"{pmcid}.1/", 0), (f"{pmcid}.1/{pmcid}.1.xml", 3)]
    fetch_aws.latest_version = fake_versions
    fetch_aws.get = lambda url, tries=4: b"abc"
    try:
        fetch_aws.main([str(tmp / "ids.txt"), str(tmp / "out")])
    finally:
        fetch_aws.latest_version, fetch_aws.get = real_versions, real_get
    log = (tmp / "out" / "fetch_log.csv").read_text(encoding="utf-8-sig")
    check("fetch_aws: a bad id is skipped, a lower-case id is upper-cased",
          listed == ["PMC7"] and "bad_id" in log, (listed, log))
    check("fetch_aws: the file is saved, the folder key is not",
          (tmp / "out" / "PMC7" / "PMC7.1.xml").read_bytes() == b"abc" and "PMC7,PMC7.1,1," in log,
          log)

# Screening hints
config = load_config()
sentences = [
    {"part": "title", "sentence": "Living with X: a systematic review"},
    {"part": "abstract", "sentence": "We reviewed qualitative studies."},
    {"part": "methods", "sentence": "Findings were analysed using thematic synthesis."},
    {"part": "references", "sentence": "Thomas J. Methods for the thematic synthesis."}]
hints = hints_for({"title": "Living with X: a systematic review", "abstract": ""},
                  sentences, config["hints"])
check("hint: not in title/abstract", hints["hint_ts_title_abstract"] == "no", hints)
check("hint: one Methods sentence", hints["hint_ts_methods"] == 1, hints)
check("hint: references not counted", hints["hint_ts_anywhere"] == 1, hints)
check("hint: first sentence shown",
      hints["first_methods_sentence_ts"].startswith("Findings were"), hints)
nofull = hints_for({"title": "A scoping review protocol", "abstract": "thematic synthesis"},
                   None, config["hints"])
check("hint without full text",
      (nofull["full_text"], nofull["hint_ts_title_abstract"], nofull["hint_scoping"],
       nofull["hint_protocol"], nofull["hint_ts_methods"]) == ("no", "yes", "yes", "yes", ""),
      nofull)

# Full-text screening: pages and workbook (made-up paper)
from make_fulltext_screening import build as build_stage2  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

PAPER = b"""<article><front><article-meta><title-group><article-title>A review</article-title>
</title-group><abstract><p>We used thematic synthesis.</p></abstract></article-meta></front>
<body><sec><title>Methods</title><p>Data were coded in NVivo. A thematic synthesis followed.
Quantitative studies were not eligible.</p></sec>
<sec><title>Results</title><p>Three themes.</p></sec></body></article>"""
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "xml").mkdir()
    (tmp / "xml" / "PMC9.xml").write_bytes(PAPER)
    stage1 = [{"pmcid": "PMC9", "rank": 1, "year": 2012, "title": "A review", "include": "Yes"},
              {"pmcid": "PMC8", "rank": 2, "year": 2013, "title": "No XML", "include": "unclear"}]
    rows = build_stage2(stage1, tmp / "xml", tmp / "out", config)
    page = (tmp / "out" / "fulltext" / "PMC9.html").read_text(encoding="utf-8")
    check("full text page with marks", page.count("<mark>") == 2 and "<h2>methods</h2>" in page)
    check("methods text with heading",
          rows[0]["methods_text"].startswith("[Methods]") and "NVivo" in rows[0]["methods_text"],
          rows[0]["methods_text"])
    check("sentences naming the method, with their part",
          rows[0]["ts_sentences"].splitlines() == ["(abstract) We used thematic synthesis.",
                                                   "(methods) A thematic synthesis followed."],
          rows[0]["ts_sentences"])
    check("Methods sentences with a material hint",
          rows[0]["material_sentences"] == "Quantitative studies were not eligible.",
          rows[0]["material_sentences"])
    ws = load_workbook(tmp / "out" / "fulltext_screening.xlsx")["Full text"]
    links = [ws.cell(row=r, column=7).value for r in (2, 3)]
    check("link to the page, or a note when there is no XML",
          links == ["open full text", "no open access XML"], links)
    check("PMC link for every paper",
          all(ws.cell(row=r, column=8).hyperlink is not None for r in (2, 3)))
    headers = [c.value for c in ws[1]]
    check("columns for the full-text decisions",
          headers[-5:] == ["synthesised_data", "name_strength", "main_analysis", "body_check",
                           "inclusion_basis"], headers[-5:])
    check("material hint column after ts_sentences",
          headers.index("material_sentences") == headers.index("ts_sentences") + 1, headers)
    build_stage2(stage1, tmp / "xml", tmp / "out", config, light=True)
    book = load_workbook(tmp / "out" / "light_screening.xlsx")
    ws = book["Full text"]
    headers = [c.value for c in ws[1]]
    check("light check: two questions only",
          headers[11:] == ["include", "exclude_reason", "name_where", "synthesised_data",
                           "main_analysis", "notes"], headers)
    check("light check: computed main_analysis",
          str(ws.cell(row=2, column=headers.index("main_analysis") + 1).value).startswith("=IF("))
    check("light check: dropdowns only for its own columns",
          len(ws.data_validations.dataValidation) == 4, len(ws.data_validations.dataValidation))
    check("light check: its own guide",
          book["How to screen"]["A1"].value.startswith("Light full-text check"))
    check("full workbook kept", (tmp / "out" / "fulltext_screening.xlsx").exists())

# Material hint (pattern D, decision by the user)
material = re.compile(config["hints"]["material"], re.IGNORECASE)
for text, want in [("Mixed-methods studies were included.", True),
                   ("We searched grey literature.", True),
                   ("Eligibility was assessed by two reviewers.", True),
                   ("All study designs were considered.", True),
                   ("Types of evidence: qualitative studies.", True),
                   ("We included qualitative studies only.", False),
                   ("Themes were quantified.", False)]:
    check(f"material hint: {text}", bool(material.search(text)) == want)

# Dropdown lists: Excel allows 255 characters
check("reason list fits in a dropdown", len(list_formula(config["exclude_reasons"])) <= 255)
try:
    list_formula(["x" * 300])
    check("too long a dropdown list stops", False)
except ValueError:
    check("too long a dropdown list stops", True)
from openpyxl import Workbook  # noqa: E402
book = Workbook()
ref = list_formula(["x" * 30] * 10, book)
check("a long list goes to a hidden Lists sheet",
      ref == "Lists!$A$1:$A$10" and book["Lists"].sheet_state == "hidden"
      and book["Lists"]["A10"].value == "x" * 30, ref)
check("a second long list gets the next column", list_formula(["y" * 30] * 10, book)
      == "Lists!$B$1:$B$10")
check("inclusion basis values", "outside_methods_citation" in config["inclusion_basis"])
check("new reasons in the criteria",
      {"ts_on_non_qualitative_material", "combined_with_primary_data",
       "framework_thematic_synthesis", "not_english"} <= set(config["exclude_reasons"]))

# Tuning / evaluation split
from make_split import split  # noqa: E402
made = split([{"rank": r} for r in (2, 5, 9, 11)], 2)
check("split: first ranks are tuning",
      [m["set"] for m in made] == ["tuning", "tuning", "evaluation", "evaluation"], made)
import tempfile  # noqa: E402
from make_split import from_split  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "split.csv"
    path.write_text("rank,pmcid,set,excluded_after_split\n2,PMC1,tuning,\n5,PMC2,evaluation,\n"
                    "9,PMC3,evaluation,criteria 0.4.0\n11,PMC4,evaluation,\n", encoding="utf-8")
    got = [r["pmcid"] for r in from_split(path, "evaluation")]
check("from_split: one set, without papers excluded later", got == ["PMC2", "PMC4"], got)
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "split.csv"
    path.write_text("rank,pmcid,set\n2,PMC1,evaluation\n", encoding="utf-8-sig")
    rows = from_split(path, "evaluation")
from make_split import note_of  # noqa: E402
check("split saved by Excel (BOM) read", rows and note_of(rows[0]).startswith("Rank 2"), rows)
# the workbook has the thematic synthesis items unless --items says otherwise
# (the default items file of make_workbook is the transparency one)
from make_split import write_workbook  # noqa: E402
from openpyxl import load_workbook as _load  # noqa: E402
import contextlib as _cl  # noqa: E402
import io as _io  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    with _cl.redirect_stdout(_io.StringIO()):
        write_workbook(Path(d) / "ts.xlsx", rows)
        write_workbook(Path(d) / "tr.xlsx", rows, "items_transparency")
    def _ids(name):
        ws = _load(Path(d) / name)["Records"]
        head = [c.value for c in ws[1]]
        col = head.index("item_id")
        return {r[col] for r in ws.iter_rows(min_row=2, values_only=True) if r[col]}
    ts_ids, tr_ids = _ids("ts.xlsx"), _ids("tr.xlsx")
check("split workbook: thematic synthesis items by default, --items for another",
      "stage_1" in ts_ids and "stage_1" not in tr_ids and ts_ids != tr_ids, (len(ts_ids), len(tr_ids)))

# Fixed random order within each year
from order_frame import order  # noqa: E402
frame = [{"openalex_id": f"W{i}", "year": str(2016 + i % 2)} for i in range(10)]
a, b = order(frame, "7"), order(list(reversed(frame)), "7")
check("order does not depend on input order", [r["openalex_id"] for r in a] == [r["openalex_id"] for r in b])
check("rank restarts each year", [r["rank"] for r in a] == [1, 2, 3, 4, 5] * 2
      and [r["year"] for r in a] == ["2016"] * 5 + ["2017"] * 5)
check("another seed, another order", [r["openalex_id"] for r in order(frame, "8")] != [r["openalex_id"] for r in a])

# Automatic exclusion: rules only exclude
from make_screening import auto_exclude  # noqa: E402
cfg = load_config()
body = [{"part": "methods", "sentence": "We screened studies and coded them."}] * 40
ts = [{"part": "methods", "sentence": "We used thematic synthesis."}]
check("auto: protocol title", auto_exclude({"title": "Patient views: a systematic review protocol"}, None, cfg) == "protocol")
check("auto: protocol adherence is not a protocol",
      auto_exclude({"title": "Adherence to treatment protocols in care homes: a review"}, body + ts, cfg) == "")
check("auto: scoping review title", "scoping_review" in auto_exclude({"title": "A scoping review of X"}, None, cfg))
check("auto: no thematic synthesis anywhere", auto_exclude({"title": "A review"}, body, cfg) == "no_thematic_synthesis")
check("auto: named only in the abstract keeps the paper",
      auto_exclude({"title": "A review", "abstract": "A thematic synthesis was done."}, body, cfg) == "")
check("auto: unread full text is not excluded", auto_exclude({"title": "A review"}, None, cfg) == "")
check("auto: short text is not excluded", auto_exclude({"title": "A review"}, body[:5], cfg) == "")
check("auto: a reference title does not count",
      auto_exclude({"title": "A review"}, body + [{"part": "references", "sentence": "Thomas J. Thematic synthesis."}], cfg)
      == "no_thematic_synthesis")

# An empty sample still makes a workbook
from make_screening import build  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    try:
        build([], Path(d), load_config(), Path(d) / "empty.xlsx")
        ok = (Path(d) / "empty.xlsx").exists()
    except Exception as error:  # noqa: BLE001
        ok = error
check("empty screening workbook", ok is True, ok)
with tempfile.TemporaryDirectory() as d:
    try:
        build_stage2([], Path(d), Path(d) / "out", load_config())
        ok = True
    except Exception as error:  # noqa: BLE001
        ok = error
check("empty full-text screening workbook", ok is True, ok)

# a file that cannot be read does not stop the full-text workbook
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "PMC7.xml").write_text("<article><body>")
    rows = build_stage2([{"pmcid": "PMC7", "rank": 1, "year": 2020, "title": "Broken",
                          "include": "yes"}], d, d / "out", load_config())
check("full-text screening: a broken XML file is a paper without full text",
      len(rows) == 1 and rows[0]["full_text_file"] == "", rows)

# a connection lost while the answer is read is tried again
import sample_openalex  # noqa: E402
import web  # noqa: E402


class LostOnce:
    calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        LostOnce.calls += 1
        if LostOnce.calls == 1:
            raise TimeoutError("timed out")
        return b'{"ok": 1}'


real_open, real_sleep = web.urllib.request.urlopen, web.time.sleep
web.urllib.request.urlopen = lambda request, timeout: LostOnce()
web.time.sleep = lambda seconds: None
try:
    answer = sample_openalex.get_json("https://example.org")
except TimeoutError as error:
    answer = error
finally:
    web.urllib.request.urlopen = real_open
    web.time.sleep = real_sleep
check("OpenAlex: a read that times out is tried again", answer == {"ok": 1}, answer)

# web.py: what may pass is tried again, with the wait the server asks for
import http.client  # noqa: E402
import urllib.error  # noqa: E402
from email.message import Message  # noqa: E402
from unittest import mock  # noqa: E402
import draw_years  # noqa: E402


def refused(code, wait=None):
    headers = Message()
    if wait:
        headers["Retry-After"] = wait
    return urllib.error.HTTPError("https://example.org", code, "made up", headers, io.BytesIO(b"no"))


def answers(call, *replies):
    """(what call() gives or raises, the waits, the tries left)"""
    replies, waits = list(replies), []

    def read(url, timeout=60):
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    with mock.patch.object(web, "read", read), mock.patch.object(web.time, "sleep", waits.append):
        try:
            got = call()
        except (Exception, SystemExit) as error:  # noqa: BLE001
            got = error
    return got, waits, len(replies)


cut = http.client.IncompleteRead(b"ab", 9)
get = lambda: fetch_aws.get("https://example.org")  # noqa: E731
check("get: a download that was cut off is tried again", answers(get, cut, b"abc") == (b"abc", [1], 0))
got, waits, left = answers(get, refused(404), b"abc")
check("get: a file that is not there is not asked for again", (got.code, waits, left) == (404, [], 1), got)
check("get: waits as long as the server asks, at most a minute",
      answers(get, refused(429, "7"), refused(503, "900"), refused(503, "soon"), b"abc") == (b"abc", [7, 60, 4], 0))
got, waits, left = answers(get, cut, cut, cut, cut, b"abc")
check("get: four tries", (got, waits, left) == (cut, [1, 2, 4], 1), (got, waits, left))
download = lambda: fetch_xml.download("https://example.org")  # noqa: E731
check("fetch_xml: a download that was cut off is tried again", answers(download, cut, b"abc") == (("saved", b"abc"), [1], 0))
check("fetch_xml: a 404 is asked once more", answers(download, refused(404), refused(404), b"") ==
      (("not_available", None), [1], 1))
check("fetch_xml: a 404 after another error is asked once more too",
      answers(download, refused(429), refused(404), b"abc") == (("saved", b"abc"), [1, 2], 0))
check("fetch_xml: two answers that there is no text are enough", answers(download, refused(500), refused(429), refused(404), b"") ==
      (("not_available", None), [1, 2], 1))
check("fetch_xml: the last error is named", answers(download, *[refused(503)] * 4)[0] == ("error 503", None))
got, _, _ = answers(lambda: fetch_xml.get_json("https://example.org"), cut, cut, cut, cut)
check("fetch_xml: a search that fails ends with a message", "Europe PMC search failed" in str(got), got)

# names of files: PMC ids only, and keys quoted
check("a key in a URL is quoted",
      fetch_aws.url_of("PMC1.1/a b#1.pdf") == "https://pmc-oa-opendata.s3.amazonaws.com/PMC1.1/a%20b%231.pdf")
ids = [sample_openalex.pmcid_of({"pmcid": x}) for x in
       ("https://www.ncbi.nlm.nih.gov/pmc/articles/12", "https://pmc.ncbi.nlm.nih.gov/articles/pmc12/", "PMC1x", "..", None)]
check("only a PMC id is taken from OpenAlex", ids == ["PMC12", "PMC12", "", "", ""], ids)
with tempfile.TemporaryDirectory() as d:
    from make_fulltext_screening import read_stage1  # noqa: E402
    book = Workbook()
    book.active.title = "Screening"
    for row in (("pmcid", "include"), ("../PMC5", "yes")):
        book.active.append(row)
    book.save(Path(d) / "s.xlsx")
    try:
        said = read_stage1(Path(d) / "s.xlsx")
    except SystemExit as error:
        said = str(error)
    book.active["A2"] = " pmc5 "
    book.save(Path(d) / "s.xlsx")
    _ids = [r["pmcid"] for r in read_stage1(Path(d) / "s.xlsx")]
    # stage 1: the XML of a paper is found by its id, whatever its case, and never outside the folder
    import make_screening  # noqa: E402
    (Path(d) / "xml").mkdir()
    for _name in ("xml/PMC7.xml", "PMC8.xml"):
        (Path(d) / _name).write_text("<article><body><sec><title>Methods</title><p>The oaks were counted.</p></sec></body></article>",
                                     encoding="utf-8")
    (Path(d) / "sample.csv").write_text("pmcid,title\npmc7,A\n../PMC8,B\n,C\n", encoding="utf-8")
    make_screening.main([str(Path(d) / "sample.csv"), str(Path(d) / "xml"), str(Path(d) / "out.xlsx")])
    _sheet = list(load_workbook(Path(d) / "out.xlsx")["Screening"].iter_rows(values_only=True))
    _full = [r[_sheet[0].index("full_text")] for r in _sheet[1:]]
check("full-text screening: ids in capitals, as the files are named", _ids == ["PMC5"], _ids)
check("screening: full text by the PMC id only", _full == ["yes", "no", "no"], _full)
check("full-text screening: an id that would leave the folder is refused", "not a PMC id: '../PMC5'" in said, said)
no_front = b"<article xml:lang='en' article-type='x'><body><journal-title>Cited</journal-title></body></article>"
got = draw_years.check(dict(xml=no_front, pdf_key="a.pdf"), {})
check("draw_years: a journal named in the text of an XML without a front is not its journal", got["journal"] == "", got)

# --- add_details.py: year and journal by DOI ---
import add_details  # noqa: E402
import csv as _csv  # noqa: E402
import json as _json  # noqa: E402

check("DOI: one form", [add_details.plain_doi(x) for x in ("https://doi.org/10.1/AB", "doi: 10.1/ab", " 10.1/ab ", None)]
      == ["10.1/ab", "10.1/ab", "10.1/ab", ""])
WORKS = {f"10.1/{k}": dict(id=f"https://openalex.org/W{k}", doi=f"https://doi.org/10.1/{k}", title=f"Tea  {k}",
                           publication_year=2000 + k, primary_location=dict(source=dict(
                               display_name="J of Tea", issn_l="1234-5678", host_organization_name="Tea Press")))
         for k in range(60)}
asked, alone = [], []


def fake_works(url):
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["filter"][0]
    dois = query.partition(":")[2].split("|")
    asked.append(len(dois))
    return {"results": [WORKS[d] for d in dois if d in WORKS]}


def fake_one(url):
    alone.append(urllib.parse.unquote(urllib.parse.urlparse(url).path).split("doi:")[1])
    return dict(id="https://openalex.org/W99", publication_year=1996) if "sici" in url else {}


got = add_details.look_up([*WORKS, "10.1/3", "10.9/none", "10.1/(sici)4:361,b|c", "10.1/x|y"], fake_works, fake_one)
check("look_up: 50 at a time, each DOI once; one with a comma or | by itself",
      asked == [50, 11] and alone == ["10.1/(sici)4:361,b|c", "10.1/x|y"], (asked, alone))
check("look_up: what is not there is left out", set(got) == {*WORKS, "10.1/(sici)4:361,b|c"}, len(got))
_rows = add_details.add_details([dict(paper_id="a", doi="10.1/5", title="", year="", journal=""),
                                 dict(paper_id="b", doi="10.1/6", title="Own", year="1999", journal=""),
                                 dict(paper_id="c", doi="10.9/none", title="", year="", journal=""), dict(paper_id="d", doi="")], got)
check("empty cells are filled", [_rows[0][c] for c in ("title", "year", "journal", "issn", "publisher", "openalex_id")]
      == ["Tea 5", "2005", "J of Tea", "1234-5678", "Tea Press", "W5"], _rows[0])
check("... a value from the XML stays", [_rows[1][c] for c in ("title", "year", "journal")] == ["Own", "1999", "J of Tea"]
      and _rows[1]["details"] == "from OpenAlex: journal, issn, publisher, openalex_id", _rows[1])
check("... and a paper without an answer stays empty, with the reason",
      [(r["year"], r["details"]) for r in _rows[2:]] == [("", "not in OpenAlex"), ("", "no DOI")], _rows[2:])
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    (_d / "papers.csv").write_text("paper_id,doi,year,methods_words\nx,10.1/7,,120\ny,,2011,80\n", encoding="utf-8")
    _real, add_details.look_up = add_details.look_up, lambda dois: _real(dois, fake_works, fake_one)
    add_details.main([str(_d / "papers.csv"), "--out", str(_d / "info.csv")])
    add_details.look_up = _real
    with open(_d / "info.csv", encoding="utf-8-sig", newline="") as _f:
        _got = list(_csv.DictReader(_f))
    check("add_details: every column of the input, and the new ones",
          [(r["paper_id"], r["year"], r["methods_words"], r["issn"]) for r in _got]
          == [("x", "2007", "120", "1234-5678"), ("y", "2011", "80", "")], _got)
    _meta = _json.loads((_d / "info.meta.json").read_text(encoding="utf-8"))
    check("... and the counts", [_meta[k] for k in ("papers", "found", "not_in_openalex", "no_doi", "without_year")]
          == [2, 1, 0, 1, 0], _meta)
    _said = []
    for _args in ([str(_d / "papers.csv"), "--out", str(_d / "papers.csv")], [str(_d / "info.csv"), "--out", str(_d / "b.csv")]):
        try:
            add_details.main(_args)
        except SystemExit as e:
            _said.append(str(e))
    check("refused: the input as output, and a file that has the columns already",
          len(_said) == 2 and "another file" in _said[0] and "already has the columns issn" in _said[1], _said)


def refused(code):
    """What one_work does when the server answers with this code: its result, or the message it stops with."""
    url = "https://x/works/doi:10.1234/made,up?select=id&api_key=made-up-key&mailto=m%40x.org"
    with mock.patch.object(add_details.web, "get", side_effect=urllib.error.HTTPError(url, code, "", {}, None)):
        try:
            return add_details.one_work(url)
        except SystemExit as stop:
            return str(stop)


_got = [refused(code) for code in (404, 401, 503)]
check("an error for a single paper names the address without the key and the e-mail address", _got == [{}] + [
    f"OpenAlex error {code} for https://x/works/doi:10.1234/made,up?select=id" for code in (401, 503)], _got)

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
