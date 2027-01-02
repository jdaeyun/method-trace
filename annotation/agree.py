"""How far people who judged the same papers agree, and the file in which they
settle the rest.

Usage:
    python annotation/agree.py AB CD [EF ...] [--out AGREEMENT.csv]
        [--final FINAL.csv [--folder PAPERS]] [--items ITEMS.yaml]

AB, CD ... are the files of two or more people: CSV files of `methodtrace
annotate` or filled workbooks, with the answers from before they have talked.
They may hold different papers: the numbers are of those that two or more
judged.

--out writes, for each item (and for tool items also strict: yes only with
use_basis stated) and each two of the people, over the papers in which both
said yes or no: how often they gave the same answer, Cohen's kappa,
Krippendorff's alpha, and the agreement on "yes" and on "no" by themselves,
each with a 95% interval (docs/statistics.md). With three or more people a
row "all" comes first, with alpha over all of them; not everybody has to
judge every paper. An item that asks for a number (kind: number in the items
file) has a second row, number, over the papers in which both gave one: how
often it was the same, and alpha for numbers. An answer "unclear" or "n/a" is counted apart. An item is not
asked in a paper that a person judged not eligible (eligibility: true in
the items file).

--final starts the file of the final answers: a CSV like that of `methodtrace
annotate`, with the answers of each person beside the final one (columns
person1_..., person2_...). An answer is final when all who judged the paper
gave it; nothing is decided by majority. A paper that only one person judged
is taken over. The rest is empty: `methodtrace annotate FINAL.csv` shows it, with
the answers and the paper. `compare` takes FINAL.csv in place of a
workbook. The files of the people are not changed.
"""
import argparse
import csv
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.agree
    from ..errors import MethodTraceError, reported
    from ..judge import NUMBER, STRICT, modes
    from ..paths import items_file, items_label
    from ..ppi import Z, exact
    from .annotate import DEFAULT_ITEMS, file_sha256, load_items, named_papers
    from .compare import read_records
    from .records import (CHOICES, CSV_COLUMNS, FILLED, NotSaved, RecordsFile, decision_columns, definition,
                          eligibility_item, seen_from, tidy_numbers, tidy_value)
else:                           # python annotation/agree.py
    sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
    from errors import MethodTraceError, reported  # noqa: E402
    from judge import NUMBER, STRICT, modes  # noqa: E402
    from paths import items_file, items_label  # noqa: E402
    from ppi import Z, exact  # noqa: E402
    from annotate import DEFAULT_ITEMS, file_sha256, load_items, named_papers  # noqa: E402
    from compare import read_records  # noqa: E402
    from records import (CHOICES, CSV_COLUMNS, FILLED, NotSaved, RecordsFile, decision_columns,  # noqa: E402
                         definition, eligibility_item, seen_from, tidy_numbers, tidy_value)

MEASURES = ["agreement", "kappa", "alpha", "agreement_yes", "agreement_no"]
COLUMNS = (["item_id", "mode", "people", "judged", "unclear_or_na", "papers", "both_yes", "first_only", "second_only", "both_no"]
           + [m + part for m in MEASURES for part in ("", "_ci_low", "_ci_high")])
PLACE = ("tool_names", "page", "section", "evidence_note")      # where and what the evidence is
ALL = "all"


# ---------- the numbers ----------

def kappa(a, b, c, d):
    """(Cohen's kappa, low, high) of the counts both yes, first only,
    second only, both no; None when both gave the same one answer to every
    paper, where it is not defined.

    The interval is the large-sample one (Fleiss, Cohen and Everitt 1969)
    after 1/2 is added to each count. Without that it is far too narrow
    for rare items and for near-perfect agreement."""
    def of(cells):
        n = sum(cells)
        p = [x / n for x in cells]
        first, second, differ = p[0] + p[1], p[0] + p[2], p[1] + p[2]
        chance = first * (1 - second) + second * (1 - first)    # to differ by chance
        if chance == 0:
            return None
        ratio = differ / chance
        # how kappa = 1 - ratio changes with each share
        by_first, by_second = ratio * (1 - 2 * second) / chance, ratio * (1 - 2 * first) / chance
        slope = [by_first + by_second, by_first - 1 / chance, by_second - 1 / chance, 0.0]
        mean = sum(s * x for s, x in zip(slope, p))
        var = sum(s * s * x for s, x in zip(slope, p)) - mean * mean
        return 1 - ratio, math.sqrt(max(var, 0.0) / n)
    plain = of([a, b, c, d]) if a + b + c + d else None
    if plain is None:
        return None
    return around(plain[0], *of([x + 0.5 for x in (a, b, c, d)]))


def alpha(papers):
    """(Krippendorff's alpha, low, high) of yes / no answers: papers =
    {(answers, yes among them): number of papers}, those with one answer do not
    count. None when all answers are the same.

    1 - D M / (2 Y N) with the sums over the papers of the answers (M),
    the yes (Y), the no (N) and d = 2 y (m - y) / (m - 1), times (M - 1) /
    M for small samples. The interval takes the papers as the sample and
    the people as given, after two papers are added that all people
    judged: 1/2 with yes only, 1/2 with no only, 1 with half of each. For
    two people these are the counts added for kappa."""
    papers = {(m, y): count for (m, y), count in papers.items() if m > 1}

    def of(cells):
        def total(value):
            return sum(count * value(m, y) for (m, y), count in cells.items())
        answers, yes, differ = total(lambda m, y: m), total(lambda m, y: y), total(lambda m, y: 2 * y * (m - y) / (m - 1))
        no = answers - yes
        if not yes or not no:
            return None
        ratio = differ * answers / (2 * yes * no)
        # what each paper adds to ratio, as a share of it (0 when differ is 0)
        var = total(lambda m, y: ((2 * y * (m - y) / (m - 1)) * answers / (2 * yes * no)
                                  + ratio * (m / answers - y / yes - (m - y) / no)) ** 2)
        return ratio, math.sqrt(var), answers
    plain = of(papers)
    if plain is None:
        return None
    most = max(m for m, _ in papers)
    more = Counter(papers)
    more.update({(most, most): 0.5, (most, most / 2): 1, (most, 0): 0.5})
    ratio, se, _ = of(more)
    return around(1 - plain[0] * (plain[2] - 1) / plain[2], 1 - ratio, se)


def around(value, centre, se):
    """(value, low, high) with the interval around centre, which value is in."""
    return value, max(-1.0, min(value, centre - Z * se)), min(1.0, max(value, centre + Z * se))


def specific(same, differ):
    """(share, low, high) of the agreement on one answer: 2 x same / (2 x
    same + differ); None when nobody gave it. It rises with same / (same +
    differ), so that share's interval gives its own."""
    n = same + differ
    if not n:
        return None
    return tuple(2 * x / (1 + x) for x in (same / n, *exact(same, n)))


def pair_row(answers):
    """The numbers of two people. answers: [(reported, reported)] with
    True, False or None (unclear, n/a), a pair for each paper."""
    known = [x for x in answers if None not in x]
    count = Counter(known)
    a, b, c, d = (count[x] for x in ((True, True), (True, False), (False, True), (False, False)))
    n = len(known)
    return dict(judged=len(answers), unclear_or_na=len(answers) - n, papers=n, both_yes=a, first_only=b, second_only=c, both_no=d,
                agreement=((a + d) / n, *exact(a + d, n)) if n else None, kappa=kappa(a, b, c, d),
                alpha=alpha({(2, 2): a, (2, 1): b + c, (2, 0): d}),
                agreement_yes=specific(a, b + c), agreement_no=specific(d, b + c))


def all_row(answers):
    """The numbers of all people: answers = [the answers to one paper], as
    in pair_row, those of two or more people. The agreement is that of all
    pairs of answers to the same paper; it has no interval, since these pairs are not
    independent."""
    papers = Counter()
    for given in answers:
        known = [x for x in given if x is not None]
        if len(known) > 1:
            papers[len(known), sum(known)] += 1
    yes = sum(c * y * (y - 1) // 2 for (m, y), c in papers.items())
    no = sum(c * (m - y) * (m - y - 1) // 2 for (m, y), c in papers.items())
    differ = sum(c * y * (m - y) for (m, y), c in papers.items())
    every = yes + no + differ
    return dict(judged=len(answers), unclear_or_na=sum(None in g for g in answers), papers=sum(papers.values()),
                agreement=((yes + no) / every,) if every else None, alpha=alpha(papers),
                agreement_yes=(2 * yes / (2 * yes + differ),) if yes + differ else None,
                agreement_no=(2 * no / (2 * no + differ),) if no + differ else None)


def number_alpha(papers):
    """Krippendorff's alpha for numbers (interval data) of [[the numbers
    given for one paper]], those with one number do not count. None when all
    numbers are the same.

    1 - (N - 1) / N x sum of m S / (m - 1) / S_all, where S is the sum of the
    squared distances from the mean, in a paper with m numbers and over all N
    numbers. Without an interval: one large slip of the pen decides it, and
    then no simple interval holds."""
    papers = [p for p in papers if len(p) > 1]

    def spread(numbers):
        middle = math.fsum(numbers) / len(numbers)
        return math.fsum((x - middle) ** 2 for x in numbers)
    every = [x for p in papers for x in p]
    if len(set(every)) < 2:
        return None
    within = math.fsum(len(p) * spread(p) / (len(p) - 1) for p in papers)
    return 1 - (len(every) - 1) / len(every) * within / spread(every)


def number_row(papers, two):
    """The numbers of an item that asks for a number, over the papers in
    which two or more people gave one: how often it was the same, and alpha. two:
    these are the answers of two people."""
    papers = [p for p in papers if len(p) > 1]
    pairs = [x == y for p in papers for x, y in combinations(p, 2)]
    same = sum(pairs)
    return dict(papers=len(papers), alpha=(number_alpha(papers),) if number_alpha(papers) is not None else None,
                agreement=(same / len(pairs), *(exact(same, len(pairs)) if two else ())) if pairs else None)


def agreement_rows(items, names, papers):
    """The rows of --out. papers: [[answers of each person]], answers =
    {item id: record} (empty: the person did not judge the paper)."""
    rows = []

    def add(item, mode, found):
        for people, got in found:
            row = dict(item_id=item["id"], mode=mode, people=people)
            for name, value in got.items():
                if name in MEASURES:
                    row.update({name + part: f"{v:.4f}" for part, v in zip(("", "_ci_low", "_ci_high"), value or ())})
                else:
                    row[name] = value
            rows.append(row)
    twos = [(f"{names[j]}, {names[k]}", j, k) for j, k in combinations(range(len(names)), 2)]
    for item in items:
        for mode in modes(item):
            def said(record):
                if record["reported"] not in ("yes", "no"):
                    return None
                return record["reported"] == "yes" and (mode != STRICT or record["use_basis"] == "stated")
            given = [[said(p[item["id"]]) if item["id"] in p else "" for p in paper] for paper in papers]
            found = []
            if len(names) > 2:
                several = [[x for x in g if x != ""] for g in given]
                found.append((ALL, all_row([g for g in several if len(g) > 1])))
            found += [(people, pair_row([(g[j], g[k]) for g in given if g[j] != "" and g[k] != ""])) for people, j, k in twos]
            add(item, mode, found)
        if item.get("kind") == NUMBER:
            given = [[float(p[item["id"]]["value"]) if p.get(item["id"], {}).get("value") else None for p in paper] for paper in papers]
            found = [(ALL, number_row([[x for x in g if x is not None] for g in given], False))] if len(names) > 2 else []
            found += [(people, number_row([[g[j], g[k]] for g in given if None not in (g[j], g[k])], True)) for people, j, k in twos]
            add(item, NUMBER, found)
    return rows


# ---------- the files of the people ----------

class Judge:
    """The file of one person: name, and records {paper id: {item id:
    record}} with a text for each column a person fills in."""

    def __init__(self, path, warnings):
        said = []
        records = read_records(path, said)
        if any("settled_by" in r for r in records.values()):
            raise MethodTraceError(f"{path} holds final answers, not those of one person.")
        self.path, self.records, self.definitions = Path(path), {}, {}
        for (paper, item), rec in records.items():
            for c in FILLED:
                try:
                    rec[c] = tidy_value(c, "" if rec.get(c) is None else str(rec[c]))
                except NotSaved as e:
                    said.append(f"{paper} {item}: {e} (treated as empty)")
                    rec[c] = ""
            self.records.setdefault(paper, {})[item] = rec
            if rec.get("definition"):
                self.definitions[item] = rec["definition"]
        warnings += [f"{self.path.name}: {line}" for line in said]
        if not self.records:
            raise MethodTraceError(f"{path} has no rows.")
        self.items_file = next(iter(records.values())).get("items_file") or ""
        names = sorted({r["annotator"] for r in records.values() if r.get("annotator") and r["reported"]})
        self.name = " / ".join(names) or self.path.stem

    def answers(self, paper, eligible=None):
        """{item id: record} of what this person answered of the paper. Of one judged not eligible
        only that answer counts."""
        given = {i: r for i, r in self.records.get(paper, {}).items() if r["reported"]}
        if eligible in given and given[eligible]["reported"] == "no":
            return {eligible: given[eligible]}
        return given


def load(paths, items_path, warnings):
    """([Judge], items, their file, its version)"""
    judges = [Judge(p, warnings) for p in paths]
    names = Counter(j.name for j in judges)
    for judge in judges:                    # the same name twice, or none
        if names[judge.name] > 1:
            judge.name = judge.path.stem
    seen = Counter()
    for judge in judges:
        seen[judge.name] += 1
        if seen[judge.name] > 1:
            judge.name += f" ({seen[judge.name]})"
    asked = [{i for r in j.records.values() for i in r} for j in judges]
    path = items_file(items_path or next((j.items_file for j in judges if j.items_file), DEFAULT_ITEMS))
    items, spec = load_items(path, keep=set().union(*asked))
    sets = asked + [{i["id"] for i in items}]
    odd = set().union(*sets) - set.intersection(*sets)
    if odd:
        raise MethodTraceError(f"The files and the items file {path} do not have the same items ({', '.join(sorted(odd))}). Give "
                               "the items file they were started with (--items), or bring them to one items file with methodtrace "
                               "upgrade-workbook.")
    for judge in judges:
        warnings += [f"{judge.path.name}: {line}" for line in tidy_numbers(
            {(p, i): r for p, rows in judge.records.items() for i, r in rows.items()}, items)]
    other = sorted(i for i in asked[0] if len({j.definitions[i] for j in judges if i in j.definitions}) > 1)
    if other:
        warnings.append(f"the people were given different definitions of {', '.join(other)}: they did not answer the same question")
    return judges, items, path, str(spec.get("version", ""))


def read_differently(judges, papers):
    """Warnings for papers of which the people read different files."""
    out = []
    for p in papers:
        read = {next(iter(j.records[p].values())).get("file_sha256") for j in judges if p in j.records} - {None, ""}
        if len(read) > 1:
            out.append(f"{p}: the people were given different files of this paper")
    return out


# ---------- the final answers ----------

def settle(given, asked=True):
    """(settled_by, the record that becomes final or None) of an item.
    given: the record of each person who judged the paper (None: no
    answer to this item); asked: not all of them say that it is not eligible."""
    if not asked and not any(given):
        return "one person" if len(given) == 1 else "agreement", None
    first = given[0]
    if len(given) == 1 and first:
        return "one person", first
    if not all(given) or first["reported"] == "unclear" or any(x[c] != first[c] for x in given for c in (*CHOICES, "value")):
        return "discussion", None
    return "agreement", next((x for x in given if any(x[c] for c in PLACE)), first)


def find_papers(judges, folder):
    """{paper id: path} of the papers where they can be found: beside the
    file of the judgements as it says, or in folder by paper id or name."""
    inside = named_papers([folder]) if folder else []
    by_id, by_name = dict(inside), {Path(p).name: p for _, p in inside}
    found = {}
    for judge in judges:
        for paper, rows in judge.records.items():
            file = next(iter(rows.values())).get("file") or ""
            places = [judge.path.parent / file if file else None, by_id.get(paper), by_name.get(Path(file).name)]
            path = next((p for p in places if p and Path(p).is_file()), None)
            if path and paper not in found:
                found[paper] = path
    return found


def final_rows(judges, items, items_path, version, out, folder=None):
    """The rows of --final: the papers at least one person judged, in the
    order of the first file, then those only in the next ones."""
    eligible, found = eligibility_item(items), find_papers(judges, folder)
    rows = []
    for paper in dict.fromkeys(p for j in judges for p in j.records):
        answers = [j.answers(paper, eligible) for j in judges]
        if not any(answers):
            continue
        about = [next(iter(j.records[paper].values())) for j in judges if paper in j.records]
        def first(column):
            return next((a[column] for a in about if a.get(column)), "")
        path = found.get(paper)
        same = dict(paper_id=paper, file=seen_from(Path(out).parent, path) if path else first("file"),
                    file_sha256=first("file_sha256") or (file_sha256(path) if path else ""),
                    items_file=items_label(items_path), items_version=version,
                    **{f"person{n}_annotator": j.name for n, j in enumerate(judges, 1)})
        judging = [k for k, a in enumerate(answers) if a]
        asked = not all(answers[k].get(eligible, {}).get("reported") == "no" for k in judging)
        for item in items:
            i = item["id"]
            settled, final = settle([answers[k].get(i) for k in judging], asked)
            row = dict(same, item_id=i, label=item["label"], status=item.get("status", ""), settled_by=settled,
                       definition=next((j.definitions[i] for j in judges if i in j.definitions), definition(item)))
            who = [k for k in judging if i in answers[k]]
            for k in who:
                row.update({f"person{k + 1}_{c}": answers[k][i][c] for c in FILLED})
            if final:
                row.update({c: final[c] for c in FILLED}, annotator=" + ".join(judges[k].name for k in who),
                           saved_at=max(str(answers[k][i].get("saved_at") or "") for k in who))
            rows.append(row)
    return rows


def to_settle(rows, eligible=None):
    """{paper id: number of answers to settle}. While it is open whether a paper is eligible, only
    that one counts."""
    out, unsure = {}, {r["paper_id"] for r in rows if r["item_id"] == eligible and r["settled_by"] == "discussion"}
    for r in rows:
        if r["settled_by"] == "discussion" and (r["paper_id"] not in unsure or r["item_id"] == eligible):
            out[r["paper_id"]] = out.get(r["paper_id"], 0) + 1
    return out


def table(rows, several):
    """The numbers in short, as text. For which number two people gave there is alpha, no kappa."""
    beyond = "alpha" if several else "kappa"
    numbers = any(r["mode"] == NUMBER for r in rows)
    def share(row, name):
        if not row.get(name):
            return "-"
        ends = [row.get(name + part) for part in ("_ci_low", "_ci_high")]
        return f"{float(row[name]):.2f}" + (f" ({float(ends[0]):.2f} to {float(ends[1]):.2f})" if all(ends) else "")
    shown = {"agreement": "agreement", beyond: beyond + (" (number: alpha)" if numbers and not several else ""),
             "agreement_yes": "on yes", "agreement_no": "on no"}
    lines = [["item", "papers", *shown.values()]]
    lines += [[r["item_id"] + (f" ({r['mode']})" if r["mode"] in (STRICT, NUMBER) else ""), str(r["papers"])] + [
        share(r, "alpha" if n == "kappa" and r["mode"] == NUMBER else n) for n in shown]
              for r in rows if not several or r["people"] == ALL]
    wide = [max(len(x[k]) for x in lines) for k in range(len(lines[0]))]
    return "\n".join("  ".join(v.ljust(w) for v, w in zip(x, wide)).rstrip() for x in lines)


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace agree",
        description="How far people who judged the same papers agree (yes or no, per item), and a file in which they settle the rest.")
    ap.add_argument("files", nargs="+", metavar="FILE",
                    help="the files of two or more people: the CSV of methodtrace annotate, or a workbook")
    ap.add_argument("--out", metavar="AGREEMENT.csv", help="write the numbers of each item, with all counts, to this CSV")
    ap.add_argument("--final", metavar="FINAL.csv",
                    help="start the file of the final answers: what all agree on is filled in, the rest is for "
                         "methodtrace annotate FINAL.csv")
    ap.add_argument("--folder", help="with --final: the folder with the papers, if they are not where the files say")
    ap.add_argument("--items", help="items file: a YAML file or a bundled name, e.g. items_transparency (default: the one the files were started with, "
                                    f"else {DEFAULT_ITEMS})")
    args = ap.parse_args(argv)
    if len({Path(f).resolve() for f in args.files}) < len(args.files):
        ap.error("the same file twice")
    if len(args.files) < 2:
        ap.error("give the files of two or more people")
    if args.folder and not args.final:
        ap.error("--folder goes with --final")
    if args.folder and not Path(args.folder).is_dir():
        ap.error(f"--folder: no such folder: {args.folder}")
    if args.final and not args.final.lower().endswith(".csv"):
        ap.error(f"--final must be a .csv file, not {args.final!r}")
    if args.final and Path(args.final).exists():
        ap.error(f"{args.final} exists already and may hold final answers: give another name")
    warnings = []
    judges, items, path, version = load(args.files, args.items, warnings)
    eligible, names = eligibility_item(items), [j.name for j in judges]
    given = {p: [j.answers(p, eligible) for j in judges] for p in dict.fromkeys(p for j in judges for p in j.records)}
    several = [p for p, g in given.items() if sum(map(bool, g)) > 1]
    if not several:
        raise MethodTraceError("No paper was judged by two people.")
    warnings += read_differently(judges, several)
    rows = agreement_rows(items, names, [given[p] for p in several])
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, restval="")
            w.writeheader()
            w.writerows(rows)
    for line in warnings:
        print("Warning: " + line, file=sys.stderr)
    judged = ", ".join(f"{n} {sum(bool(g[k]) for g in given.values())}" for k, n in enumerate(names))
    print(f"Papers judged: {judged}; by two or more: {len(several)}.\n\n" + table(rows, len(names) > 2))
    if len(names) > 2 and not args.out:
        print("\nThe numbers of each two of them: --out AGREEMENT.csv")
    if args.final:
        final = final_rows(judges, items, path, version, args.final, args.folder)
        RecordsFile(args.final, final, CSV_COLUMNS + decision_columns(len(judges)))
        left = to_settle(final, eligible)
        print(f"\nWrote {args.final}: {len({r['paper_id'] for r in final})} papers. " + (
            f"To settle: {sum(left.values())} answers in {len(left)} papers. Next:\n"
            f"  methodtrace annotate {args.final} --annotator \"{' + '.join(names)}\"\n"
            if left else "Nothing is left to settle. ") + f"Then give {args.final} to compare in place of a workbook.")


if __name__ == "__main__":
    main()
