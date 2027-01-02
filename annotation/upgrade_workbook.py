"""Move a filled workbook, or a CSV of `methodtrace annotate`, to the
current items file.

Usage:
    python annotation/upgrade_workbook.py OLD.xlsx NEW.xlsx [--drop] [--items ITEMS.yaml]
    python annotation/upgrade_workbook.py OLD.csv NEW.csv [--drop] [--items ITEMS.yaml]

Makes a new file (same papers) from the current items file and copies
everything you filled in: the Papers sheet and, for each paper and item,
the yellow cells of the Records sheet, or the same columns of the CSV.
New items get empty rows to fill.
If an item's definition (label, reported_if or not_if) changed since the
old file was made, and the old row was filled in, the comment says
so: check those rows again. The old file is not changed.

If an item was renamed, the items file lists its old id under renamed_from:
its filled rows are moved to the new id, and the comment asks you to
check them. If an item was removed, its filled rows cannot be copied:
they are listed, and nothing is written unless you add --drop
(after you have moved the judgements by hand, or decided to drop them).
OLD and NEW must be different files of the same kind. A CSV needs no openpyxl.
"""
import argparse
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.upgrade_workbook
    from ..paths import items_file, items_label
    from .records import DEFINITION, RECORD_COLUMNS, RecordsFile, definition, seen_from
else:                           # python annotation/upgrade_workbook.py
    sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
    from paths import items_file, items_label  # noqa: E402
    from records import DEFINITION, RECORD_COLUMNS, RecordsFile, definition, seen_from  # noqa: E402

TO_FILL = [name for name, _, fill in RECORD_COLUMNS if fill]


def sheet_rows(ws):
    header = [c.value for c in ws[1]]
    return [dict(zip(header, row)) for row in ws.iter_rows(min_row=2, values_only=True)]


class DroppedRows(Exception):
    """Filled rows whose item is no longer in the items file."""


def is_filled(rec):
    return any(rec.get(n) not in (None, "") for n in TO_FILL)


def plan(spec, old_rows, same, drop):
    """What becomes of these rows (dicts with paper_id and item_id) with
    the items file spec. same(item): whether an item of the old file has
    the old definition still. Returns (the new items, {(paper, item): old
    row}, ids of changed items, ids of new items, dropped rows)."""
    old_ids = {r["item_id"] for r in old_rows}
    # a retired item is kept only if the old file has it
    items = [i for i in spec["items"] if i.get("status") != "retired" or i["id"] in old_ids]
    changed = [i["id"] for i in items if i["id"] in old_ids and not same(i)]
    # old id -> new id, for renamed items
    moved = {old_id: i["id"] for i in items for old_id in i.get("renamed_from") or []}
    added = [i["id"] for i in items
             if i["id"] not in old_ids and not set(i.get("renamed_from") or []) & old_ids]
    kept_ids = {i["id"] for i in items} | set(moved)
    dropped = [(r["paper_id"], r["item_id"]) for r in old_rows
               if r["item_id"] not in kept_ids and is_filled(r)]
    if dropped and not drop:
        raise DroppedRows(dropped)
    records = {(r["paper_id"], r["item_id"]): r for r in old_rows}
    # a renamed item: its filled old row moves to the new id (an empty old
    # row, e.g. of another old id of the same item, does not block it); if
    # the new id or two old ones are filled, one stays and the comment names the rest
    for (paper, item_id), rec in list(records.items()):
        target = (paper, moved.get(item_id))
        if item_id not in moved or not is_filled(rec):
            continue
        there = records.get(target)
        if there is None or not is_filled(there):
            records[target] = dict(rec, moved_from=item_id)
        else:
            there["not_moved"] = there.get("not_moved", []) + [item_id]
    return items, records, changed, added, dropped


def comment_of(rec, changed, version):
    """The comment of a copied row: what to check, then the old comment."""
    items = f"items {version}" if version else "new items file"
    if rec.get("not_moved") and not rec.get("moved_from"):
        note = f"Also filled: {', '.join(rec['not_moved'])}, not copied ({items}): please check this row."
    elif rec.get("moved_from"):
        also = f" (also filled: {', '.join(rec['not_moved'])}, not copied)" if rec.get("not_moved") else ""
        note = (f"Moved from {rec['moved_from']}{also} ({items}): the definition "
                f"changed, please check this row.")
    elif changed:
        note = f"Definition changed ({items}): please check this row."
    else:
        return rec.get("comment")
    return f"{note} {rec['comment']}" if rec.get("comment") else note


def check_names(old_path, new_path, ending):
    if not str(new_path).lower().endswith(ending):
        raise ValueError(f"NEW must be {'a' if ending == '.csv' else 'an'} {ending} file, not {str(new_path)!r}")
    if Path(old_path).resolve() == Path(new_path).resolve():
        raise ValueError("OLD and NEW are the same file: give NEW another name.")


def upgrade_csv(old_path, new_path, items_path=HERE / "items_transparency.yaml", drop=False):
    """The same as upgrade for a CSV of `methodtrace annotate`. NEW must
    not exist."""
    check_names(old_path, new_path, ".csv")
    old = RecordsFile(old_path).rows
    if "settled_by" in old[0]:
        raise ValueError(f"{old_path} holds final answers (methodtrace agree). Move the file of each person and run "
                         "agree again.")
    spec = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))
    asked = {r["item_id"]: r["definition"] for r in old}
    items, records, changed, added, dropped = plan(
        spec, old, lambda item: asked[item["id"]] == definition(item), drop)
    version, rows, copied = str(spec.get("version", "")), [], 0
    here = Path(new_path).resolve().parent
    papers = {}
    for r in old:
        papers.setdefault(r["paper_id"], r)
    for paper, first in papers.items():
        # the file of the paper as seen from the folder of NEW
        file = first["file"]
        if file and here != Path(old_path).resolve().parent:
            file = seen_from(here, Path(old_path).parent / file)
        for item in items:
            row = dict(paper_id=paper, item_id=item["id"], label=item["label"], status=item.get("status", ""),
                       file=file, file_sha256=first["file_sha256"], items_file=items_label(items_path),
                       items_version=version, definition=definition(item))
            rec = records.get((paper, item["id"]))
            if rec and is_filled(rec):
                row.update({n: rec[n] for n in TO_FILL + ["annotator", "saved_at"]},
                           comment=comment_of(rec, item["id"] in changed, version))
                copied += 1
            rows.append(row)
    RecordsFile(new_path, rows)
    return copied, changed, added, dropped


def upgrade(old_path, new_path, items_path=HERE / "items_transparency.yaml", drop=False):
    """Return (number of rows copied, ids of changed items, ids of new items,
    dropped rows as (paper id, item id)). Raises DroppedRows if filled rows
    would be lost and drop is False."""
    check_names(old_path, new_path, ".xlsx")
    from openpyxl import load_workbook          # not needed for a CSV
    if __package__:
        from .make_workbook import make_workbook
    else:
        from make_workbook import make_workbook
    old = load_workbook(old_path, data_only=True)
    papers = [r for r in sheet_rows(old["Papers"]) if r.get("paper_id")]
    old_items = {r["id"]: r for r in sheet_rows(old["Items"]) if r.get("id")}
    spec = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))
    version = spec.get("version", "")
    old_rows = [r for r in sheet_rows(old["Records"]) if r.get("paper_id")]
    def same(item):
        then = old_items.get(item["id"], {})
        return all((then.get(f) or "") == (item.get(f) or "") for f in (*DEFINITION, "kind"))
    items, records, changed, added, dropped = plan(spec, old_rows, same, drop)

    make_workbook(new_path, [p["paper_id"] for p in papers],
                  items_path=items_path, notes={p["paper_id"]: p.get("notes") for p in papers
                                                if p.get("notes")},
                  include_retired={i["id"] for i in items if i.get("status") == "retired"})
    new = load_workbook(new_path)

    # Papers sheet
    wp = new["Papers"]
    by_paper = {p["paper_id"]: p for p in papers}
    for r in range(2, wp.max_row + 1):
        p = by_paper.get(wp.cell(row=r, column=1).value, {})
        for c, field in enumerate(["annotator", "date_done", "notes"], 2):
            if p.get(field) is not None:
                wp.cell(row=r, column=c, value=p[field])

    # Records sheet: copy the cells the annotator fills in
    wr = new["Records"]
    # the new workbook's own columns (some columns belong to some items only)
    new_names = [c.value for c in wr[1]]
    to_fill = [(col, name) for col, name in enumerate(new_names, 1) if name in TO_FILL]
    comment_col = new_names.index("comment") + 1
    copied = 0
    for r in range(2, wr.max_row + 1):
        key = (wr.cell(row=r, column=1).value, wr.cell(row=r, column=2).value)
        rec = records.get(key)
        if not rec:
            continue
        filled = False
        for col, name in to_fill:
            if rec.get(name) not in (None, ""):
                wr.cell(row=r, column=col, value=rec[name])
                filled = True
        if filled:
            copied += 1
            comment = comment_of(rec, key[1] in changed, version)
            if comment:
                wr.cell(row=r, column=comment_col, value=comment)
    new.save(new_path)
    return copied, changed, added, dropped


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace upgrade-workbook",
        description="Move a filled workbook, or a CSV of methodtrace annotate, to the current "
                    "items file (the old file is not changed).")
    ap.add_argument("old", help="the filled workbook (.xlsx) or CSV (.csv)")
    ap.add_argument("new", help="the new file to write (another one of the same kind)")
    ap.add_argument("--drop", action="store_true",
                    help="drop filled rows of items that are no longer in the items file")
    ap.add_argument("--items", help="items file: a YAML file or a bundled name, e.g. items_transparency "
                                    "(default: items_transparency; for a CSV, the one it was started with)")
    args = ap.parse_args(argv)
    try:
        table = args.old.lower().endswith(".csv")
        if table and not args.items:
            args.items = next((r["items_file"] for r in RecordsFile(args.old).rows), None)
        args.items = items_file(args.items or "items_transparency")
        copied, changed, added, dropped = (upgrade_csv if table else upgrade)(
            args.old, args.new, items_path=args.items, drop=args.drop)
    except ValueError as e:
        sys.exit(str(e))
    except DroppedRows as e:
        rows = ", ".join(f"{p}/{i}" for p, i in e.args[0])
        sys.exit(f"These filled rows belong to items that are no longer in {Path(args.items).name}: "
                 f"{rows}. Nothing was written. Move them by hand, or run again "
                 f"with --drop.")
    if dropped:
        print(f"Dropped {len(dropped)} filled rows of removed items.")
    print(f"Copied {copied} filled rows. Definitions changed: {', '.join(changed) or 'none'}. "
          f"New items to fill: {', '.join(added) or 'none'}.")


if __name__ == "__main__":
    main()
