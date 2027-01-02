"""Judge papers in the browser, beside the paper, without the tool's results.

Usage:
    python annotation/annotate.py RECORDS.csv PAPER_OR_FOLDER [...] [--items ITEMS.yaml] [--annotator NAME]
    python annotation/annotate.py RECORDS.csv --from-batch RESULTS --sample N [--strata COLUMN ...]
    python annotation/annotate.py RECORDS.csv                 (go on with a file started before)
    python annotation/annotate.py RECORDS.csv [...] --html PAGE.html   (a page for someone without Python)
    python annotation/annotate.py RECORDS.csv [...] --task TASK.json   (the same for the page on the web site)

The page shows a paper and, beside it, the items with their definitions.
Each answer is written to RECORDS.csv at once (records.py): one row per
paper and item, with the columns of the workbook. `compare` reads it as it
reads a workbook. Papers are PDF or JATS XML; with --from-batch they are
drawn as `workbook --from-batch` draws them, and RECORDS_sample.csv lists
them.

The page is given nothing of what the tool found, and not how the tool
looks for an item (tool_output and match of the items file): a judgement
made after seeing that cannot measure the tool. So this is a page of its
own and not a part of the viewer.

With --html the page is written to one file instead, for a person without
Python: they open it, choose the folder with their copies of the papers
and send back the CSV that the page saves. That CSV is the same kind of file
as RECORDS.csv. The page holds no paper, and none of the answers that
RECORDS.csv has, so that several people can judge the same papers without
seeing each other's answers. --task writes only what is in such a page: the
project's web site has the page without a task (website/build.py), and a person
opens the task there. Nothing of it is sent to the site.

Else it is a small web server of the Python standard library that answers only
this computer (127.0.0.1), only for the address it prints, which has a
random part. It gives out the papers of the file and the page, nothing
else, and the page can ask nothing of any other address. Ctrl+C stops it.
"""
import argparse
import datetime
import hashlib
import hmac
import json
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.annotate
    from ..errors import MethodTraceError, reported
    from ..judge import number_items
    from ..paths import items_file, items_for_output, items_label
    from ..version import __version__
    from .records import (CHOICES, DEFAULT_NA, DEFAULT_SCOPE, FILLED, HELP, ITEM_COLUMNS, NotSaved,
                          RecordsFile, check_sampling_options, definition, eligibility_item, next_commands, sampling_options,
                          seen_from, write_sample)
else:                           # python annotation/annotate.py
    sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
    from errors import MethodTraceError, reported  # noqa: E402
    from judge import number_items  # noqa: E402
    from paths import items_file, items_for_output, items_label  # noqa: E402
    from version import __version__  # noqa: E402
    from records import (CHOICES, DEFAULT_NA, DEFAULT_SCOPE, FILLED, HELP, ITEM_COLUMNS,  # noqa: E402
                         NotSaved, RecordsFile, check_sampling_options, definition, eligibility_item, next_commands,
                         sampling_options, seen_from, write_sample)

DEFAULT_ITEMS = "items_transparency"
VIEWER = HERE.parent / "viewer"         # installed and in the repository
# what the server gives out besides the papers: {address: (file, type)}
FILES = {"": ("annotate.html", "text/html; charset=utf-8"),
         "annotate.js": ("annotate.js", "text/javascript; charset=utf-8"),
         "pdf.min.js": ("pdfjs/pdf.min.js", "text/javascript; charset=utf-8"),
         "pdf.worker.min.js": ("pdfjs/pdf.worker.min.js", "text/javascript; charset=utf-8")}
# no request can leave the page, also if a crafted PDF ran code in it
POLICY = ("default-src 'none'; script-src 'self'; worker-src 'self'; style-src 'self' 'unsafe-inline'; "
          "img-src data: blob:; font-src data: blob:; connect-src 'self'; base-uri 'none'; "
          "form-action 'none'; frame-ancestors 'none'")
# the same for the page as one file
FILE_POLICY = ("default-src 'none'; script-src blob: 'unsafe-inline'; worker-src blob:; style-src 'unsafe-inline'; "
               "img-src data: blob:; font-src data: blob:; connect-src blob:; base-uri 'none'; form-action 'none'")
# of a task: 1, or 2 with items that ask for a number, which the page of an older release cannot show
YES_NO, WITH_NUMBERS = 1, 2
MOST = 1_000_000                # bytes of one request to save


def load_items(path, keep=()):
    """(items to judge, the whole file): those not retired, and the
    retired ones in keep."""
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    try:
        number_items(spec["items"])
    except ValueError as e:
        raise MethodTraceError(f"{path}: {e}") from None
    return [i for i in spec["items"] if i.get("status") != "retired" or i["id"] in keep], spec


def task(annotation, name):
    """What a page without the server needs: the papers and the items, with
    no answers (but those already final in a file of several people). name: of
    the CSV to send back."""
    version = WITH_NUMBERS if number_items(annotation.items) else YES_NO
    data = dict(annotation.data(), schema_version=version, name=name, records={}, annotator="",
                page_id=secrets.token_hex(8), columns=annotation.records.columns,
                items_file=annotation.records.rows[0]["items_file"])
    names = {r["paper_id"]: r for r in annotation.records.rows}
    if data["decide"]:
        data["final"] = {pid: {i: dict(values=values, **{c: annotation.records.at[pid, i][c] for c in ("annotator", "saved_at")})
                               for i, values in items.items()
                               if annotation.records.at[pid, i]["settled_by"] != "discussion"}
                         for pid, items in annotation.answers().items()}
    # only the name of a file: its folder is the business of this computer
    data["items_file"] = Path(data["items_file"]).name
    data["papers"] = [{"id": pid, "file": file, "file_sha256": sha256,
                       "file_size": path.stat().st_size if path else None,
                       "type": "pdf" if file.lower().endswith(".pdf") else "xml"}
                      for pid, path, sha256 in annotation.papers
                      for file in [Path(names[pid]["file"] or path or "").name]]
    return data


def one_page(data):
    """The page as one file with this task in it. None: a page that asks
    for a task file."""
    if __package__:
        from ..export_json import VIEWER_LIBRARY, json_script
    else:
        from export_json import VIEWER_LIBRARY, json_script
    page = (VIEWER / "annotate.html").read_text(encoding="utf-8")
    code = (VIEWER / "annotate.js").read_text(encoding="utf-8")
    script, meta = '<script src="annotate.js"></script>', '<meta charset="utf-8">'
    for part in (script, meta):
        if page.count(part) != 1:
            raise MethodTraceError(f"{VIEWER / 'annotate.html'}: {part} not found")
    if "</script" in code.lower() or "<!--" in code:
        raise MethodTraceError(f"{VIEWER / 'annotate.js'} cannot be put into a page")
    blocks = json_script("embedded-data", data) + "".join(
        json_script(name, (VIEWER / "pdfjs" / name).read_text(encoding="utf-8")) for name in VIEWER_LIBRARY)
    page = page.replace(script, f"{blocks}<script>\n{code}</script>")
    return page.replace(meta, f'{meta}\n<meta http-equiv="Content-Security-Policy" content="{FILE_POLICY}">')


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def new_rows(papers, items, out, items_name, version):
    """The empty rows of a new file. papers: [(paper id, path)] in the
    order to judge them."""
    rows = []
    for pid, path in papers:
        about = dict(file=seen_from(Path(out).parent, path), file_sha256=file_sha256(path),
                     items_file=items_name, items_version=version)
        rows += [dict(paper_id=pid, item_id=i["id"], label=i["label"], status=i.get("status", ""),
                      definition=definition(i), **about)
                 for i in items]
    return rows


class Annotation:
    """A file of records with its items and papers: what the page is given
    (data), what it can save, and where the papers are."""

    def __init__(self, records, items, spec, annotator="", folder=None):
        self.records, self.annotator, self.lock = records, annotator, threading.Lock()
        self.items, self.spec = items, spec
        first = {}
        for r in records.rows:
            first.setdefault(r["paper_id"], r)
        # the records of a workbook name no file (agree --final): by the id then
        ids = dict(named_papers([folder])) if folder and not all(r["file"] for r in first.values()) else {}
        self.papers = [(pid, self._path(r, folder, ids), r["file_sha256"]) for pid, r in first.items()]

    def _path(self, row, folder, ids):
        """The file of a paper: where it was, or by its name in folder.
        ids: {paper id: path} of the papers in folder, for a row without a
        file."""
        if not row["file"]:
            return Path(ids[row["paper_id"]]) if row["paper_id"] in ids else None
        places = [self.records.path.parent / row["file"]]
        if folder:
            places.append(Path(folder) / Path(row["file"]).name)
        return next((p for p in places if p.is_file()), None)

    def data(self):
        """What the page shows. The items without tool_output and match."""
        guide = self.spec.get("annotation_guide") or {}
        titles = self.spec.get("group_titles") or {}
        def fields(item):
            return [c for c, test in ITEM_COLUMNS.items() if test([item])
                    and not (c == "use_basis" and item["id"] == "tool_use_unspecified")]
        methods_only = bool(guide.get("outside_methods", not guide.get("scope")))
        asked = {c for i in self.items for c in fields(i)} | ({"outside_methods"} if methods_only else set())
        return {
            "format": "methodtrace-annotation", "tool_version": __version__,
            "name": self.records.path.name, "annotator": self.annotator,
            "items_version": str(self.spec.get("version", "")), "choices": CHOICES,
            "scope": guide.get("scope") or DEFAULT_SCOPE, "na": guide.get("na_example") or DEFAULT_NA,
            # whether an item found only outside the Methods is worth a mark
            "methods_only": methods_only, "help": {c: text for c, text in HELP.items() if c in asked},
            "notes": [{"label": n["label"], "text": n["text"]} for n in guide.get("notes") or []],
            "items": [dict({k: i.get(k, "") for k in ("id", "label", "reported_if", "not_if", "status")},
                           group=titles.get(i.get("group"), i.get("group") or ""), fields=fields(i),
                           definition=definition(i))
                      for i in self.items],
            "papers": [{"id": pid, "type": None if path is None else
                        "pdf" if path.suffix.lower() == ".pdf" else "xml", "file": path.name if path else ""}
                       for pid, path, _ in self.papers],
            "eligibility": eligibility_item(self.items) or "",
            "records": self.answers(),
            "decide": self.decisions(),
        }

    def decisions(self):
        """For the final answers of several people (agree.py): their names,
        and {paper: {item: {settled_by, said}}} with what each had said
        ({column: value}). None for the file of one person."""
        if "settled_by" not in self.records.columns:
            return None
        people = [c[:-len("_annotator")] for c in self.records.columns if c.startswith("person") and c.endswith("_annotator")]
        papers = {}
        for r in self.records.rows:
            papers.setdefault(r["paper_id"], {})[r["item_id"]] = {
                "settled_by": r["settled_by"], "said": [{c: r[f"{who}_{c}"] for c in FILLED if r[f"{who}_{c}"]} for who in people]}
        return {"names": [self.records.rows[0][f"{who}_annotator"] for who in people], "papers": papers}

    def answers(self):
        """{paper: {item: {column: value}}} of what is filled in."""
        out = {}
        for r in self.records.rows:
            filled = {c: r[c] for c in FILLED if r[c]}
            if filled:
                out.setdefault(r["paper_id"], {})[r["item_id"]] = filled
        return out

    def save(self, request):
        """Write one answer: {"paper", "item", "values"}."""
        if not (isinstance(request, dict) and isinstance(request.get("values"), dict)
                and isinstance(request.get("paper"), str) and isinstance(request.get("item"), str)):
            raise NotSaved("not a judgement")
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.lock:
            self.records.save(request["paper"], request["item"], request["values"], self.annotator, now)

    def paper(self, number):
        """(bytes, same as at the start, as far as is known) of the paper with this number."""
        _, path, sha256 = self.papers[number]
        data = path.read_bytes()
        return data, not sha256 or hashlib.sha256(data).hexdigest() == sha256


def handler(annotation, token):
    """The request handler class for this file of records."""
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60

        def log_message(self, *args):
            pass                # the terminal shows the address, not each request

        def address(self):
            """The part of the address after the random one, or None for a
            request that is not from the page: another address of this
            computer (Host), another site (Origin), or without the token."""
            port = self.server.server_address[1]
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            _, _, rest = self.path.partition("/")
            given, slash, rest = rest.partition("/")
            if (self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts})
                    or not slash or not hmac.compare_digest(given.encode(), token.encode())):
                return None
            return rest

        def answer(self, status, body, kind="application/json", headers=()):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            for k, v in [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), *headers]:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def refuse(self, status, text):
            self.close_connection = True
            self.answer(status, {"error": text}, headers=[("Connection", "close")])

        def do_GET(self):
            what = self.address()
            if what in FILES:
                name, kind = FILES[what]
                # with the scripts too: the worker of PDF.js is under the policy of its own file, not of the page
                return self.answer(200, (VIEWER / name).read_bytes(), kind, [("Content-Security-Policy", POLICY)])
            if what == "data":
                with annotation.lock:
                    return self.answer(200, annotation.data())
            number = what[len("paper/"):] if what and what.startswith("paper/") else ""
            if number.isascii() and number.isdigit() and int(number) < len(annotation.papers):
                path = annotation.papers[int(number)][1]
                if path is None:
                    return self.refuse(404, "The file of this paper was not found.")
                try:
                    data, same = annotation.paper(int(number))
                except OSError as e:
                    return self.refuse(404, f"The file cannot be read ({e.strerror}).")
                # XML as text: the browser is not to open it as a page of its own
                kind = "application/pdf" if path.suffix.lower() == ".pdf" else "text/plain; charset=utf-8"
                return self.answer(200, data, kind, [("X-Same-File", "yes" if same else "no")])
            self.refuse(404, "Not found.")

        def do_POST(self):
            what = self.address()
            length = self.headers.get("Content-Length") or ""
            fits = length.isascii() and length.isdigit() and int(length) <= MOST
            # read what comes also when it is refused: a connection closed with something
            # unread is cut off, and the answer can be lost with it
            body = self.rfile.read(int(length)) if fits else b""
            if what != "save" or self.headers.get("Content-Type") != "application/json":
                return self.refuse(404, "Not found.")
            if not fits:
                return self.refuse(413, "Too large.")
            try:
                annotation.save(json.loads(body))
            except NotSaved as e:
                return self.answer(409, {"error": str(e)})
            except ValueError:
                return self.answer(400, {"error": "not a judgement"})
            self.answer(200, {"saved": True})
    return Handler


def make_server(annotation, port=0):
    """(server, its address in the browser)"""
    token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(annotation, token))
    server.daemon_threads = True
    return server, f"http://127.0.0.1:{server.server_address[1]}/{token}/"


def named_papers(names):
    """[(paper id, path)] of files and folders, as batch reads them."""
    if __package__:
        from ..batch import find_papers, paper_ids
    else:
        from batch import find_papers, paper_ids
    found = find_papers(names)
    if not found:
        raise MethodTraceError(f"No PDF or XML files in: {', '.join(names)}")
    ids = paper_ids(found)
    return [(ids[p], p) for p in found]


def drawn_papers(args, items):
    """[(paper id, path)] drawn from a batch run; writes the list."""
    if __package__:
        from ..sampling import draw_sample
    else:
        from sampling import draw_sample
    out = Path(args.records)
    listing = out.with_name(out.stem + "_sample.csv")
    if listing.exists():
        raise MethodTraceError(f"{listing} exists already: give another name.")
    rows, design, warnings = draw_sample(Path(args.from_batch), args.sample, args.seed, args.strata,
                                         args.papers_file, args.id_column)
    gone = [r["paper_id"] for r in rows if not Path(r["file"]).is_file()]
    if gone:
        raise MethodTraceError(f"{len(gone)} of the {len(rows)} papers drawn are not where the batch read them "
                               f"({', '.join(gone[:5])}{' ...' if len(gone) > 5 else ''}). Start in the folder "
                               "in which the batch was started.")
    for line in warnings:
        print("Warning: " + line, file=sys.stderr)
    listing.parent.mkdir(parents=True, exist_ok=True)
    write_sample(listing, rows)
    print(f"{design}\nWrote {listing}: the list of the papers. When all are judged:\n{next_commands(out, args, items)}")
    return [(r["paper_id"], Path(r["file"])) for r in rows]


def start(args):
    """The Annotation of a new file of records."""
    if args.from_batch:
        path = items_for_output(args.items, Path(args.from_batch) / "papers.csv",
                                items_file(DEFAULT_ITEMS))[0]
    else:
        path = items_file(args.items or DEFAULT_ITEMS)
    items, spec = load_items(path)
    eligibility_item(items)             # refuses two of them
    papers = drawn_papers(args, items) if args.from_batch else named_papers(args.papers)
    rows = new_rows(papers, items, args.records, items_label(path), str(spec.get("version", "")))
    return Annotation(RecordsFile(args.records, rows), items, spec, args.annotator, args.folder)


def go_on(args):
    """The Annotation of a file started before, with its items."""
    records = RecordsFile(args.records)
    if not records.rows:
        raise MethodTraceError(f"{args.records} has no rows.")
    used = records.rows[0]
    asked = {r["item_id"]: r["definition"] for r in records.rows}
    items, spec = load_items(items_file(args.items or used["items_file"]), keep=asked)
    want, have = set(asked), {i["id"] for i in items}
    if want != have:
        raise MethodTraceError(
            f"The items of {args.records} are not those of the items file {args.items or used['items_file']} "
            f"(only in the records: {', '.join(sorted(want - have)) or 'none'}; only in the items file: "
            f"{', '.join(sorted(have - want)) or 'none'}). Give the items file it was started with (--items), or "
            "move the records to the new one with methodtrace upgrade-workbook.")
    changed = [i["id"] for i in items if asked[i["id"]] != definition(i)]
    if changed:
        print(f"Warning: the definition of {', '.join(changed)} is not the one the records were started with "
              f"(version {used['items_version']} of the items file, now {spec.get('version') or 'without a version'}). methodtrace "
              "upgrade-workbook makes a new file in which the answers to them are marked.", file=sys.stderr)
    return Annotation(records, items, spec, args.annotator, args.folder)


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace annotate",
        description="Judge papers in the browser, beside the paper, without the tool's results. Each answer is "
                    "written to RECORDS.csv at once; compare reads that file like a workbook.")
    ap.add_argument("records", help="the file of the judgements (.csv). If it exists, go on with it: give "
                                    "no papers then")
    ap.add_argument("papers", nargs="*", help="for a new file: papers (.pdf, .xml, .nxml) or folders with them; "
                                              "or --from-batch and --sample")
    ap.add_argument("--items", help="items file: a YAML file or a bundled name, e.g. items_transparency (default: "
                                    f"{DEFAULT_ITEMS}; with --from-batch the one the batch used; for a file "
                                    "started before, its own)")
    ap.add_argument("--annotator", default="", metavar="NAME", help="who judges: written beside each answer")
    ap.add_argument("--folder", help="look here, by their names, for papers that have moved (by their ids, for records that name no file)")
    ap.add_argument("--html", metavar="PAGE.html",
                    help="write the page to this file instead, for a person without Python. It has the list of "
                         "papers and the items, not the papers and no answers")
    ap.add_argument("--task", metavar="TASK.json",
                    help="write the list of papers and the items to this file instead, for the page on the web "
                         "site of MethodTrace")
    ap.add_argument("--port", type=int, default=0, help="port of the page (default: a free one)")
    ap.add_argument("--no-browser", action="store_true", help="only print the address of the page")
    sampling_options(ap)
    args = ap.parse_args(argv)
    if not args.records.lower().endswith(".csv"):
        ap.error(f"RECORDS must be a .csv file, not {args.records!r}")
    if args.folder and not Path(args.folder).is_dir():
        ap.error(f"--folder: no such folder: {args.folder}")
    if args.html and not args.html.lower().endswith((".html", ".htm")):
        ap.error(f"--html must be an .html file, not {args.html!r}")
    if args.task and not args.task.lower().endswith(".json"):
        ap.error(f"--task must be a .json file, not {args.task!r}")
    if (args.html or args.task) and args.annotator:
        ap.error("--annotator does not go with --html and --task: the person writes their name on the page")
    check_sampling_options(ap, args)
    exists = Path(args.records).exists()
    if exists and (args.papers or args.from_batch):
        ap.error(f"{args.records} exists already and may hold judgements. To go on with it, give no papers; "
                 "to start again, give another name.")
    if not exists and not (args.papers or args.from_batch):
        ap.error(f"{args.records} does not exist: give the papers, or --from-batch RESULTS --sample N")
    annotation = go_on(args) if exists else start(args)
    if args.html or args.task:
        data = task(annotation, Path(args.html or args.task).stem + ".csv")
        for path, text in ((args.html, one_page(data) if args.html else None),
                           (args.task, json.dumps(data, ensure_ascii=False, indent=1))):
            if path:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                Path(path).write_text(text, encoding="utf-8")
        answers = sum(bool(r["reported"]) and r.get("settled_by", "discussion") == "discussion" for r in annotation.records.rows)
        print(f"Wrote {' and '.join(p for p in (args.html, args.task) if p)}: {len(annotation.papers)} papers, {len(annotation.items)} items. The person who "
              "judges needs this file and the papers. The CSV they send back goes to compare in place of "
              f"{args.records}." + (f" The {answers} answers in {args.records} are not in it." if answers else ""))
        return
    missing = [pid for pid, path, _ in annotation.papers if path is None]
    if missing:
        print(f"Warning: the files of {len(missing)} papers were not found ({', '.join(missing[:5])}"
              f"{' ...' if len(missing) > 5 else ''}). Give the folder they are in now with --folder.",
              file=sys.stderr)
    try:
        server, url = make_server(annotation, args.port)
    except OSError as e:
        raise MethodTraceError(f"Port {args.port} cannot be used ({e.strerror}): give another --port.") from None
    print(f"{len(annotation.papers)} papers, {len(annotation.items)} items. The page (only on this computer):\n  "
          f"{url}\nEvery answer is saved in {args.records} at once. Press Ctrl+C here to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    print(f"\nStopped. To go on: methodtrace annotate {args.records}")


if __name__ == "__main__":
    main()
