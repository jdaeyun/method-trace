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

# Fixed random order within each year
from order_frame import order  # noqa: E402
frame = [{"openalex_id": f"W{i}", "year": str(2016 + i % 2)} for i in range(10)]
a, b = order(frame, "7"), order(list(reversed(frame)), "7")
check("order does not depend on input order", [r["openalex_id"] for r in a] == [r["openalex_id"] for r in b])
check("rank restarts each year", [r["rank"] for r in a] == [1, 2, 3, 4, 5] * 2
      and [r["year"] for r in a] == ["2016"] * 5 + ["2017"] * 5)
check("another seed, another order", [r["openalex_id"] for r in order(frame, "8")] != [r["openalex_id"] for r in a])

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
