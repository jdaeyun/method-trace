"""What a study has to report about its runs, for a supplement:

- map_run.json and batch_run.json: the command's options, the versions
  that read the papers, the SHA-256 of the input files and what the
  command told the person. Files are named without their folder, so that
  the record does not show a user's name. There is no date in it: the
  same input gives the same record. The SHA-256 of each paper is in
  papers.csv.
- paper_flow.csv: how many papers there are at each step, from the table
  to the judged ones, over all and in each stratum. The steps before (a
  search, a selection by hand) are not known here.
"""
import contextlib
import hashlib
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

if __package__:
    from .accuracy import read_csv
    from .version import __version__
else:
    from accuracy import read_csv
    from version import __version__

PACKAGES = ("PyYAML", "pypdfium2", "pypdf")
# they change where the output goes or how long it takes, not what it is
NOT_RECORDED = ("out", "jobs")
FLOW_COLUMNS = ["stratum", "step", "papers", "meaning"]


class _Tee:
    """Standard error that also keeps what is written to it."""
    def __init__(self, stream, kept):
        self.stream, self.kept = stream, kept

    def write(self, text):
        self.kept.append(text)
        return self.stream.write(text)

    def flush(self):
        self.stream.flush()


@contextlib.contextmanager
def tee_errors():
    """The lines written to standard error inside the block, as a list
    that is filled at its end. They are shown as usual."""
    lines, kept = [], []
    with contextlib.redirect_stderr(_Tee(sys.stderr, kept)):
        yield lines
    lines += [x for x in "".join(kept).splitlines() if x.strip()]


def _version_of(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return ""


def _plain(value, folders):
    """An option without the folders of the files in it."""
    if isinstance(value, (list, tuple)):
        return [_plain(v, folders) for v in value]
    if isinstance(value, Path):
        return value.name
    if isinstance(value, str):
        for folder in folders:
            value = value.replace(folder, "")
    return value


def write_record(out, command, options, files=(), messages=(), more=None):
    """Write OUT/COMMAND_run.json. options: {name: value} of the command;
    files: the names of those that are input files."""
    paths = {k: Path(options[k]) for k in files if options.get(k)}
    folders = sorted({str(p)[:-len(p.name)] for p in paths.values() if len(str(p)) > len(p.name) + 1}
                     | {f"{Path(out)}{s}" for s in "/\\"}, key=len, reverse=True)
    given = {k: paths[k].name if k in paths else _plain(v, folders) for k, v in options.items()
             if k not in NOT_RECORDED and v is not None and v is not False and v != []}
    record = dict(command=f"methodtrace {command}", tool_version=__version__, options=given,
                  files={k: dict(name=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                         for k, p in paths.items() if p.is_file()},
                  python=platform.python_version(), packages={p: _version_of(p) for p in PACKAGES},
                  **(more or {}), messages=[_plain(m, folders) for m in messages])
    (Path(out) / f"{command}_run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                                   encoding="utf-8")


def paper_flow(ids, answered, judged, reference, reference_path, run_papers, strata=None, among=None):
    """The rows of paper_flow.csv. ids: the papers of the table; answered
    and judged: {column: papers with a value of the tool / of a person};
    reference: {paper: row} of the judged papers in the table;
    run_papers: the papers.csv of the batch run, for same_as (it need not
    be there); strata: {paper: stratum}; among: as in
    make_map.eligibility."""
    read = set().union(*answered.values())
    same = ({r["paper_id"] for r in read_csv(run_papers) if r.get("same_as")} if run_papers.is_file() else set())
    parts = [("all", ids)]
    if strata:
        found = {}
        for p in ids:
            found.setdefault(strata[p], []).append(p)
        parts += sorted(found.items(), key=lambda x: str(x[0]))
    rows = []
    for name, pids in parts:
        def step(what, papers, meaning, name=name):
            rows.append(dict(stratum=name, step=what, papers=len(papers), meaning=meaning))
        used = [p for p in pids if p in read]
        step("papers", pids, "papers in the table")
        step("not_read", [p for p in pids if p not in read], "no answer for any item: could not be read. In no estimate")
        step("read", used, "with an answer")
        if run_papers.is_file():
            step("there_twice", [p for p in used if p in same],
                 "of those read: seem to be the same paper as another one (same_as in papers.csv); counted as papers "
                 "of their own")
        if among and among["screened"]:
            step("kept", [p for p in used if among["tool"][p]], f"of those read: kept by the screening ({among['column']} = 1)")
            step("left_out", [p for p in used if not among["tool"][p]], "of those read: left out by it. Judged papers "
                 "among them count too")
        if not reference_path:
            continue
        mine = [p for p in used if p in reference]
        step("judged", mine, "of those read: in the reference")
        step("not_judged", [p for p in used if p not in reference], "of those read: the tool's answer only")
        if among:
            said = {p: reference[p].get(among["column"]) for p in mine}
            step("judged_eligible", [p for p in mine if said[p] == "1"], "of those judged")
            step("judged_not_eligible", [p for p in mine if said[p] == "0"], "of those judged")
            step("judged_eligibility_unclear", [p for p in mine if said[p] not in ("0", "1")],
                 "of those judged: no yes / no; counted as not judged")
            mine = [p for p in mine if said[p] == "1"]
        whole = [p for p in mine if all(p in judged[c] for c in judged)]
        of = "of the eligible ones judged" if among else "of those judged"
        step("judged_every_item", whole, f"{of}: with a value for every item")
        step("judged_not_every_item", [p for p in mine if p not in whole],
             f"{of}: without a value (unclear, n/a or empty) for one or more; there they count as not judged")
    if reference_path:
        n = len(read_csv(reference_path))
        rows.append(dict(stratum="all", step="reference_not_in_table", papers=n - len(reference),
                         meaning="papers of the reference that are not in the table: not used"))
        rows.append(dict(stratum="all", step="reference_not_read", papers=sum(p not in read for p in reference),
                         meaning="papers of the reference that the tool could not read: not used"))
    return rows
