"""Look up the papers of a batch run by their DOI in OpenAlex, and add the
year, journal, ISSN and publisher that a PDF does not give.

    python corpus/add_details.py results/papers.csv --out papers_info.csv
    methodtrace map results/paper_item_table.csv --out map \\
        --reference reference.csv --papers papers_info.csv --by year --cluster issn

The output has every column of the input, and:

- `title`, `year` and `journal` filled where they were empty. A value that
  is there (from an XML file) stays;
- `issn` (the linking ISSN: one for the print and the online edition),
  `publisher`, `openalex_id`;
- `details`: which columns are from OpenAlex, or why there is nothing:
  "no DOI", or "not in OpenAlex". The cells then stay empty: map puts
  these papers in a group "(empty)". Fill them in by hand if you can.

The DOIs are sent to OpenAlex, 50 at a time, and nothing else. A file
OUT.meta.json has the date, since OpenAlex changes. Uses only the Python
standard library, and the environment variables of sample_openalex.py.
"""
import argparse
import csv
import datetime
import json
import re
import sys
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web  # noqa: E402
from sample_openalex import API, build_url, get_json, short_id, without_key  # noqa: E402

AT_ONCE = 50            # OpenAlex takes up to 100 values in one filter; the URL must not be too long
SELECT = "id,doi,title,publication_year,primary_location"
FILLED = ["title", "year", "journal"]
ADDED = ["issn", "publisher", "openalex_id", "details"]


def plain_doi(text):
    """A DOI in lower case and without https://doi.org/ or doi:."""
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (text or "").strip().lower())


def one_work(url):
    """get_json of a single work; {} for one that OpenAlex does not have."""
    try:
        return json.loads(web.get(url))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise SystemExit(f"OpenAlex error {error.code} for {without_key(url)}")
    except web.ERRORS as error:
        raise SystemExit(f"Cannot reach OpenAlex: {web.reason(error)}")


def look_up(dois, fetch=get_json, fetch_one=one_work):
    """{DOI: OpenAlex work} of those found."""
    dois = sorted(set(dois))
    # a comma or a | would end the value in a filter: these one by one
    alone = [d for d in dois if re.search(r"[,|]", d)]
    others = [d for d in dois if d not in alone]
    found = {}
    for k in range(0, len(others), AT_ONCE):
        part = others[k:k + AT_ONCE]
        data = fetch(build_url({"filter": "doi:" + "|".join(part), "per-page": 200, "select": SELECT}))
        for work in data.get("results") or []:
            found.setdefault(plain_doi(work.get("doi")), work)
    for doi in alone:
        work = fetch_one(build_url({"select": SELECT}).replace(
            API + "?", f"{API}/doi:{urllib.parse.quote(doi, safe='/')}?", 1))
        if work.get("id"):
            found[doi] = work
    return {d: found[d] for d in dois if d in found}


def details_of(work):
    """The columns of one OpenAlex work."""
    source = (work.get("primary_location") or {}).get("source") or {}
    return {"title": " ".join((work.get("title") or "").split()),
            "year": str(work.get("publication_year") or ""), "journal": source.get("display_name") or "",
            "issn": source.get("issn_l") or "", "publisher": source.get("host_organization_name") or "",
            "openalex_id": short_id(work.get("id"))}


def add_details(rows, works):
    """The rows with the columns FILLED and ADDED."""
    out = []
    for row in rows:
        doi = plain_doi(row.get("doi"))
        new = dict(row, **{c: row.get(c) or "" for c in FILLED}, **dict.fromkeys(ADDED, ""))
        if doi in works:
            got = details_of(works[doi])
            from_it = [c for c in FILLED + ADDED[:-1] if got[c] and not new[c]]
            new.update({c: got[c] for c in from_it})
            new["details"] = "from OpenAlex: " + ", ".join(from_it)
        else:
            new["details"] = "not in OpenAlex" if doi else "no DOI"
        out.append(new)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0].replace("\n", " "))
    parser.add_argument("papers", type=Path, help="CSV with a column doi, such as the papers.csv of a batch run")
    parser.add_argument("--out", type=Path, required=True, help="the CSV to write (not the input)")
    args = parser.parse_args(argv)
    if args.out.resolve() == args.papers.resolve():
        raise SystemExit("--out must be another file than the input")
    with open(args.papers, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows, columns = list(reader), list(reader.fieldnames or [])
    if "doi" not in columns:
        raise SystemExit(f"{args.papers} has no column doi")
    wrong = [c for c in ADDED if c in columns]
    if wrong:
        raise SystemExit(f"{args.papers} already has the columns {', '.join(wrong)}: give the papers.csv itself")
    works = look_up([d for d in (plain_doi(r["doi"]) for r in rows) if d])
    out = add_details(rows, works)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, columns + [c for c in FILLED if c not in columns] + ADDED, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(out)
    counts = {"papers": len(out), "found": sum(r["openalex_id"] != "" for r in out),
              "not_in_openalex": sum(r["details"] == "not in OpenAlex" for r in out),
              "no_doi": sum(r["details"] == "no DOI" for r in out), "without_year": sum(not r["year"] for r in out)}
    meta = dict(source=API, retrieved_utc=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                **counts)
    args.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"{counts['papers']} papers: {counts['found']} found in OpenAlex, {counts['not_in_openalex']} not there, "
          f"{counts['no_doi']} without a DOI; {counts['without_year']} without a year. Output: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
