"""Figures of rates and means with their 95% intervals, as SVG
(src/make_map.py, src/map_numbers.py): own SVG, no plotting library;
standard library only.

- forest_svg: one row per item, the interval lying down. For the rates
  of all papers, and for the differences between groups.
- panels_svg: one small chart per item, the groups (years, periods ...)
  side by side in each. For --by.

Every estimate stands next to that of the judged papers alone, when both
are given: a filled dot (the estimate to report) and a hollow one. An
estimate that is not given stays empty, with the reason in the tooltip.
"""
import html
import math
import re

if __package__:
    from .map_svg import MUTED, SURFACE, TEXT
else:
    from map_svg import MUTED, SURFACE, TEXT

BLUE, GREY, GRID, AXIS = "#2370cd", "#767676", "#e6e6e6", "#9a9a9a"
# more groups than this do not fit side by side: no figure
MAX_GROUPS = 40
CHAR = 6.2              # px of a character at 11 px, on average


def ticks(low, high, about=5):
    """Round numbers from low or just below it to high or just above it."""
    if not high > low:
        room = max(1, abs(low) / 1000)      # 1 is nothing beside a very large number
        low, high = low - room, high + room
    raw = (high - low) / about
    power = 10 ** math.floor(math.log10(raw))
    step = next(s * power for s in (1, 2, 5, 10) if s * power >= raw * 0.999)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    # to the size of a step, not to a fixed number of decimals: a step can be 1e-14
    digits = max(0, -math.floor(math.log10(step)))
    return [round(k * step, digits) + 0.0 for k in range(first, last + 1)]


# how a value is written; more: further digits, for an axis with small steps
def percent(x, more=0):
    """A share as a whole percentage."""
    return f"{100 * x:.{more}f}%"


def points(x, more=0):
    """A difference of shares in percentage points, with its sign."""
    text = f"{100 * x:+.{more}f}"
    return "0" if not float(text) else text.replace("-", "\u2212")


def number(x, more=0):
    # 12345 and not 1.234e+04
    return (f"{x:.{more}f}" if 1e4 <= abs(x) < 1e15 else f"{x:.{4 + more}g}").replace("-", "\u2212")


def tick_labels(marks, show):
    """The words at the ticks, with as many digits as it takes to tell them
    apart: 2010 and 2010.5, not 2010 twice."""
    for more in range(13):
        labels = [show(x, more) for x in marks]
        if len(set(labels)) == len(labels):
            break
    return labels


def file_part(text):
    """The name of a column as part of a file name."""
    return re.sub(r"[^\w.-]+", "_", text).strip("_") or "group"


def _text(x, y, text, color=TEXT, more=""):
    return f"<text x='{x:.1f}' y='{y:.1f}' fill='{color}'{more}>{html.escape(text)}</text>"


def _line(x1, y1, x2, y2, color, width=1.0):
    return (f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{color}' "
            f"stroke-width='{width}'/>")


def _start(width, height, title, subtitle):
    return [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width:.0f}' height='{height:.0f}' "
            f"viewBox='0 0 {width:.0f} {height:.0f}' font-family='Arial, sans-serif' font-size='11'>",
            f"<rect width='100%' height='100%' fill='{SURFACE}'/>",
            _text(12, 22, title, more=" font-size='14' font-weight='bold'"), _text(12, 40, subtitle, MUTED)]


def _key(y, name):
    """The legend: the estimate, and the judged papers alone."""
    end = 26 + len(name) * CHAR + 20
    return [f"<circle cx='18' cy='{y}' r='4' fill='{BLUE}'/>", _text(28, y + 4, name),
            f"<circle cx='{end:.1f}' cy='{y}' r='3' fill='{SURFACE}' stroke='{GREY}' stroke-width='1.5'/>",
            _text(end + 10, y + 4, "judged papers alone")]


def _mark(at, side, across, est, main):
    """An estimate (value, low, high): its interval and its dot. at: from
    value to px; side: the px on the other axis; across: the interval
    lies down (forest) or stands."""
    value, low, high = est
    color, width, r = (BLUE, 2, 4) if main else (GREY, 1.5, 3)
    out = []
    if low is not None:         # both ends or none
        a, b = at(low), at(high)
        out.append(_line(a, side, b, side, color, width) if across else _line(side, a, side, b, color, width))
    x, y = (at(value), side) if across else (side, at(value))
    fill = f"fill='{BLUE}'" if main else f"fill='{SURFACE}' stroke='{GREY}' stroke-width='1.5'"
    return out + [f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' {fill}/>"]


def _said(est, show):
    value, low, high = est
    return show(value) + (f" ({show(low)} to {show(high)})" if low is not None else "")


def _tip(label, row, show, name):
    tip = label
    if row["est"]:
        tip += f": {name} {_said(row['est'], show)}"
    if row.get("alone"):
        tip += f"; judged papers alone {_said(row['alone'], show)}"
    return tip + (f". {row['note']}" if row.get("note") else "")


def forest_svg(rows, title, subtitle, name, show=percent, limits=None, zero=False):
    """rows: dicts with label, est and alone (each (value, low, high) or
    None) and note. A row with only a label is a heading. limits: the
    ends of the axis (default: from the numbers); zero: a line at 0."""
    seen = [x for r in rows for e in (r.get("est"), r.get("alone")) if e for x in e if x is not None]
    low, high = limits or (min(seen + [0.0] * zero, default=0.0), max(seen + [0.0] * zero, default=1.0))
    marks = ticks(low, high)
    low, high = marks[0], marks[-1]
    both = any(r.get("alone") for r in rows)
    step, top = (26, 88) if both else (20, 62)
    left = max(120, 24 + max((len(r["label"]) for r in rows), default=0) * CHAR)
    plot = 420
    values = [_said(r["est"], show) if r.get("est") else "" for r in rows]
    right = 24 + max((len(v) for v in values), default=0) * CHAR + 12
    width = max(left + plot + right, 24 + len(subtitle) * CHAR, 24 + len(title) * 8.5)
    bottom = top + len(rows) * step

    def at(x):
        return left + (x - low) / (high - low) * plot
    out = _start(width, bottom + 34, title, subtitle)
    out += _key(60, name) if both else []
    for x, text in zip(marks, tick_labels(marks, show)):
        out.append(_line(at(x), top - 4, at(x), bottom, GRID))
        out.append(_text(at(x), bottom + 16, text, MUTED, " text-anchor='middle'"))
    if zero:
        out.append(_line(at(0), top - 4, at(0), bottom, AXIS, 1.5))
    for k, (r, value) in enumerate(zip(rows, values)):
        y = top + k * step + step / 2
        if "est" not in r:
            out.append(_text(12, y + 4, r["label"], more=" font-weight='bold'"))
            continue
        out.append(f"<g><title>{html.escape(_tip(r['label'], r, show, name))}</title>")
        out.append(f"<rect x='0' y='{y - step / 2:.1f}' width='{width:.0f}' height='{step}' fill='{SURFACE}' "
                   "fill-opacity='0'/>")
        out.append(_text(left - 12, y + 4, r["label"], more=" text-anchor='end'"))
        if r["est"]:
            out += _mark(at, y - (4 if both else 0), True, r["est"], True)
        if r.get("alone"):
            out += _mark(at, y + 6, True, r["alone"], False)
        out.append(_text(left + plot + 24, y + 4, value or "no estimate", TEXT if value else MUTED))
        out.append("</g>")
    return "\n".join(out + ["</svg>"])


def panels_svg(panels, groups, title, subtitle, name, show=percent, limits=None):
    """panels: [(label, {group: row as in forest_svg})]; groups: the
    values of the --by column, in their order. limits: the ends of every
    panel's axis; None: each panel has its own, from its numbers."""
    both = any(r.get("alone") for _, rows in panels for r in rows.values())
    longest = max(len(g) for g in groups)
    # labels lie down when they fit under their group, else they are turned
    slot = 30 if both else 24
    turned = longest * CHAR > slot - 4
    if turned and longest * CHAR <= 90 and len(groups) <= 4:
        slot, turned = longest * CHAR + 10, False
    below = 14 + (min(longest, 30) * CHAR * 0.75 if turned else 8)
    axes = []
    for _, rows in panels:
        seen = [x for r in rows.values() for e in (r.get("est"), r.get("alone")) if e for x in e if x is not None]
        marks = ticks(*(limits or (min(seen, default=0.0), max(seen, default=1.0))), 4)
        axes.append((marks, tick_labels(marks, show)))
    height, gap = 120, 22
    axis = max(44, 12 + CHAR * max(len(text) for _, texts in axes for text in texts))
    plot = max(110, slot * len(groups))
    slot = plot / len(groups)
    across = max(1, min(4, int(900 // (axis + plot + gap)), len(panels)))
    step = 26 + height + below + 16
    width = max(12 + across * (axis + plot + gap), 24 + len(subtitle) * CHAR, 24 + len(title) * 8.5)
    down = math.ceil(len(panels) / across)
    out = _start(width, 80 + down * step, title, subtitle) + (_key(60, name) if both else [])
    for k, (label, rows) in enumerate(panels):
        x0 = 12 + (k % across) * (axis + plot + gap) + axis
        y0 = 80 + (k // across) * step + 26
        marks, texts = axes[k]
        low, high = marks[0], marks[-1]

        def at(v, y0=y0, low=low, high=high):
            return y0 + height - (v - low) / (high - low) * height
        room = int((plot + axis) / CHAR * 0.92)
        short = label if len(label) <= room else label[:room - 3] + "..."
        out.append(f"<g><title>{html.escape(label)}</title>"
                   + _text(x0 - axis, y0 - 12, short, more=" font-weight='bold'") + "</g>")
        for v, text in zip(marks, texts):
            out.append(_line(x0, at(v), x0 + plot, at(v), GRID))
            out.append(_text(x0 - 6, at(v) + 4, text, MUTED, " text-anchor='end'"))
        for j, g in enumerate(groups):
            x = x0 + (j + 0.5) * slot
            row = rows.get(g)
            out.append(f"<g><title>{html.escape(_tip(f'{label}, {g}', row, show, name) if row else g)}</title>")
            out.append(f"<rect x='{x - slot / 2:.1f}' y='{y0}' width='{slot:.1f}' height='{height}' "
                       f"fill='{SURFACE}' fill-opacity='0'/>")
            if row and row["est"]:
                out += _mark(at, x - (4 if both else 0), False, row["est"], True)
            else:
                out.append(_text(x, y0 + height / 2, "\u2013", MUTED, " text-anchor='middle'"))
            if row and row.get("alone"):
                out += _mark(at, x + 5, False, row["alone"], False)
            shown = g if len(g) <= 30 else g[:27] + "..."
            ly = y0 + height + 14
            out.append(_text(x + 4, ly, shown, MUTED, f" text-anchor='end' transform='rotate(-45 {x + 4:.1f} {ly:.1f})'")
                       if turned else _text(x, ly, shown, MUTED, " text-anchor='middle'"))
            out.append("</g>")
    return "\n".join(out + ["</svg>"])


def _triple(row, value, low, high):
    """(value, low, high) of three cells of a row, or None."""
    if not row.get(value):
        return None
    return tuple(float(row[c]) if row.get(c) else None for c in (value, low, high))


def _shown(row, value, prefix):
    return dict(label=row["column"], est=_triple(row, value, prefix + "ci_low", prefix + "ci_high"),
                alone=_triple(row, value.replace("ppi", "sample"), "sample_ci_low", "sample_ci_high"),
                note=row["note"])


def _names(columns, start):
    """{column: file name}, each name once."""
    out = {}
    for c in columns:
        name, k = f"{start}_by_{file_part(c)}", 2
        while f"{name}.svg".lower() in {n.lower() for n in out.values()}:
            name, k = f"{start}_by_{file_part(c)}_{k}", k + 1
        out[c] = f"{name}.svg"
    return out


def group_figures(rows, start, value, title, subtitle, show=percent, limits=None):
    """({file name: SVG} of the rows with a group, one figure per --by
    column, [what to tell about those left out]). value: ppi_rate or
    ppi_mean."""
    columns = list(dict.fromkeys(r["group_by"] for r in rows if r["group_by"] != "all"))
    out, told = {}, []
    for by, file in _names(columns, start).items():
        mine = [r for r in rows if r["group_by"] == by]
        groups = list(dict.fromkeys(r["group"] for r in mine))
        if len(groups) > MAX_GROUPS:
            told.append(f"{file} not made: {by} has {len(groups)} values (at most {MAX_GROUPS} fit). Join them "
                        "to fewer groups, such as years to periods.")
            continue
        panels = {}
        for r in mine:
            panels.setdefault(r["column"], {})[r["group"]] = _shown(r, value, "ppi_")
        out[file] = panels_svg(list(panels.items()), groups, f"{title}, by {by}", subtitle, "PPI++", show, limits)
    return out, told


def rate_figures(rows, differences, among=""):
    """The figures of rates_ppi.csv and differences_ppi.csv: ({file name:
    SVG}, [what to tell]). among: the --eligible column."""
    of = f"the eligible papers ({among})" if among else "papers"
    line = "Estimate with 95% interval. Hover a row for the note."
    out = {"rates_ppi.svg": forest_svg([_shown(r, "ppi_rate", "ppi_") for r in rows if r["group_by"] == "all"],
                                       f"Share of {of} that report each item", line, "PPI++", percent, (0.0, 1.0))}
    more, told = group_figures(rows, "rates_ppi", "ppi_rate", f"Share of {of} that report each item",
                               "Estimate with 95% interval in each group. Hover a group for the note.",
                               percent, (0.0, 1.0))
    out.update(more)
    columns = list(dict.fromkeys(r["group_by"] for r in differences))
    for by, file in _names(columns, "differences_ppi").items():
        mine = [r for r in differences if r["group_by"] == by]
        if len({r["group"] for r in mine}) >= MAX_GROUPS:       # the first group is in no row
            continue
        first = mine[0]["compared_with"]
        several = len({r["group"] for r in mine}) > 1
        lines, last = [], None
        for r in mine:          # the groups of one item stand together
            if several and r["column"] != last:
                lines.append(dict(label=r["column"]))
                last = r["column"]
            lines.append(dict(label=r["group"] if several else r["column"], note=r["note"],
                              est=_triple(r, "difference", "ci_low", "ci_high")))
        what = f"each {by}" if several else mine[0]["group"]
        out[file] = forest_svg(lines, f"Difference in the share of {of}: {what} minus {first}",
                               "Percentage points, PPI++ with 95% interval. Hover a row for the note.",
                               "PPI++", points, zero=True)
    return out, told
