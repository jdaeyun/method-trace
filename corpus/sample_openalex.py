"""Draw a random sample of papers that cite one work, from OpenAlex.

Default: papers that cite Thomas & Harden (2008). The sample is drawn by
OpenAlex with a fixed seed, so the same command gives the same sample as
long as OpenAlex's data do not change. OpenAlex does change, so the script
also saves the list itself and a small file with the query, the date and
the total count. Report these in the paper.

Citing a paper is not the same as using its method. The output has empty
columns `include` and `exclude_reason` for screening by hand.

Usage:
    python corpus/sample_openalex.py --n 20 --seed 1 --pmc-only \
        --out corpus_data/sample_tuning2.csv

Uses only the Python standard library. Optional environment variables:
OPENALEX_API_KEY (sent as api_key) and OPENALEX_MAILTO (sent as mailto).
"""
import argparse
import csv
import datetime
import http.client
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.openalex.org/works"
THOMAS_HARDEN_DOI = "10.1186/1471-2288-8-45"
PER_PAGE = 200          # OpenAlex maximum
MAX_SAMPLE = 10000      # OpenAlex maximum for `sample`
SELECT = ("id,doi,ids,title,publication_year,type,language,"
          "primary_location,open_access,abstract_inverted_index")
COLUMNS = ["rank", "openalex_id", "doi", "pmid", "pmcid", "year", "type",
           "language", "journal", "title", "is_oa", "oa_pdf_url",
           "pmc_url", "europepmc_xml_url", "abstract", "include",
           "exclude_reason", "notes"]


def get_json(url, tries=4):
    """GET a URL and parse JSON. Retries network errors and 429/5xx."""
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MethodTrace"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                body = error.read().decode("utf-8", "replace")[:300]
                raise SystemExit(f"OpenAlex error {error.code}: {body}")
        except (OSError, http.client.HTTPException) as error:
            # no connection, or a connection lost while reading the answer
            if attempt == tries - 1:
                raise SystemExit(f"Cannot reach OpenAlex: {getattr(error, 'reason', None) or error}")
        time.sleep(2 ** attempt)


def build_url(params):
    extra = {"api_key": os.environ.get("OPENALEX_API_KEY"),
             "mailto": os.environ.get("OPENALEX_MAILTO")}
    params = dict(params, **{k: v for k, v in extra.items() if v})
    return API + "?" + urllib.parse.urlencode(params, safe=":,")


def work_id(doi, fetch=get_json):
    """OpenAlex id (W...) of the work with this DOI."""
    doi = doi.lower().removeprefix("https://doi.org/")
    url = build_url({"select": "id,display_name"}).replace(
        API + "?", f"{API}/doi:{urllib.parse.quote(doi, safe='/')}?", 1)
    data = fetch(url)
    return short_id(data["id"]), data.get("display_name", "")


def without_key(url):
    """The URL without the api_key and mailto parameters (for the record)."""
    base, _, rest = url.partition("?")
    query, _, note = rest.partition(" ")
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(query, keep_blank_values=True)
            if k not in ("api_key", "mailto")]
    out = base + ("?" + urllib.parse.urlencode(kept, safe=":,") if kept else "")
    return out + (" " + note if note else "")


def short_id(url):
    return (url or "").rstrip("/").rsplit("/", 1)[-1]


def pmcid_of(ids):
    """'https://www.ncbi.nlm.nih.gov/pmc/articles/9730209' -> 'PMC9730209'."""
    raw = short_id((ids or {}).get("pmcid"))
    if not raw:
        return ""
    return raw if raw.upper().startswith("PMC") else "PMC" + raw


def abstract_text(index):
    """Rebuild an abstract from OpenAlex's inverted index {word: [positions]}."""
    if not index:
        return ""
    words = {}
    for word, positions in index.items():
        for position in positions:
            words[position] = word
    return " ".join(words[p] for p in sorted(words))


def row_of(rank, work):
    ids = work.get("ids") or {}
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    oa = work.get("open_access") or {}
    pmcid = pmcid_of(ids)
    return {
        "rank": rank,
        "openalex_id": short_id(work.get("id")),
        "doi": (work.get("doi") or "").removeprefix("https://doi.org/"),
        "pmid": short_id(ids.get("pmid")),
        "pmcid": pmcid,
        "year": work.get("publication_year") or "",
        "type": work.get("type") or "",
        "language": work.get("language") or "",
        "journal": source.get("display_name") or "",
        "title": " ".join((work.get("title") or "").split()),
        "is_oa": oa.get("is_oa", ""),
        "oa_pdf_url": location.get("pdf_url") or "",
        "pmc_url": f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/" if pmcid else "",
        "europepmc_xml_url": (f"https://www.ebi.ac.uk/europepmc/webservices/rest/"
                              f"{pmcid}/fullTextXML") if pmcid else "",
        "abstract": abstract_text(work.get("abstract_inverted_index")),
        "include": "", "exclude_reason": "", "notes": "",
    }


def unique_works(works):
    seen, out = set(), []
    for work in works:
        if work.get("id") not in seen:
            seen.add(work.get("id"))
            out.append(work)
    return out


def all_works(filters, fetch=get_json):
    """Every work matching the filters (cursor paging)."""
    works, cursor = [], "*"
    while cursor:
        data = fetch(build_url({"filter": filters, "per-page": PER_PAGE,
                                "cursor": cursor, "select": SELECT}))
        works.extend(data.get("results") or [])
        cursor = data.get("meta", {}).get("next_cursor") if data.get("results") else None
    return unique_works(works)


def sample(filters, n, seed, fetch=get_json, total=None):
    """Return (query URL, list of n works in random order).

    If n is at least the number of matching works (total), all of them are
    taken and put in a random order with the seed (Python's random module).
    Otherwise OpenAlex draws the sample (`sample` and `seed`). Its pages can
    repeat a work, so a few more than n are drawn and the first n
    different works are kept. With `sample`, OpenAlex's meta count is the
    sample size, not the number of matching works: use count() for that."""
    if not 1 <= n <= MAX_SAMPLE:
        raise SystemExit(f"--n must be between 1 and {MAX_SAMPLE}")
    if total is not None and n >= total:
        works = sorted(all_works(filters, fetch), key=lambda w: w.get("id") or "")
        random.Random(str(seed)).shuffle(works)
        return build_url({"filter": filters, "select": SELECT}) + " (all, shuffled)", works
    size = min(MAX_SAMPLE, n + max(5, n // 20))
    if total is not None:
        size = min(size, total)
    works, page, first_url = [], 1, None
    while len(unique_works(works)) < n:
        url = build_url({"filter": filters, "sample": size, "seed": seed,
                         "per-page": min(PER_PAGE, size), "page": page,
                         "select": SELECT})
        first_url = first_url or url
        results = fetch(url).get("results") or []
        if not results:
            break
        works.extend(results)
        page += 1
    return first_url, unique_works(works)[:n]


def count(filters, fetch=get_json):
    data = fetch(build_url({"filter": filters, "per-page": 1, "select": "id"}))
    return data.get("meta", {}).get("count")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--doi", default=THOMAS_HARDEN_DOI,
                        help="DOI of the cited work (default: Thomas & Harden 2008)")
    parser.add_argument("--n", type=int, required=True, help="sample size")
    parser.add_argument("--seed", required=True, help="random seed; write it down")
    parser.add_argument("--pmc-only", action="store_true",
                        help="only papers with a PubMed Central id (XML available)")
    parser.add_argument("--filter", default="",
                        help="more OpenAlex filters, e.g. publication_year:2010-2025")
    parser.add_argument("--exclude", type=Path, action="append", default=[],
                        help="CSV of an earlier sample: its papers are left out "
                             "(can be given more than once)")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    cited, title = work_id(args.doi)
    filters = ",".join(f for f in [f"cites:{cited}",
                                   "has_pmcid:true" if args.pmc_only else "",
                                   args.filter] if f)
    all_citing = count(f"cites:{cited}")
    total = count(filters)

    excluded = set()
    for path in args.exclude:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            excluded |= {r["openalex_id"] for r in csv.DictReader(handle)}
    # Draw extra so that papers from earlier samples can be dropped.
    url, works = sample(filters, min(args.n + len(excluded), MAX_SAMPLE),
                        args.seed, total=total)
    works = [w for w in works if short_id(w.get("id")) not in excluded][:args.n]
    if len(works) < args.n:
        print(f"Warning: only {len(works)} papers (asked for {args.n}).", file=sys.stderr)
    rows = [row_of(i, w) for i, w in enumerate(works, 1)]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    meta = {
        "cited_work": {"doi": args.doi, "openalex_id": cited, "title": title},
        "filter": filters, "seed": args.seed, "n_requested": args.n,
        "n_written": len(rows), "count_matching_filter": total,
        "count_all_citing": all_citing,
        "excluded_from": [str(p) for p in args.exclude],
        "query_url": without_key(url),
        "retrieved_utc": datetime.datetime.now(datetime.timezone.utc)
                                          .strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    meta_path = args.out.with_suffix(".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Cited work: {title} ({cited})")
    print(f"Citing papers: {all_citing}; matching the filter: {total}")
    print(f"Wrote {len(rows)} papers to {args.out} "
          f"({sum(1 for r in rows if r['pmcid'])} with a PMC id)")
    print(f"Query and date: {meta_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
