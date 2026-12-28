"""Draw a random sample of open access papers, year by year, with XML and PDF.

    python corpus/draw_years.py corpus_data/sample --years 2016-2025 --seed 1 \\
        --quota research-article=100 --quota review-article=15 --quota case-report=15 \\
        --exclude OLD_LIST.csv --seen-journals JOURNALS.txt

For each year OpenAlex draws --n works at random (articles and reviews
with a PubMed Central id; `sample` with the seed), order_frame.py puts them
in a fixed random order, and they are looked up in this order in the PMC
bucket on AWS until every quota is full. A paper is taken when
- it is in the bucket and in the PMC open access subset (`is_pmc_openaccess`),
- its XML says that it is in English (`xml:lang`),
- the bucket has the article's PDF,
- its article type (JATS `article-type`) has a quota that is not full.
Papers named in an --exclude file (any text file; every PMC id in it
counts) are left out before.

Only this is looked at, not what the paper says. OUT gets
- candidates.csv: the drawn works in their order;
- log.csv: every paper looked up, with its version, article type and why it
  was left out;
- sample.csv: the papers taken: paper_id (PMC id and version), year,
  article_type, publisher, journal, seen_journal, weight, the sha256 of both files;
- xml/ and pdf/: the files;
- draw.json: the query, the date, the seed, and the counts of each year.

The weight of a paper is the number of papers of the frame it stands for:
the works of its year in OpenAlex x the share of the papers looked up that
could have been taken for its article type / the papers taken.
OpenAlex changes, so the same seed gives another sample later: publish
sample.csv. The papers are not to be committed: keep OUT in corpus_data/.
Standard library only.
"""
import argparse
import csv
import datetime
import hashlib
import html
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_aws  # noqa: E402
import order_frame  # noqa: E402
import sample_openalex  # noqa: E402

FRAME = "has_pmcid:true,type:article|review,publication_year:{year}"
AT_ONCE = 12            # papers looked up at the same time
TAKEN = "taken"
FULL = "quota full"     # could have been taken, but the quota was full
CANDIDATES = ["rank", "openalex_id", "pmcid", "year", "publisher", "journal"]
LOG = ["year", "rank", "pmcid", "version", "article_type", "result"]
SAMPLE = ["paper_id", "year", "article_type", "publisher", "journal", "seen_journal", "weight",
          "xml_sha256", "pdf_sha256"]
PMCID = re.compile(r"PMC\d+")


def parse_years(text):
    """"2016-2025" or "2016,2018" -> [int]."""
    years = []
    for part in text.split(","):
        first, _, last = part.partition("-")
        years += range(int(first), int(last or first) + 1)
    return years


def parse_quotas(texts):
    """["case-report=15"] -> {"case-report": 15}"""
    pairs = [t.rpartition("=") for t in texts]
    return {name: int(n) for name, _, n in pairs}


def candidate(work):
    source = (work.get("primary_location") or {}).get("source") or {}
    return dict(openalex_id=sample_openalex.short_id(work.get("id")),
                pmcid=sample_openalex.pmcid_of(work.get("ids") or {}),
                year=work.get("publication_year"),
                publisher=source.get("host_organization_name") or "",
                journal=source.get("display_name") or "")


def attribute(tag, name):
    found = re.search(rf'\b{name}="([^"]*)"', tag)
    return found.group(1) if found else ""


def look_up(pmcid):
    """What the bucket says of a paper: dict(version, article_type, reason,
    xml, pdf_key, journal, publisher). reason: why it cannot be taken, or ""."""
    out = dict(version="", article_type="", reason="", xml=b"", pdf_key="", journal="", publisher="")
    version, keys = fetch_aws.latest_version(pmcid)
    if not version:
        return dict(out, reason="not in the bucket")
    out["version"] = version
    names = {key.split("/")[-1]: key for key, _ in keys}
    file = lambda end: names.get(f"{version}.{end}", "")  # noqa: E731
    if not file("xml") or not file("json"):
        return dict(out, reason="no XML in the bucket")
    out["xml"] = fetch_aws.get(fetch_aws.url_of(file("xml")))
    out["pdf_key"] = file("pdf")
    meta = json.loads(fetch_aws.get(fetch_aws.url_of(file("json"))))
    return check(out, meta)


def check(out, meta):
    """look_up's answer from the XML, the PDF's key and the JSON of a paper."""
    text = out["xml"].decode("utf-8", "replace")
    tag = re.search(r"<article\b[^>]*>", text)
    tag = tag.group() if tag else ""
    front, end, _ = text.partition("</front>")
    front = front if end else ""        # no front: no journal there, not one named in the text

    def name(pattern):
        found = re.search(pattern, front, re.S)
        return " ".join(html.unescape(re.sub(r"<[^>]+>", "", found.group(1))).split()) if found else ""
    reason = ""
    if str(meta.get("is_pmc_openaccess")).lower() not in ("true", "yes"):
        reason = "not open access"
    elif not attribute(tag, "xml:lang").lower().startswith("en"):
        reason = "not in English"
    elif not out["pdf_key"]:
        reason = "no PDF"
    return dict(out, article_type=attribute(tag, "article-type"), reason=reason,
                journal=name(r"<journal-title>(.*?)</journal-title>"),
                publisher=name(r"<publisher-name>(.*?)</publisher-name>"))


def walk(candidates, quotas, look, at_once=AT_ONCE):
    """[(candidate, answer, result)] of the candidates looked up, in their
    order, up to the one that fills the last quota. look: look_up."""
    out, taken = [], Counter()
    with ThreadPoolExecutor(at_once) as pool:
        for start in range(0, len(candidates), at_once):
            part = candidates[start:start + at_once]
            for row, answer in zip(part, pool.map(lambda r: look(r["pmcid"]), part)):
                kind = answer["article_type"]
                if answer["reason"]:
                    result = answer["reason"]
                elif kind not in quotas:
                    result = "other article type"
                elif taken[kind] == quotas[kind]:
                    result = FULL
                else:
                    taken[kind] += 1
                    result = TAKEN
                out.append((row, answer, result))
                if all(taken[k] == q for k, q in quotas.items()):
                    return out
    return out


def weights(walked, quotas, frame):
    """{article type: papers of the frame that one taken paper stands for}"""
    out = {}
    for kind in quotas:
        results = [r for _, a, r in walked if a["article_type"] == kind and r in (TAKEN, FULL)]
        if TAKEN in results:
            out[kind] = frame * len(results) / len(walked) / results.count(TAKEN)
    return out


def plain(name):
    """A journal's name for comparison: letters and digits, small."""
    return re.sub(r"[\W_]+", "", name.lower())


def write(path, columns, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--years", type=parse_years, required=True)
    ap.add_argument("--seed", required=True, help="random seed; write it down")
    ap.add_argument("--quota", action="append", required=True, metavar="TYPE=N",
                    help="papers of this article type for each year")
    ap.add_argument("--n", type=int, default=600, help="works drawn for each year")
    ap.add_argument("--exclude", type=Path, action="append", default=[])
    ap.add_argument("--seen-journals", type=Path, help="names of journals, one a line")
    a = ap.parse_args(argv)
    if (a.out / "draw.json").exists():
        sys.exit(f"{a.out / 'draw.json'} exists: a sample is drawn once.")
    quotas = parse_quotas(a.quota)
    known = {i for path in a.exclude
             for i in PMCID.findall(path.read_text(encoding="utf-8", errors="replace"))}
    seen = ({plain(line) for line in a.seen_journals.read_text(encoding="utf-8").splitlines()} - {""}
            if a.seen_journals else set())
    for folder in ("xml", "pdf"):
        (a.out / folder).mkdir(parents=True, exist_ok=True)

    candidates, log, sample, info = [], [], [], {}
    for year in a.years:
        query = FRAME.format(year=year)
        frame = sample_openalex.count(query)
        _, works = sample_openalex.sample(query, a.n, a.seed, total=frame)
        drawn = [r for r in map(candidate, works) if r["pmcid"]]
        rows = order_frame.order([r for r in drawn if r["pmcid"] not in known], a.seed)
        walked = walk(rows, quotas, look_up)
        weight = weights(walked, quotas, frame)
        counts = Counter(result for _, _, result in walked)
        info[year] = dict(frame=frame, drawn=len(works), excluded=len(drawn) - len(rows),
                          looked_up=len(walked), results=dict(counts),
                          taken=dict(Counter(x["article_type"] for _, x, r in walked if r == TAKEN)))
        candidates += rows
        for row, answer, result in walked:
            log.append(dict(row, version=answer["version"], article_type=answer["article_type"],
                            result=result))
            if result != TAKEN:
                continue
            pdf = fetch_aws.get(fetch_aws.url_of(answer["pdf_key"]))
            pid = answer["version"]
            (a.out / "xml" / f"{pid}.xml").write_bytes(answer["xml"])
            (a.out / "pdf" / f"{pid}.pdf").write_bytes(pdf)
            journal = answer["journal"] or row["journal"]
            sample.append(dict(
                paper_id=pid, year=year, article_type=answer["article_type"],
                publisher=row["publisher"] or answer["publisher"], journal=journal,
                seen_journal=("yes" if plain(journal) in seen else "no") if seen else "",
                weight=f"{weight[answer['article_type']]:.2f}",
                xml_sha256=hashlib.sha256(answer["xml"]).hexdigest(),
                pdf_sha256=hashlib.sha256(pdf).hexdigest()))
        short = {k: info[year]["taken"].get(k, 0) for k, q in quotas.items()
                 if info[year]["taken"].get(k, 0) < q}
        print(f"{year}: {len(walked)} looked up, {counts[TAKEN]} taken"
              + (f"; too few: {short} (raise --n)" if short else ""), flush=True)
    write(a.out / "candidates.csv", CANDIDATES, candidates)
    write(a.out / "log.csv", LOG, log)
    write(a.out / "sample.csv", SAMPLE, sample)
    (a.out / "draw.json").write_text(json.dumps(dict(
        date=datetime.date.today().isoformat(), seed=a.seed, query=FRAME, n=a.n, quotas=quotas,
        excluded_ids=len(known), years=info), indent=1), encoding="utf-8")
    print(f"{len(sample)} papers: {a.out / 'sample.csv'}")


if __name__ == "__main__":
    main()
