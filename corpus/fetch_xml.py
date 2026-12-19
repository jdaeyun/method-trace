"""Download full-text JATS XML from Europe PMC for the papers in a sample CSV.

Usage:
    python corpus/fetch_xml.py corpus_data/sample.csv corpus_data/xml/

Reads the `pmcid` column of a CSV made by sample_openalex.py and saves
PMCxxxx.xml in the folder. Files already there are not downloaded again.

Europe PMC gives full-text XML only for the open access subset of PubMed
Central. So the script first asks Europe PMC's search (50 ids per
request) which papers are open access, and downloads only those. Europe
PMC is slow (often 10-40 seconds per paper).

Writes `fetch_log.csv` in the folder: one row per paper with the result
(saved, exists, not_open_access, not_found, not_available, no_pmcid, bad_pmcid,
error). Report how many papers could not be read.

Uses only the Python standard library. Keep the folder out of Git: the
files are copies of papers.
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/{}/fullTextXML"
SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
BATCH = 50
PMCID = re.compile(r"PMC\d+", re.I)


def get_json(url, tries=4):
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MethodTrace"})
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == tries - 1:
                raise SystemExit(f"Europe PMC search failed: {error}")
        time.sleep(2 ** attempt)


def open_access(pmcids, fetch=get_json):
    """{pmcid: True/False} for the ids Europe PMC knows; unknown ids are left out."""
    known = {}
    for start in range(0, len(pmcids), BATCH):
        batch = pmcids[start:start + BATCH]
        query = " OR ".join(f"PMCID:{p}" for p in batch)
        data = fetch(SEARCH + urllib.parse.urlencode(
            {"query": query, "resultType": "lite", "format": "json",
             "pageSize": 1000}))
        for result in data.get("resultList", {}).get("result", []):
            if result.get("pmcid"):
                known[result["pmcid"].upper()] = result.get("isOpenAccess") == "Y"
    return known


def download(url, tries=4):
    """Return (status, bytes or None)."""
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MethodTrace"})
            with urllib.request.urlopen(request, timeout=120) as response:
                return "saved", response.read()
        except urllib.error.HTTPError as error:
            # Europe PMC answers 404 (sometimes 500) when it has no full
            # text. Ask once more before saying so: a 404 can be passing.
            if error.code in (404, 500) and attempt >= 1:
                return "not_available", None
            if error.code not in (404, 429, 500, 502, 503, 504):
                return f"error {error.code}", None
        except urllib.error.URLError as error:
            if attempt == tries - 1:
                return f"error {error.reason}", None
        except (TimeoutError, ConnectionError) as error:
            if attempt == tries - 1:
                return f"error {type(error).__name__}", None
        time.sleep(2 ** attempt)
    return "error", None


def is_article_xml(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return False
    return root.tag.rsplit("}", 1)[-1] == "article"


def fetch_all(rows, folder, fetch=download, search=get_json, pause=0.2):
    folder.mkdir(parents=True, exist_ok=True)
    wanted = [(r.get("pmcid") or "").strip().upper() for r in rows]
    missing = [p for p in wanted if PMCID.fullmatch(p) and not (folder / f"{p}.xml").exists()]
    oa = open_access(missing, fetch=search) if missing else {}
    log = []
    for row in rows:
        # one spelling (upper case) for the file name and the lookup, so
        # "pmc123" finds PMC123.xml on a case-sensitive file system
        pmcid = (row.get("pmcid") or "").strip().upper()
        entry = {"openalex_id": row.get("openalex_id", ""), "pmcid": pmcid, "file": ""}
        if not pmcid:
            entry["status"] = "no_pmcid"
        elif not PMCID.fullmatch(pmcid):
            # only a PMC id names a file: anything else could leave the folder
            entry["status"] = "bad_pmcid"
        else:
            path = folder / f"{pmcid}.xml"
            if path.exists():
                entry.update(status="exists", file=path.name)
            elif pmcid.upper() not in oa:
                entry["status"] = "not_found"
            elif not oa[pmcid.upper()]:
                entry["status"] = "not_open_access"
            else:
                status, data = fetch(URL.format(urllib.parse.quote(pmcid)))
                if data is not None and not is_article_xml(data):
                    status, data = "not_available", None
                if data is not None:
                    path.write_bytes(data)
                    entry["file"] = path.name
                entry["status"] = status
                time.sleep(pause)
        log.append(entry)
        print(f"{pmcid or row.get('openalex_id', '?')}: {entry['status']}")
    return log


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sample", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    with open(args.sample, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    log = fetch_all(rows, args.folder)
    with open(args.folder / "fetch_log.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["openalex_id", "pmcid", "status", "file"])
        writer.writeheader()
        writer.writerows(log)
    counts = {}
    for entry in log:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    print(", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
