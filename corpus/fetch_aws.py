"""Download all files of PMC articles from the PMC Article Datasets on AWS.

NCBI keeps an official copy of the PMC open access subset and author
manuscripts in the open S3 bucket `pmc-oa-opendata` (no account needed).
Each article version has a folder `PMCxxxx.N/` with the JATS XML, the PDF,
a plain text version, a JSON file (license, is_pmc_openaccess, ...) and the
media: figures (images) and supplementary files.

    python corpus/fetch_aws.py IDS.txt OUT_DIR [--only xml,json]

IDS.txt has one PMC id per line (e.g. PMC3628879). For each id the latest
version is taken; files go to OUT_DIR/PMCxxxx/ (one folder per article,
the version is written to OUT_DIR/fetch_log.csv). Files already there are
not downloaded again. Standard library only.

The files are papers: keep OUT_DIR in corpus_data/ (Git ignores it).
"""
import argparse
import csv
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BUCKET = "https://pmc-oa-opendata.s3.amazonaws.com"
NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


def get(url, tries=4):
    for n in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except (OSError, TimeoutError) as e:
            if n == tries - 1:
                raise
            time.sleep(2 ** n)


def list_keys(prefix):
    """All keys under prefix (S3 ListObjectsV2, with paging)."""
    keys, token = [], None
    while True:
        query = {"list-type": "2", "prefix": prefix}
        if token:
            query["continuation-token"] = token
        root = ET.fromstring(get(f"{BUCKET}/?{urllib.parse.urlencode(query)}"))
        for c in root.iter(f"{NS}Contents"):
            keys.append((c.find(f"{NS}Key").text, int(c.find(f"{NS}Size").text)))
        if root.findtext(f"{NS}IsTruncated") != "true":
            return keys
        token = root.findtext(f"{NS}NextContinuationToken")


def latest_version(pmcid):
    """(version folder, [(key, size)]) of the latest version, or (None, [])."""
    keys = [k for k in list_keys(pmcid + ".") if re.match(rf"{re.escape(pmcid)}\.\d+/", k[0])]
    if not keys:
        return None, []
    versions = sorted({k[0].split("/")[0] for k in keys}, key=lambda v: int(v.split(".")[1]))
    v = versions[-1]
    return v, [k for k in keys if k[0].startswith(v + "/")]


PMCID = re.compile(r"PMC\d+", re.I)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids")
    ap.add_argument("out")
    ap.add_argument("--only", help="comma-separated extensions to fetch (e.g. xml,json)")
    a = ap.parse_args(argv)
    only = {e.strip().lower().lstrip(".") for e in a.only.split(",")} if a.only else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ids = [x.strip() for x in Path(a.ids).read_text(encoding="utf-8-sig").split() if x.strip()]
    log = []
    for pmcid in ids:
        # only a PMC id names a folder: anything else ("../x", "a/b") could
        # write outside OUT
        if not PMCID.fullmatch(pmcid):
            log.append(dict(pmcid=pmcid, version="", files=0, bytes=0, status="bad_id"))
            print(pmcid, "skipped (not a PMC id)")
            continue
        pmcid = pmcid.upper()
        version, keys = latest_version(pmcid)
        if not version:
            log.append(dict(pmcid=pmcid, version="", files=0, bytes=0, status="not_in_bucket"))
            print(pmcid, "not in bucket")
            continue
        folder = out / pmcid
        folder.mkdir(exist_ok=True)
        n = size = 0
        for key, length in keys:
            name = key.split("/", 1)[1]
            if not name or name.endswith("/"):
                continue        # a folder key, not a file
            if only and Path(name).suffix.lower().lstrip(".") not in only:
                continue
            target = folder / name
            # a key name with ".." or an absolute part would write outside
            # the article's folder, and "." would write over the folder
            # itself: skip it
            if (not target.resolve().is_relative_to(folder.resolve())
                    or target.resolve() == folder.resolve()):
                print(pmcid, "skipped (path outside its folder):", name)
                continue
            if not (target.exists() and target.stat().st_size == length):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(get(f"{BUCKET}/{urllib.parse.quote(key)}"))
            n += 1
            size += length
        log.append(dict(pmcid=pmcid, version=version, files=n, bytes=size, status="ok"))
        print(pmcid, version, n, "files")
    with open(out / "fetch_log.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["pmcid", "version", "files", "bytes", "status"])
        w.writeheader()
        w.writerows(log)


if __name__ == "__main__":
    sys.exit(main())
