"""Checks for `methodtrace annotate`: its file of records, its server and
what the page is given. The page itself: tests/annotate_browser.js."""
import contextlib
import csv
import http.client
import io
import json
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "annotation"), str(ROOT / "tests")]
import annotate  # noqa: E402
import batch  # noqa: E402
import compare  # noqa: E402
from make_pdf import make_pdf  # noqa: E402
from records import NotSaved, RecordsFile  # noqa: E402
import upgrade_workbook  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def run(main, *args):
    """(what it printed, its exit message or None)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            main([str(a) for a in args])
        except SystemExit as e:
            return out.getvalue(), str(e.code)
    return out.getvalue(), None


def options(records, papers=(), **more):
    """The options of the command, as start and go_on take them."""
    given = dict(records=str(records), papers=[str(p) for p in papers], items=None, annotator="", folder=None,
                 from_batch=None, sample=None, strata=None, papers_file=None, id_column="paper_id", seed=2010)
    return type("Options", (), {**given, **more})()


def refused(call, *args, **kwargs):
    """The message of the error, or None."""
    try:
        call(*args, **kwargs)
    except ValueError as e:         # MethodTraceError and NotSaved are ValueErrors
        return str(e)
    return None


ITEMS = [i for i in yaml.safe_load((ROOT / "annotation/items_transparency.yaml").read_text(encoding="utf-8"))["items"]
         if i.get("status") != "retired"]
IDS = [i["id"] for i in ITEMS]

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    papers = tmp / "papers"
    papers.mkdir()
    make_pdf(papers / "tea.pdf", [["We drank tea."], ["Competing interests", "None declared."]])
    (papers / "cup.xml").write_text("<article><body><sec><title>Funding</title><p>The Cup Fund paid.</p></sec></body>"
                                    "</article>", encoding="utf-8")

    # --- a new file ---
    book = tmp / "judged" / "tea.csv"
    job = annotate.start(options(book, [papers], annotator="AB"))
    rows = read(book)
    check("a new file has a row for each paper and item", [(r["paper_id"], r["item_id"]) for r in rows]
          == [(p, i) for p in ("cup", "tea") for i in IDS], rows[:1])
    check("the file of a paper is named as seen from the records", rows[-1]["file"] == "../papers/tea.pdf", rows[-1])
    check("the items file and its version are noted", rows[0]["items_file"] == "items_transparency"
          and rows[0]["items_version"] != "", rows[0])
    before = book.read_bytes()
    check("an existing file is not started again",
          "exists already" in (refused(annotate.start, options(book, [papers])) or "") and book.read_bytes() == before)
    out, stop = run(annotate.main, book, papers, "--no-browser")
    check("papers for an existing file are refused", stop == "2" and "exists already" in out, out)
    out, stop = run(annotate.main, tmp / "none.csv", "--no-browser")
    check("a new file needs papers", stop == "2" and "does not exist" in out, out)
    out, stop = run(annotate.main, tmp / "judged.xlsx", papers, "--no-browser")
    check("the records must be a CSV file", stop == "2" and "must be a .csv" in out, out)

    # --- what the page is given ---
    data = job.data()
    check("the page has the definitions", [(i["id"], i["reported_if"], i["not_if"]) for i in data["items"]]
          == [(i["id"], i["reported_if"], i["not_if"]) for i in ITEMS])
    check("the page is not told how the tool looks for an item", all(set(i) == {
        "id", "label", "reported_if", "not_if", "status", "group", "fields", "definition"} for i in data["items"]), data["items"][0])
    check("the page has only these parts", set(data) == {
        "format", "tool_version", "name", "annotator", "items_version", "choices", "scope", "na", "methods_only", "help", "notes",
        "items", "papers", "records", "eligibility", "decide"}, sorted(data))
    check("the file of one person has nothing to settle", data["decide"] is None)
    check("no item of the bundled file is on eligibility", data["eligibility"] == "")
    check("a paper is its name and its kind", data["papers"] == [
        {"id": "cup", "type": "xml", "file": "cup.xml"}, {"id": "tea", "type": "pdf", "file": "tea.pdf"}], data["papers"])
    ts = annotate.start(options(tmp / "ts.csv", [papers], items=ROOT / "tests/profiles/items_ts.yaml")).data()
    fields = {i["id"]: i["fields"] for i in ts["items"]}
    check("tool items ask for the tool and the basis", fields["tool_screening"] == ["tool_names", "use_basis"], fields)
    check("a tool without a known use has no basis to give", fields["tool_use_unspecified"] == ["tool_names"], fields)
    check("checking of the analysis asks for the step", fields["check_analysis_independent"] == ["analysis_step"], fields)
    check("other items ask for nothing more", fields["registration"] == [], fields)
    check("the mark for outside the Methods is only for a scope of the Methods",
          (ts["methods_only"], data["methods_only"]) == (True, False))

    check("only the columns that are asked for are explained", (list(ts["help"]), list(data["help"]))
          == (["tool_names", "use_basis", "analysis_step", "outside_methods"], []), (ts["help"], data["help"]))

    # --- the server ---
    server, url = annotate.make_server(job)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = urllib.parse.urlsplit(url)
    check("the server listens on this computer only", server.server_address[0] == "127.0.0.1", server.server_address)
    other, other_url = annotate.make_server(job)
    other.server_close()
    check("the address has a long random part", len(at.path.strip("/")) >= 32
          and other_url.split("/")[3] != at.path.strip("/"), url)

    def ask(path, body=None, start=at.path, **headers):
        """(status, headers, content) of a request for start + path"""
        link = http.client.HTTPConnection("127.0.0.1", at.port, timeout=10)
        if body is not None:
            headers.setdefault("Content-Type", "application/json")
            body = body if isinstance(body, bytes) else json.dumps(body).encode()
        link.request("GET" if body is None else "POST", start + path, body, headers)
        r = link.getresponse()
        got = r.status, dict(r.getheaders()), r.read()
        link.close()
        return got

    def save(values, paper="tea", item="coi", **headers):
        return ask("save", dict(paper=paper, item=item, values=values), **headers)

    status, headers, content = ask("")
    check("the page is given out", status == 200 and b"MethodTrace annotation" in content, status)
    policy = headers.get("Content-Security-Policy", "")
    check("the page can ask only this server", "default-src 'none'" in policy and "connect-src 'self'" in policy
          and "script-src 'self';" in policy and "http" not in policy, policy)
    check("its scripts are there", [ask(n)[0] for n in ("annotate.js", "pdf.min.js", "pdf.worker.min.js")] == [200] * 3)
    policies = {n: ask(n)[1].get("Content-Security-Policy") for n in ("annotate.js", "pdf.min.js", "pdf.worker.min.js")}
    check("the scripts come with the same policy: a worker is under that of its own file", set(policies.values()) == {policy}, policies)
    status, _, content = ask("data")
    check("the page gets the data", status == 200 and json.loads(content) == json.loads(json.dumps(job.data())), status)
    status, headers, content = ask("paper/1")
    check("a PDF is given out as it is", status == 200 and content == (papers / "tea.pdf").read_bytes()
          and headers["Content-Type"] == "application/pdf" and headers["X-Same-File"] == "yes", headers)
    status, headers, _ = ask("paper/0")
    check("an XML file is given out as text", status == 200 and headers["Content-Type"].startswith("text/plain")
          and headers["X-Content-Type-Options"] == "nosniff", headers)
    odd = ["paper/2", "paper/-1", "paper/", "paper/x", "paper/1/../../judged/tea.csv", "../annotate.py", "index.html", "tea.csv",
           "paper/%31", "paper/%C2%B2"]
    check("nothing else is given out", [ask(p)[0] for p in odd] == [404] * len(odd), [ask(p)[0] for p in odd])

    # requests that are not from the page
    token = at.path.strip("/")
    wrong = [dict(start="/"), dict(start=f"/{token[:-1]}/"), dict(start=f"/{token}"),
             dict(Host="evil.example"), dict(Host=f"evil.example:{at.port}"), dict(Origin="https://evil.example"),
             dict(Origin="null")]
    check("a request that is not from the page reads nothing", [ask("data", **w)[0] for w in wrong] == [404] * len(wrong),
          [ask("data", **w)[0] for w in wrong])
    before = book.read_bytes()
    got = [save({"reported": "no"}, **w)[0] for w in wrong + [{"Content-Type": "text/plain"}]]
    check("a request that is not from the page saves nothing", got == [404] * len(got) and book.read_bytes() == before, got)
    # a connection closed with something unread is cut off, and the answer may be lost with it
    long = [ask("save", b" " * 900_000, start=start, **{"Content-Type": kind})[0]
            for start, kind in (("/", "application/json"), (at.path, "text/plain")) for _ in range(10)]
    check("... and is told so, also when it is long", long == [404] * 20, long)
    check("the page's own Origin is accepted", ask("data", Origin=f"http://127.0.0.1:{at.port}")[0] == 200)

    # --- saving ---
    status, _, _ = save({"reported": "yes", "page": "2"})
    row = {r["item_id"]: r for r in read(book) if r["paper_id"] == "tea"}["coi"]
    check("an answer is in the file at once", status == 200 and (row["reported"], row["page"]) == ("yes", "2"), row)
    check("with who gave it and when", row["annotator"] == "AB" and len(row["saved_at"]) == 20
          and row["saved_at"].endswith("Z"), row)
    save({"evidence_note": " two\nlines,\twith \"quotes\" "})
    after = read(book)
    row = {r["item_id"]: r for r in after if r["paper_id"] == "tea"}["coi"]
    check("a later change keeps the rest of the answer", (row["reported"], row["page"], row["evidence_note"])
          == ("yes", "2", 'two lines, with "quotes"'), row)
    check("no other row changed", [r for r in after if (r["paper_id"], r["item_id"]) != ("tea", "coi")]
          == [r for r in rows if (r["paper_id"], r["item_id"]) != ("tea", "coi")])
    check("the page gets the answers back", job.data()["records"] == {"tea": {"coi": {
        "reported": "yes", "page": "2", "evidence_note": 'two lines, with "quotes"'}}}, job.data()["records"])
    before = book.read_bytes()
    bad = [save({"reported": "maybe"}), save({"use_basis": "guess"}), save({"paper_id": "x"}), save({"saved_at": "x"}),
           save({"page": 2}), save({"comment": "x" * 20001}), save({"reported": "yes"}, paper="none"),
           save({"reported": "yes"}, item="none"), save({"reported": "yes"}, item=["coi"]), ask("save", ["coi"]), ask("save", b"{")]
    check("what is not an answer is refused", [b[0] for b in bad] == [409] * 10 + [400], [b[0] for b in bad])
    check("a refused answer changes nothing", book.read_bytes() == before)
    check("the reason is given", "maybe" in json.loads(bad[0][2])["error"], bad[0][2])
    check("a request that is too long is not read", ask("save", b"{}", **{"Content-Length": "2000000"})[0] == 413)

    # many answers at the same time
    todo = [(p, i) for p in ("cup", "tea") for i in IDS]
    threads = [threading.Thread(target=save, args=({"reported": "no", "comment": f"{p} {i}"}, p, i)) for p, i in todo]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("answers given at the same time are all saved", [(r["reported"], r["comment"]) for r in read(book)]
          == [("no", f"{p} {i}") for p, i in todo], read(book)[:2])
    check("no half-written file stays", sorted(p.name for p in book.parent.iterdir()) == ["tea.csv"])

    # a file that cannot be written: the answer is not lost in silence
    beside = book.with_name("tea.csv.part")
    beside.mkdir()
    before = book.read_bytes()
    status, _, content = save({"reported": "yes"})
    check("an answer that cannot be written is reported", status == 409 and "cannot be written" in json.loads(content)["error"],
          content)
    check("and is not shown as saved", book.read_bytes() == before
          and job.data()["records"]["tea"]["coi"]["reported"] == "no", job.data()["records"]["tea"]["coi"])
    beside.rmdir()
    check("the next try saves it", save({"reported": "yes"})[0] == 200
          and [r["reported"] for r in read(book) if (r["paper_id"], r["item_id"]) == ("tea", "coi")] == ["yes"])

    # a paper changed or gone since the start
    (papers / "cup.xml").write_text("<article/>", encoding="utf-8")
    check("a changed paper is marked", ask("paper/0")[1]["X-Same-File"] == "no")
    (papers / "tea.pdf").rename(tmp / "tea.pdf")
    check("a paper that is gone is reported", ask("paper/1")[0] == 404)
    book.write_bytes(book.read_bytes() + b"\r\n")
    status, _, content = save({"reported": "no"})
    check("a file changed by another program is not overwritten", status == 409 and book.read_bytes().endswith(b"\r\n\r\n")
          and "changed by another program" in json.loads(content)["error"], content)
    server.shutdown()
    server.server_close()

    # --- going on ---
    again = annotate.go_on(options(book))
    check("a file is gone on with", again.data()["records"]["tea"]["coi"]["reported"] == "yes"
          and [p["type"] for p in again.data()["papers"]] == ["xml", None], again.data()["papers"])
    check("a paper that moved is found in --folder",
          [p["type"] for p in annotate.go_on(options(book, folder=str(tmp))).data()["papers"]] == ["xml", "pdf"])
    check("another items file is refused", "are not those of the items file"
          in (refused(annotate.go_on, options(book, items=ROOT / "tests/profiles/items_ts.yaml")) or ""))
    (tmp / "other.csv").write_text("paper_id,item_id,reported\na,coi,yes\n", encoding="utf-8")
    check("a CSV of another kind is refused", "not a file of methodtrace annotate"
          in (refused(RecordsFile, tmp / "other.csv") or ""))
    (tmp / "twice.csv").write_bytes(book.read_bytes().rstrip(b"\r\n") + b"\r\n" + book.read_bytes().split(b"\r\n")[1] + b"\r\n")
    check("the same paper and item twice is refused", "two rows" in (refused(RecordsFile, tmp / "twice.csv") or ""))
    try:
        RecordsFile(book).save("tea", "label", {"reported": "no"}, "", "")
        check("an unknown item is not saved", False)
    except NotSaved as e:
        check("an unknown item is not saved", "no such paper and item" in str(e), e)

    # --- a drawn sample, and compare ---
    papers2, results = tmp / "more", tmp / "results"
    papers2.mkdir()
    for k in range(6):
        body = "<title>Competing interests</title><p>None declared.</p>" if k % 2 else "<title>Results</title><p>Tea.</p>"
        (papers2 / f"p{k}.xml").write_text(f"<article><body><sec>{body}</sec></body></article>", encoding="utf-8")
    run(batch.main, "transparency", papers2, "--out", results)
    drawn = tmp / "drawn.csv"
    given = options(drawn, from_batch=str(results), sample=4)
    with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()):
        job = annotate.start(given)
    sample = read(tmp / "drawn_sample.csv")
    check("the papers drawn are in the order of the sample", [p["id"] for p in job.data()["papers"]]
          == [r["paper_id"] for r in sample] and len(sample) == 4, sample)
    check("the commands for afterwards are printed", f"methodtrace compare {drawn} " in said.getvalue()
          and "--reference " in said.getvalue(), said.getvalue())
    hits = [h["sentence"] for p in (results / "hits").glob("*.csv") for h in read(p)]
    got = job.data()
    check("nothing of the results is in what the page gets", "None declared." in hits and got["records"] == {}
          and "None declared" not in json.dumps(got)
          and all(set(p) == {"id", "type", "file"} for p in got["papers"]), got["papers"])
    for pid in [r["paper_id"] for r in sample]:
        job.save({"paper": pid, "item": "coi", "values": {"reported": "yes" if int(pid[1]) % 2 else "no"}})
    reference = tmp / "reference.csv"
    out, stop = run(compare.main, drawn, *sorted((results / "hits").glob("*.csv")), "--papers", results / "papers.csv",
                    "--reference-table", reference)
    truth = {r["paper_id"]: str(int(r["paper_id"][1]) % 2) for r in sample}
    odd_ones = sum(v == "1" for v in truth.values())
    check("compare reads the file", stop is None and f"coi,all,4,{odd_ones},0,0,{4 - odd_ones},1.00,1.00" in out, out)
    check("and makes the reference table from it", {r["paper_id"]: r["coi"] for r in read(reference)} == truth, read(reference))
    out, stop = run(compare.main, tmp / "drawn_sample.csv", *sorted((results / "hits").glob("*.csv")))
    check("compare refuses another CSV", "no columns" in (stop or ""), (out, stop))
    (papers2 / f"{sample[0]['paper_id']}.xml").unlink()
    given = options(tmp / "gone.csv", from_batch=str(results), sample=4)
    check("a drawn paper that is gone stops it before anything is written",
          "not where the batch read them" in (refused(annotate.start, given) or "")
          and not (tmp / "gone_sample.csv").exists() and not (tmp / "gone.csv").exists())

    # --- the page as one file ---
    (papers / "tea.pdf").write_bytes((tmp / "tea.pdf").read_bytes())
    # records that name no file, as agree --final makes of two workbooks
    bare = tmp / "bare.csv"
    rows = [dict(r, file="", file_sha256="") for r in read(book)]
    with open(bare, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (tmp / "both").mkdir()
    for name, place in (("cup.xml", papers), ("tea.pdf", tmp)):
        (tmp / "both" / name).write_bytes((place / name).read_bytes())
    job = annotate.go_on(options(bare, folder=str(tmp / "both")))
    check("records that name no file: the papers are found in --folder by their ids",
          [(p["id"], p["type"], p["file"]) for p in job.data()["papers"]] == [("cup", "xml", "cup.xml"), ("tea", "pdf", "tea.pdf")], job.data()["papers"])
    check("... and nothing says that they are other files", [job.paper(n)[1] for n in (0, 1)] == [True, True])
    check("... their names are in the page without Python", [(p["type"], p["file"], p["file_size"]) for p in annotate.task(job, "x.csv")["papers"]]
          == [("xml", "cup.xml", 10), ("pdf", "tea.pdf", len((tmp / "tea.pdf").read_bytes()))], annotate.task(job, "x.csv")["papers"])
    check("... without --folder they are not found", [p["type"] for p in annotate.go_on(options(bare)).data()["papers"]] == [None, None])
    made = tmp / "pages" / "ask.html"
    before = book.read_bytes()
    out, stop = run(annotate.main, book, "--html", made)
    page = made.read_text(encoding="utf-8")
    inside = json.loads(page.split('id="embedded-data" type="application/json">', 1)[1].split("</script>", 1)[0])
    check("--html writes the page and ends", stop is None and "2 papers, 6 items" in out and f"answers in {book} are not in it" in out, (out, stop))
    check("it has the items and the papers", inside["items"] == json.loads(json.dumps(data["items"]))
          and [(p["id"], p["type"], p["file"], p["file_size"]) for p in inside["papers"]]
          == [("cup", "xml", "cup.xml", 10), ("tea", "pdf", "tea.pdf", len((tmp / "tea.pdf").read_bytes()))], inside["papers"])
    check("no answers, nobody's name and no comments", inside["records"] == {} and inside["annotator"] == ""
          and "cup fund" not in page and book.read_bytes() == before)
    check("only these parts", set(inside) == set(data) | {"schema_version", "page_id", "columns", "items_file"} and all(
        set(p) == {"id", "type", "file", "file_sha256", "file_size"} for p in inside["papers"]), sorted(inside))
    check("nothing about the folders of this computer", str(tmp) not in page and "../papers" not in page)
    policy = page.split('http-equiv="Content-Security-Policy" content="', 1)[1].split('"', 1)[0]
    check("the page can send no request", "default-src 'none'" in policy and "connect-src blob:;" in policy
          and "http" not in policy and "form-action 'none'" in policy, policy)
    check("PDF.js and the code are in it", "src=" not in page.split("<body>")[1].split("<script")[1].split(">")[0]
          and '<script src="' not in page and 'id="pdf.min.js"' in page and 'id="pdf.worker.min.js"' in page)
    run(annotate.main, book, "--html", tmp / "second.html")
    check("each page keeps its answers under a name of its own",
          inside["page_id"] not in (tmp / "second.html").read_text(encoding="utf-8"))
    out, stop = run(annotate.main, book, "--task", tmp / "ask.json", "--html", tmp / "both.html")
    alone = json.loads((tmp / "ask.json").read_text(encoding="utf-8"))
    check("a task file has what the page has in it", stop is None and set(alone) == set(inside) and alone["records"] == {}
          and [{**alone, "page_id": "", "name": ""}] == [{**inside, "page_id": "", "name": ""}], sorted(alone))
    check("the page and the task written together are the same task", alone["page_id"] in (tmp / "both.html").read_text(encoding="utf-8"))
    out, stop = run(annotate.main, book, "--task", tmp / "ask.csv")
    check("--task must be a JSON file", stop == "2" and "must be a .json" in out, out)
    empty = annotate.one_page(None)
    check("the page for the web site has no task", 'id="embedded-data" type="application/json">null</script>' in empty
          and "tea.pdf" not in empty and policy in empty)
    out, stop = run(annotate.main, book, "--html", tmp / "page.csv")
    check("--html must be an HTML file", stop == "2" and "must be an .html" in out, out)
    out, stop = run(annotate.main, book, "--html", tmp / "page.html", "--annotator", "AB")
    check("--annotator does not go with --html", stop == "2" and "does not go with --html" in out, out)

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # --- moving the records to a new items file ---
    for name in ("a", "b"):
        (tmp / f"{name}.xml").write_text("<article/>", encoding="utf-8")
    def item(name, asks, **more):
        return dict(id=name, group="g", label=name.title(), status="active", reported_if=asks, not_if="Else.", **more)
    first = dict(version="1.0", items=[item("tea", "Tea is drunk."), item("cup", "A cup is named."), item("pot", "A pot."),
                                       item("tray", "A tray.")])
    second = dict(version="2.0", items=[item("tea", "Tea is\n  drunk."), item("cup", "A cup or a mug is named."),
                                        item("kettle", "A kettle.", renamed_from=["pot"]), item("spoon", "A spoon."),
                                        dict(item("tray", "A tray."), status="retired"), dict(item("jug", "A jug."), status="retired")])
    for name, spec in (("one", first), ("two", second)):
        (tmp / f"{name}.yaml").write_text(yaml.safe_dump(spec), encoding="utf-8")
    old, new = tmp / "old.csv", tmp / "moved" / "new.csv"
    job = annotate.start(options(old, [tmp / "a.xml", tmp / "b.xml"], items=str(tmp / "one.yaml"), annotator="AB"))
    for what, values in (("tea", {"reported": "yes", "evidence_note": "tea"}), ("cup", {"reported": "no", "comment": "a mug"}),
                         ("pot", {"reported": "yes"})):
        job.save({"paper": "a", "item": what, "values": values})
    before = old.read_bytes()
    out, stop = run(upgrade_workbook.main, old, new, "--items", tmp / "two.yaml")
    rows = {(r["paper_id"], r["item_id"]): r for r in read(new)}
    check("a row for each paper and item of the new file; a retired item stays when the old file has it",
          list(rows) == [(p, i) for p in "ab" for i in ("tea", "cup", "kettle", "spoon", "tray")], list(rows))
    got = {i: (rows["a", i]["reported"], rows["a", i]["evidence_note"], rows["a", i]["comment"]) for i in ("tea", "cup", "kettle", "spoon")}
    check("the answers are copied; those to check are marked", got == {
        "tea": ("yes", "tea", ""), "cup": ("no", "", "Definition changed (items 2.0): please check this row. a mug"),
        "kettle": ("yes", "", "Moved from pot (items 2.0): the definition changed, please check this row."),
        "spoon": ("", "", "")}, got)
    was = {r["item_id"]: r for r in read(old) if r["paper_id"] == "a"}
    check("with who gave them and when", all((rows["a", i]["annotator"], rows["a", i]["saved_at"]) == ("AB", was[i]["saved_at"])
          for i in ("tea", "cup")) and rows["a", "spoon"]["annotator"] == "" and rows["b", "tea"]["saved_at"] == "", rows["a", "tea"])
    check("it says what it did", stop is None and "Copied 3 filled rows. Definitions changed: cup. New items to fill: spoon." in out, (out, stop))
    check("the old file is as it was", old.read_bytes() == before)
    check("the papers are found from the new folder", rows["a", "tea"]["file"] == "../a.xml", rows["a", "tea"]["file"])
    with contextlib.redirect_stderr(io.StringIO()) as said:
        moved = annotate.go_on(options(new))
    check("the new file is gone on with", said.getvalue() == "" and moved.data()["items_version"] == "2.0"
          and [p["type"] for p in moved.data()["papers"]] == ["xml", "xml"], said.getvalue())
    out, stop = run(upgrade_workbook.main, old, new, "--items", tmp / "two.yaml")
    check("a file that is there is not written over", "exists already" in (stop or ""), (out, stop))
    out, stop = run(upgrade_workbook.main, old, old, "--items", tmp / "two.yaml")
    check("OLD and NEW must differ", "the same file" in (stop or "") and old.read_bytes() == before, (out, stop))
    out, stop = run(upgrade_workbook.main, old, tmp / "new.xlsx", "--items", tmp / "two.yaml")
    check("a CSV stays a CSV", "must be a .csv file" in (stop or ""), (out, stop))

    # answers to the old item and to the new one, and a paper without a file
    both = dict(first, items=first["items"] + [item("kettle", "A kettle.")])
    (tmp / "both.yaml").write_text(yaml.safe_dump(both), encoding="utf-8")
    job = annotate.start(options(tmp / "both.csv", [tmp / "a.xml", tmp / "b.xml"], items=str(tmp / "both.yaml")))
    for paper, what in (("a", "pot"), ("a", "kettle"), ("b", "pot")):
        job.save({"paper": paper, "item": what, "values": {"reported": "yes" if what == "pot" else "no", "comment": f"see {what}"}})
    text = (tmp / "both.csv").read_text(encoding="utf-8-sig")
    (tmp / "both.csv").write_text(text.replace(",b.xml,", ",,"), encoding="utf-8")
    out, stop = run(upgrade_workbook.main, tmp / "both.csv", tmp / "moved" / "both.csv", "--items", tmp / "two.yaml")
    rows = {(r["paper_id"], r["item_id"]): r for r in read(tmp / "moved" / "both.csv")}
    check("an old answer that finds the new item answered is named", (rows["a", "kettle"]["reported"], rows["a", "kettle"]["comment"])
          == ("no", "Also filled: pot, not copied (items 2.0): please check this row. see kettle")
          and rows["b", "kettle"]["comment"].startswith("Moved from pot (items 2.0): "), rows["a", "kettle"])
    check("a paper without a file has none after the move", [rows[p, "tea"]["file"] for p in "ab"] == ["../a.xml", ""], rows["b", "tea"]["file"])

    # a file with its header only, and one with a row twice
    lines = (tmp / "both.csv").read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp / "empty.csv").write_text(lines[0], encoding="utf-8")
    out, stop = run(upgrade_workbook.main, tmp / "empty.csv", tmp / "x.csv", "--items", tmp / "two.yaml")
    check("a file without rows is refused", "empty.csv has no rows" in (stop or ""), (out, stop))
    twice = [dict(paper_id="a", item_id="tea")] * 2
    check("a row twice is refused before anything is written", "two rows for the same" in (refused(RecordsFile, tmp / "twice.csv", twice) or "")
          and not (tmp / "twice.csv").exists())

    # an item that is gone
    fewer = dict(second, items=[i for i in second["items"] if i["id"] != "cup"])
    (tmp / "two.yaml").write_text(yaml.safe_dump(fewer), encoding="utf-8")
    out, stop = run(upgrade_workbook.main, old, tmp / "less.csv", "--items", tmp / "two.yaml")
    check("answers to an item that is gone stop it", "a/cup" in (stop or "") and not (tmp / "less.csv").exists(), (out, stop))
    out, stop = run(upgrade_workbook.main, old, tmp / "less.csv", "--items", tmp / "two.yaml", "--drop")
    check("--drop leaves them out", stop is None and "Dropped 1 filled rows" in out
          and "cup" not in {r["item_id"] for r in read(tmp / "less.csv")}, (out, stop))

    # the items file changed under the records
    first["items"][0]["reported_if"] = "Tea is poured."
    first["version"] = "1.1"
    (tmp / "one.yaml").write_text(yaml.safe_dump(first), encoding="utf-8")
    with contextlib.redirect_stderr(io.StringIO()) as said:
        annotate.go_on(options(old))
    check("going on with a changed definition names it", "the definition of tea is not the one" in said.getvalue()
          and "upgrade-workbook" in said.getvalue(), said.getvalue())
    out, stop = run(upgrade_workbook.main, old, tmp / "own.csv")
    check("without --items a CSV keeps its own items file", stop is None and "Definitions changed: tea." in out, (out, stop))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
