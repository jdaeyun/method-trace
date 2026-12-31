"""Draw the papers a person will judge, at random from a batch run
(`methodtrace workbook OUT.xlsx --from-batch RESULTS --sample N`).

PPI++ and DSL (map --reference) hold only when the judged papers are a
random sample of the mapped ones. Drawn here:

- from the papers the batch could read: a row of paper_item_table.csv
  with a 1 or 0. The others are in no estimate either;
- without strata, N papers, each with the same probability; with strata
  (a column such as year), N papers from each stratum, or all of them
  when it has fewer. N in each, not in total: a stratum needs
  MIN_LABELLED judged papers, whatever its size, and map --strata weights
  the strata by their size;
- in a random order fixed by the seed: the papers of a stratum are sorted
  by id, then shuffled with a generator seeded by "SEED-STRATUM". The
  sample is the first N. With strata the workbook takes the first paper
  of each stratum, then the second of each, and so on. So a larger N
  with the same seed starts with the same papers, and the papers judged
  so far, in the order of the workbook, are a random sample too.

The strata come from the papers file, never from the tool's items: the
list of the sample would then show the person what the tool found.
"""
import random
import sys
from pathlib import Path

if __package__:                 # installed: methodtrace.sampling
    from .about import same_note
    from .errors import MethodTraceError
    from .accuracy import read_csv
    from .make_map import _no_repeated_ids, _sort_key, add_length_groups, strata_of
    from .ppi import MIN_LABELLED
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from about import same_note  # noqa: E402
    from errors import MethodTraceError  # noqa: E402
    from accuracy import read_csv  # noqa: E402
    from make_map import (_no_repeated_ids, _sort_key, add_length_groups,  # noqa: E402
                          strata_of)
    from ppi import MIN_LABELLED  # noqa: E402

SAMPLE_COLUMNS = ["order", "paper_id", "file", "stratum", "stratum_papers", "stratum_sample",
                  "sample_prob"]


def draw(strata, n, seed):
    """strata: {paper id: stratum}. Returns [(paper id, stratum)], n from
    each stratum (all of a smaller one), in the order to judge them."""
    groups = {}
    for pid in sorted(strata):
        groups.setdefault(strata[pid], []).append(pid)
    chosen = []
    for k, stratum in enumerate(sorted(groups, key=_sort_key)):
        pids = groups[stratum]
        random.Random(f"{seed}-{stratum}").shuffle(pids)
        chosen += [(rank, k, pid, stratum) for rank, pid in enumerate(pids[:n])]
    return [(pid, stratum) for _, _, pid, stratum in sorted(chosen)]


def draw_sample(results, n, seed, strata_column=None, papers_path=None, id_column="paper_id"):
    """The sample of a batch run (its output folder). papers_path: the CSV
    with the strata column (default: the run's papers.csv). Returns
    (rows with SAMPLE_COLUMNS, the design in words, warnings)."""
    results = Path(results)
    table_path = results / "paper_item_table.csv"
    if not table_path.is_file():
        raise MethodTraceError(f"{table_path} not found: give --from-batch the output folder "
                               "of a batch run")
    if n < 1:
        raise MethodTraceError(f"--sample must be at least 1 (got {n})")
    table = read_csv(table_path)
    _no_repeated_ids([r.get("paper_id") for r in table], table_path, "paper_id")
    read = [r for r in table if any(v in ("0", "1") for c, v in r.items() if c != "paper_id")]
    if not read:
        raise MethodTraceError(f"{table_path}: no paper the batch could read")
    run_papers = results / "papers.csv"
    run_rows = read_csv(run_papers) if run_papers.is_file() else []
    files = {r["paper_id"]: r.get("file", "") for r in run_rows}
    there = {r["paper_id"] for r in read}
    note = same_note([r for r in run_rows if r["paper_id"] in there])
    warnings = [note] if note else []
    strata = {r["paper_id"]: "all" for r in read}
    if strata_column:
        path = papers_path or run_papers
        rows = read_csv(path) if papers_path else run_rows
        if not rows or id_column not in rows[0]:
            raise MethodTraceError(f"{path}: no papers, or no column {id_column!r} "
                                   "(use --id-column)")
        _no_repeated_ids([r[id_column] for r in rows], path, id_column)
        meta = {r[id_column]: r for r in rows}
        add_length_groups(meta)
        if strata_column not in rows[0]:
            hint = (" (an item of the tool cannot be used: the list of the sample would show "
                    "what the tool found)" if strata_column in table[0] else
                    "" if papers_path else "; give the CSV that has it with --papers")
            raise MethodTraceError(f"--strata {strata_column}: not a column of {path}{hint}")
        missing = sum(r["paper_id"] not in meta for r in read)
        if missing:
            warnings.append(f"{missing} of {len(read)} papers read are not in {path}: they are "
                            f"the stratum \"(empty)\"")
        strata = strata_of(read, meta, strata_column)
    elif n > len(read):
        raise MethodTraceError(f"--sample {n}: the batch read only {len(read)} papers")
    size = {}
    for s in strata.values():
        size[s] = size.get(s, 0) + 1
    chosen = draw(strata, n, seed)
    rows = [{"order": k, "paper_id": pid, "file": files.get(pid, ""),
             "stratum": s if strata_column else "", "stratum_papers": size[s],
             "stratum_sample": min(n, size[s]), "sample_prob": f"{min(n, size[s]) / size[s]:.6g}"}
            for k, (pid, s) in enumerate(chosen, 1)]
    design = f"A random sample of {len(rows)} of the {len(read)} papers the batch could read"
    if strata_column:
        design += (f": {n} from each value of the column {strata_column} ({len(size)} values; "
                   "all papers of a value with fewer)")
    design += f". Seed {seed}."
    if len(table) > len(read):
        design += f" {len(table) - len(read)} papers the batch could not read are left out."
    small = [s for s in sorted(size, key=_sort_key) if min(n, size[s]) < MIN_LABELLED]
    if small:
        where = (f" from {len(small)} of {len(size)} strata ({', '.join(map(str, small[:5]))}"
                 f"{' ...' if len(small) > 5 else ''})" if strata_column else "")
        fix = ("With --strata, map then gives no PPI rate over all papers: raise --sample, or "
               "join small groups in the column (for example years to periods)."
               if strata_column else "map gives no PPI rate from so few: raise --sample.")
        warnings.append(f"fewer than {MIN_LABELLED} papers{where}. {fix}")
    return rows, design, warnings
