"""Move a filled workbook to the current items file.

Usage:
    python annotation/upgrade_workbook.py OLD.xlsx NEW.xlsx [--drop] [--items ITEMS.yaml]

Makes a new workbook (same papers) from the current items file and copies
everything you filled in: the Papers sheet and, for each paper and item,
the yellow cells of the Records sheet. New items get empty rows to fill.
If an item's definition (label, reported_if or not_if) changed since the
old workbook was made, and the old row was filled in, the comment cell says
so: check those rows again. The old workbook is not changed.

If an item was renamed, the items file lists its old id under renamed_from:
its filled rows are moved to the new id, and the comment cell asks you to
check them. If an item was removed, its filled rows cannot be copied:
they are listed, and nothing is written unless you add --drop
(after you have moved the judgements by hand, or decided to drop them).
OLD and NEW must be different files.
"""
import argparse
import sys
from pathlib import Path

from openpyxl import load_workbook

if __package__:                 # installed: methodtrace.annotation.upgrade_workbook
    from .make_workbook import HERE, RECORD_COLUMNS, items_file, make_workbook
else:                           # python annotation/upgrade_workbook.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from make_workbook import HERE, RECORD_COLUMNS, items_file, make_workbook  # noqa: E402

import yaml  # noqa: E402

DEFINITION = ("label", "reported_if", "not_if")


def sheet_rows(ws):
    header = [c.value for c in ws[1]]
    return [dict(zip(header, row)) for row in ws.iter_rows(min_row=2, values_only=True)]


class DroppedRows(Exception):
    """Filled rows whose item is no longer in the items file."""


def upgrade(old_path, new_path, items_path=HERE / "items_transparency.yaml", drop=False):
    """Return (number of rows copied, ids of changed items, ids of new items,
    dropped rows as (paper id, item id)). Raises DroppedRows if filled rows
    would be lost and drop is False."""
    if not str(new_path).lower().endswith(".xlsx"):
        raise ValueError(f"NEW must be an .xlsx file, not {str(new_path)!r}")
    if Path(old_path).resolve() == Path(new_path).resolve():
        raise ValueError("OLD and NEW are the same file: give NEW another name.")
    old = load_workbook(old_path, data_only=True)
    papers = [r for r in sheet_rows(old["Papers"]) if r.get("paper_id")]
    old_items = {r["id"]: r for r in sheet_rows(old["Items"]) if r.get("id")}
    new_items = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))["items"]
    # a retired item is kept only if the old workbook has it
    keep_retired = {i["id"] for i in new_items
                    if i.get("status") == "retired" and i["id"] in old_items}
    new_items = [i for i in new_items if i.get("status") != "retired" or i["id"] in keep_retired]
    changed = [i["id"] for i in new_items if i["id"] in old_items and any(
        (old_items[i["id"]].get(f) or "") != (i.get(f) or "") for f in DEFINITION)]
    added = [i["id"] for i in new_items if i["id"] not in old_items]
    to_fill_names = [name for name, _, fill in RECORD_COLUMNS if fill]
    # old id -> new id, for renamed items
    moved = {old_id: i["id"] for i in new_items for old_id in i.get("renamed_from") or []}
    renamed = {i["id"] for i in new_items if set(i.get("renamed_from") or []) & set(old_items)}
    added = [i for i in added if i not in renamed]
    kept_ids = {i["id"] for i in new_items} | set(moved)
    dropped = [(r["paper_id"], r["item_id"]) for r in sheet_rows(old["Records"])
               if r.get("paper_id") and r.get("item_id") not in kept_ids
               and any(r.get(n) not in (None, "") for n in to_fill_names)]
    if dropped and not drop:
        raise DroppedRows(dropped)

    make_workbook(new_path, [p["paper_id"] for p in papers],
                  items_path=items_path, notes={p["paper_id"]: p.get("notes") for p in papers
                                                if p.get("notes")},
                  include_retired=keep_retired)
    new = load_workbook(new_path)
    version = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))["version"]

    # Papers sheet
    wp = new["Papers"]
    by_paper = {p["paper_id"]: p for p in papers}
    for r in range(2, wp.max_row + 1):
        p = by_paper.get(wp.cell(row=r, column=1).value, {})
        for c, field in enumerate(["annotator", "date_done", "notes"], 2):
            if p.get(field) is not None:
                wp.cell(row=r, column=c, value=p[field])

    # Records sheet: copy the cells the annotator fills in
    old_records = {(r["paper_id"], r["item_id"]): r for r in sheet_rows(old["Records"])
                   if r.get("paper_id")}
    def is_filled(rec):
        return any(rec.get(n) not in (None, "") for n in to_fill_names)
    # a renamed item: its filled old row moves to the new id (an empty old
    # row, e.g. of another old id of the same item, does not block it); if
    # two old ids are filled, the first moves and the comment names the rest
    for (paper, item_id), rec in list(old_records.items()):
        target = (paper, moved.get(item_id))
        if item_id not in moved or not is_filled(rec):
            continue
        there = old_records.get(target)
        if there is None or not is_filled(there):
            old_records[target] = dict(rec, moved_from=item_id)
        elif there.get("moved_from"):
            there["moved_from"] += f" (also filled: {item_id}, not copied)"
    wr = new["Records"]
    # the new workbook's own columns (some columns belong to some items only)
    new_names = [c.value for c in wr[1]]
    to_fill = [(col, name) for col, name in enumerate(new_names, 1) if name in to_fill_names]
    comment_col = new_names.index("comment") + 1
    copied = 0
    for r in range(2, wr.max_row + 1):
        key = (wr.cell(row=r, column=1).value, wr.cell(row=r, column=2).value)
        rec = old_records.get(key)
        if not rec:
            continue
        filled = False
        for col, name in to_fill:
            if rec.get(name) not in (None, ""):
                wr.cell(row=r, column=col, value=rec[name])
                filled = True
        if filled:
            copied += 1
            if rec.get("moved_from"):
                note = (f"Moved from {rec['moved_from']} (items {version}): the definition "
                        f"changed, please check this row.")
                old_comment = rec.get("comment")
                wr.cell(row=r, column=comment_col,
                        value=f"{note} {old_comment}" if old_comment else note)
            elif key[1] in changed:
                note = f"Definition changed (items {version}): please check this row."
                old_comment = rec.get("comment")
                wr.cell(row=r, column=comment_col,
                        value=f"{note} {old_comment}" if old_comment else note)
    new.save(new_path)
    return copied, changed, added, dropped


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace upgrade-workbook",
        description="Move a filled workbook to the current items file (the old workbook "
                    "is not changed).")
    ap.add_argument("old", help="the filled workbook (.xlsx)")
    ap.add_argument("new", help="the new workbook to write (.xlsx, another file)")
    ap.add_argument("--drop", action="store_true",
                    help="drop filled rows of items that are no longer in the items file")
    ap.add_argument("--items", default=HERE / "items_transparency.yaml",
                    help="items file: a YAML file or a bundled name, e.g. items_ts "
                         "(default: %(default)s)")
    args = ap.parse_args(argv)
    args.items = items_file(args.items)
    if not Path(args.items).is_file():
        sys.exit(f"Items file not found: {args.items}.")
    try:
        copied, changed, added, dropped = upgrade(args.old, args.new, items_path=args.items,
                                                  drop=args.drop)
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
