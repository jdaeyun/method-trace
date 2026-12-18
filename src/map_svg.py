"""Heat maps of item co-occurrence as SVG (src/make_map.py): own SVG,
no plotting library; standard library only."""
import html
import math

# Sequential blue ramp (light to dark) for the heat map.
RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
        "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
TEXT, MUTED, SURFACE, EMPTY = "#1f1f1f", "#5f5f5f", "#ffffff", "#f2f2f2"
# Diverging scale for phi: blue arm (together more than if independent),
# red arm (less), grey midpoint; the arms have the same lightness steps
# (OKLab L 0.90 to 0.37)
BLUE_ARM = ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
RED_ARM = ["#fbd1d1", "#f69e9d", "#ec4647", "#c93132", "#a42425", "#771819"]
MIDPOINT = "#efefef"


def phi_color(v, vmax):
    """Color of a phi value on the diverging scale (|phi| up to vmax)."""
    if abs(v) < 0.005:
        return MIDPOINT
    arm = BLUE_ARM if v > 0 else RED_ARM
    return arm[min(len(arm) - 1, max(0, math.ceil(abs(v) / vmax * len(arm)) - 1))]


def hatched_label(corrected, phi):
    """The legend's words for a hatched cell."""
    if corrected and phi:
        return "not corrected (an item not in tier auto or map) or not defined"
    if corrected:
        return "not corrected (an item not in tier auto or map)"
    return "not defined" if phi else ""


def heatmap_svg(columns, pairs, title, corrected=False, measure="share"):
    """Lower-triangle heat map, one cell per item pair, of the share of
    papers with both items: observed, or (corrected=True) corrected, with
    pairs that cannot be corrected left blank (hatched). Each cell has a
    tooltip (<title>) with the counts."""
    phi = measure == "phi"
    key = ("corrected_" if corrected else "") + ("phi" if phi else "share_both")
    cell, gap, top = 18, 2, 60
    n = len(columns)
    # room for the longest label (about 6.2 px a character at 11 px):
    # at the left, and below the grid, where labels are turned 60 degrees
    longest = max((len(c) for c in columns), default=10) * 6.2
    label_w = max(230, int(longest) + 16)
    height = top + n * cell + int(longest * 0.87) + 70
    by_pair = {(p["item_a"], p["item_b"]): p for p in pairs}
    vmax, subtitle = _scale(pairs, key, corrected, phi)
    # wide enough for the grid, the subtitle and the legend (a small table
    # would cut them off); about 6.2 px a character at 11 px
    # the phi legend has both arms and the midpoint, and its end label
    # takes 50 px before the hatched box
    steps = 2 * len(BLUE_ARM) + 1 if phi else len(RAMP)
    hatched = hatched_label(corrected, phi)
    note = len(hatched)
    legend_end = (50 + steps * 16 + 4 + (50 if phi else 0)
                  + (_hatch_offset(phi) + 18 + note * 6.2 if corrected or phi else 130))
    width = int(max(label_w + n * cell + 40, 12 + len(subtitle) * 6.2 + 12,
                    len(title) * 8.5 + 24, legend_end + 12))
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
           f"viewBox='0 0 {width} {height}' font-family='Arial, sans-serif' font-size='11'>",
           "<defs><pattern id='na' width='6' height='6' patternUnits='userSpaceOnUse' "
           "patternTransform='rotate(45)'><rect width='6' height='6' fill='#ffffff'/>"
           "<line x1='0' y1='0' x2='0' y2='6' stroke='#d0d0d0' stroke-width='2'/>"
           "</pattern></defs>",
           f"<rect width='100%' height='100%' fill='{SURFACE}'/>",
           f"<text x='12' y='22' font-size='14' font-weight='bold' fill='{TEXT}'>"
           f"{html.escape(title)}</text>",
           f"<text x='12' y='40' fill='{MUTED}'>{html.escape(subtitle)}</text>"]
    for i, a in enumerate(columns):
        y = top + i * cell
        out.append(f"<text x='{label_w - 6}' y='{y + cell / 2 + 4}' text-anchor='end' "
                   f"fill='{TEXT}'>{html.escape(a)}</text>")
        for j, b in enumerate(columns[:i]):
            x = label_w + j * cell
            color, tip = _cell(by_pair, a, b, key, corrected, phi, vmax)
            out.append(f"<rect x='{x + gap / 2}' y='{y + gap / 2}' width='{cell - gap}' "
                       f"height='{cell - gap}' rx='2' fill='{color}'><title>"
                       f"{html.escape(tip)}</title></rect>")
    base = top + n * cell + 6
    for j, b in enumerate(columns[:-1]):
        x = label_w + j * cell + cell / 2 + 4
        out.append(f"<text x='{x}' y='{base}' transform='rotate(-60 {x} {base})' "
                   f"text-anchor='end' fill='{TEXT}'>{html.escape(b)}</text>")
    out += _legend(height - 34, vmax, corrected, phi, hatched)
    out.append("</svg>")
    return "\n".join(out)


def _scale(pairs, key, corrected, phi):
    """(vmax, subtitle): the top of the color scale, and the line under
    the title that says what the colors show."""
    values = [float(p[key]) for p in pairs if p[key]]
    if phi:
        vmax = max([abs(v) for v in values] + [0.05])
        what = ("Phi between two items, corrected for the measured error (pairs in tier "
                "auto or map)" if corrected else "Phi between the tool's findings of two items")
        return vmax, (f"{what}: blue = reported together more often than if independent, red = "
                      f"less often (-{vmax:.2f} to +{vmax:.2f}). Hover a cell for the counts.")
    vmax = max(values) if values and max(values) > 0 else 1.0
    what = ("Share of papers reporting both items, corrected for the measured error "
            "(pairs of items in tier auto or map)" if corrected else
            "Share of papers in which the tool found both items")
    return vmax, f"{what} (darker = more; 0 to {vmax:.0%}). Hover a cell for the counts."


def _cell(by_pair, a, b, key, corrected, phi, vmax):
    """(fill, tooltip) of the cell of items b (column) and a (row)."""
    p = by_pair.get((b, a)) or by_pair.get((a, b))
    # papers may be a number or, read from a CSV, text ("0")
    if p is None or not int(p["papers"] or 0):
        return EMPTY, f"{b} + {a}: no papers"
    a_only = p["b_only"] if (b, a) in by_pair else p["a_only"]
    b_only = p["a_only"] if (b, a) in by_pair else p["b_only"]
    tip = (f"{b} + {a}: tool found both in {p['both']} of {p['papers']} papers "
           f"({float(p['share_both']):.0%}); {a} only {a_only}, {b} only {b_only}; "
           f"phi {p['phi'] or '-'}")
    if corrected and p["corrected_share_both"]:
        tip += (f". Corrected: both in {float(p['corrected_share_both']):.0%} "
                f"(95% interval {p['corrected_share_both_ci_low'] or '-'} to "
                f"{p['corrected_share_both_ci_high'] or '-'}), "
                f"phi {p['corrected_phi'] or '-'} "
                f"(95% interval {p['corrected_phi_ci_low'] or '-'} to "
                f"{p['corrected_phi_ci_high'] or '-'})")
    estimable = all(p.get(t) in ("auto", "map") for t in ("tier_a", "tier_b"))
    if corrected and not p[key] and not p["corrected_share_both"]:
        return "url(#na)", tip + (". Not corrected: the correction could not be computed."
                                  if estimable else
                                  ". Not corrected: an item is not in tier auto or map.")
    if phi and not p[key]:
        return "url(#na)", tip + (". Corrected phi not defined (an item's corrected rate "
                                  "is 0 or 1)." if corrected else
                                  ". Phi not defined (an item found in all or no papers).")
    if phi:
        return phi_color(float(p[key]), vmax), tip
    if float(p[key]) > 0:
        v = float(p[key])
        return RAMP[min(len(RAMP) - 1, int(v / vmax * (len(RAMP) - 1) + 0.5))], tip
    return EMPTY, tip


def _hatch_offset(phi):
    """Where the hatched box starts after the scale: the phi scale ends
    with its own short label (already counted), the share scale with
    "up to N% of papers" (about 120 px)."""
    return 10 if phi else 130


def _legend(ly, vmax, corrected, phi, hatched):
    """The legend at height ly: for phi both arms and the midpoint, else
    grey = 0 and the ramp from light to dark; hatched = not corrected or
    not defined."""
    out = []
    if phi:
        out.append(f"<text x='12' y='{ly + 11}' fill='{MUTED}'>-{vmax:.2f}</text>")
        steps = list(reversed(RED_ARM)) + [MIDPOINT] + BLUE_ARM
        for k, color in enumerate(steps):
            out.append(f"<rect x='{50 + k * 16}' y='{ly}' width='14' height='14' rx='2' "
                       f"fill='{color}'/>")
        end = 50 + len(steps) * 16 + 4
        out.append(f"<text x='{end}' y='{ly + 11}' fill='{MUTED}'>+{vmax:.2f}</text>")
        end += 50
    else:
        out.append(f"<rect x='12' y='{ly}' width='14' height='14' rx='2' fill='{EMPTY}'/>"
                   f"<text x='30' y='{ly + 11}' fill='{MUTED}'>0</text>")
        for k, color in enumerate(RAMP):
            out.append(f"<rect x='{50 + k * 16}' y='{ly}' width='14' height='14' rx='2' "
                       f"fill='{color}'/>")
        end = 50 + len(RAMP) * 16 + 4
        out.append(f"<text x='{end}' y='{ly + 11}' fill='{MUTED}'>up to {vmax:.0%} of papers</text>")
    if corrected or phi:
        x = end + _hatch_offset(phi)
        out.append(f"<rect x='{x}' y='{ly}' width='14' height='14' rx='2' "
                   f"fill='url(#na)' stroke='{EMPTY}'/><text x='{x + 18}' y='{ly + 11}' "
                   f"fill='{MUTED}'>{html.escape(hatched)}</text>")
    return out
