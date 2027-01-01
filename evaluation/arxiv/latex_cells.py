"""The cells of a LaTeX tabular, as they are printed.

cells(SOURCE) -> [{row, col, row_span, col_span, text}]: the truth of the
tables in the comparison on arXiv papers (groundtex.py, single_tables.py).
Commands for color, rules and spacing are left out, \\multicolumn and
\\multirow give the spans, Greek letters and accents are the printed ones.
Formulas are read only as far as cells of numbers need it: the letters and
signs in their order, without raising or lowering.
"""
import re
import unicodedata

PRINTED = dict(
    alpha="α", beta="β", gamma="γ", delta="δ", epsilon="ϵ", varepsilon="ε", zeta="ζ", eta="η", theta="θ",
    vartheta="ϑ", iota="ι", kappa="κ", mu="μ", nu="ν", xi="ξ", pi="π", rho="ρ", sigma="σ", tau="τ",
    upsilon="υ", phi="ϕ", varphi="φ", chi="χ", psi="ψ", omega="ω", Gamma="Γ", Delta="Δ", Theta="Θ", Lambda="Λ",
    Xi="Ξ", Pi="Π", Sigma="Σ", Phi="Φ", Psi="Ψ", Omega="Ω", ell="ℓ", pm="±", times="×", uparrow="↑",
    downarrow="↓", leq="≤", le="≤", geq="≥", ge="≥", S="§", ss="ß", o="ø", O="Ø", ae="æ", AE="Æ", l="ł", L="Ł",
    i="ı", aa="å", AA="Å", **{"lambda": "λ"},
    **{name: name for name in "log exp min max sin cos ln Pr arg det dim LaTeX TeX".split()})
ACCENTS = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303", "c": "\u0327", "v": "\u030c"}
# accents, and marks over a letter that are left out
OVER_A_LETTER = set("'`^\"~=.cvuHkr") | {"hat", "bar", "tilde", "vec", "dot"}
SPACES = {"\\", "tabularnewline", "newline", "quad", "qquad", ",", ";", ":", " ", "!", "\n"}
# commands whose last argument is printed: how many arguments come before it
LAST_IS_PRINTED = dict(makecell=0, shortstack=0, thead=0, multirowcell=1, rotatebox=1, raisebox=1, textcolor=1,
                       colorbox=1, scalebox=1, parbox=1, href=1, adjustbox=1, multirow=2, multicolumn=2,
                       resizebox=2, fcolorbox=2)
# commands that print nothing: how many arguments they have
NOT_PRINTED = dict(
    rowcolor=1, cellcolor=1, color=1, vspace=1, hspace=1, cmidrule=1, cline=1, cdashline=1, specialrule=3,
    arrayrulecolor=1, noalign=1, Xhline=1, setlength=2, addlinespace=0, rule=2, fontsize=2, columncolor=1,
    label=1, includegraphics=1, phantom=1, hphantom=1, vphantom=1, renewcommand=2, definecolor=3, setcounter=2,
    hyperref=0, cref=1, ref=1, fontseries=1, fontfamily=1, dashrulecolor=1, kern=0, cmidrulewidth=0,
    **{"cmidrule*": 1, "hspace*": 1, "vspace*": 1})
COMMAND = re.compile(r"\\([A-Za-z]+\*?|.)", re.S)
TABULAR = re.compile(r"\\begin\{(tabular\*?|tabularx|array)\}")


def end_of_group(s, i):
    """Where the group that starts at s[i] == "{" ends."""
    depth = 0
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        depth += (s[i] == "{") - (s[i] == "}")
        i += 1
        if depth == 0:
            return i
    return len(s)


def after_spaces(s, i):
    while i < len(s) and s[i] in " \n\t":
        i += 1
    return i


def after_options(s, i):
    """Behind any [...] and (...) at i."""
    while True:
        j = after_spaces(s, i)
        end = s.find({"[": "]", "(": ")"}[s[j]], j) if j < len(s) and s[j] in "[(" else -1
        if end < 0:
            return i
        i = end + 1


def argument(s, i):
    """(the argument at i, where it ends): a group, a command or a character"""
    i = after_spaces(s, i)
    if i >= len(s):
        return "", i
    if s[i] == "{":
        end = end_of_group(s, i)
        return s[i + 1:end - 1], end
    m = re.match(r"\\[A-Za-z]+|\\.|.", s[i:], re.S)
    return m.group(0), i + m.end()


def text(s):
    """What is printed for a piece of LaTeX."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\":
            dashes = next((d for d in ("---", "--") if s.startswith(d, i)), None)
            if dashes:
                out.append("\u2014" if dashes == "---" else "\u2013")
            elif c not in "{}$^_":
                out.append(" " if c in "&~" else c)
            i += len(dashes or c)
            continue
        m = COMMAND.match(s, i)
        if not m:
            break
        name, i = m.group(1), m.end()
        if name in SPACES:
            out.append(" ")
            if name == "\\" and s[i:i + 1] == "[":
                i = after_options(s, i)
        elif name in "&%$#_{}":
            out.append(name)
        elif name in OVER_A_LETTER:
            a, i = argument(s, i)
            a = text(a)
            out.append(unicodedata.normalize("NFC", a[:1] + ACCENTS.get(name, "") + a[1:]))
        elif name in PRINTED:
            out.append(PRINTED[name])
            i = after_spaces(s, i) if s[i:i + 1] == " " else i
        elif name in LAST_IS_PRINTED:
            i = after_options(s, i)
            for _ in range(LAST_IS_PRINTED[name]):
                _, i = argument(s, i)
                i = after_options(s, i)
            a, i = argument(s, i)
            out.append(text(a))
        elif name == "begin":
            a, i = argument(s, i)
            if a.startswith(("tabular", "array")) or a == "minipage":
                _, i = argument(s, after_options(s, i))
        elif name == "end":
            _, i = argument(s, i)
        elif name in NOT_PRINTED:
            i = after_options(s, i)
            for _ in range(NOT_PRINTED[name]):
                _, i = argument(s, i)
            if name in ("rowcolor", "cellcolor") and s[i:i + 1] == "[":
                i = after_options(s, i)
        elif s[i:i + 1] == "[":
            i = after_options(s, i)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def rows_of(s):
    """[[source of each cell] of each row]"""
    rows, now, i, depth = [[]], [], 0, 0
    while i < len(s):
        if s[i] == "{":
            end = end_of_group(s, i)
            now.append(s[i:end])
            i = end
        elif s[i] == "\\" and (m := COMMAND.match(s, i)):
            name = m.group(1)
            depth += (name == "begin") - (name == "end")
            i = m.end()
            if name in ("\\", "tabularnewline") and depth == 0:
                rows[-1].append("".join(now))
                rows.append([])
                now = []
                i += s[i:i + 1] == "*"
                if re.match(r"\s*\[\s*-?[\d.]+\s*[a-z\\]", s[i:]):
                    i = s.find("]", i) + 1
            else:
                now.append(m.group(0))
        elif s[i] == "&" and depth == 0:
            rows[-1].append("".join(now))
            now = []
            i += 1
        else:
            now.append(s[i])
            i += 1
    rows[-1].append("".join(now))
    return rows


def spans(s):
    """(the source of the text, rows, columns) of a cell"""
    rows = columns = 1
    for name in ("multicolumn", "multirow", "multirowcell", "multicolumn", "multirow"):     # one may be in the other
        m = re.search(r"\\" + name + r"(?![A-Za-z])", s)
        if not m:
            continue
        number, i = argument(s, after_options(s, m.end()))
        try:
            n = int(float(text(number) or 1))
        except ValueError:
            n = 1
        if name == "multicolumn":
            columns = max(columns, n)
        elif n > 0:
            rows = max(rows, n)
        i = after_options(s, i)
        if name != "multirowcell":
            _, i = argument(s, i)           # the width, or the kind of column
            i = after_options(s, i)
        inner, end = argument(s, i)
        s = s[:m.start()] + "{" + inner + "}" + s[end:]
    return s, rows, columns


def cells(source):
    """The cells with text of the outer tabular."""
    source = re.sub(r"(?<!\\)%.*", "", source)
    m = TABULAR.search(source)
    i = m.end()
    if m.group(1) in ("tabular*", "tabularx"):
        _, i = argument(source, i)          # the width
    _, i = argument(source, after_options(source, i))
    out, row = [], 0
    for sources in rows_of(source[i:source.rfind("\\end{" + m.group(1) + "}")]):
        col, found = 1, []
        for s in sources:
            s, row_span, col_span = spans(s)
            found.append(dict(col=col, row_span=row_span, col_span=col_span, text=text(s)))
            col += col_span
        if len(sources) == 1 and not found[0]["text"]:
            continue                        # only rules
        row += 1
        out += [dict(row=row, **c) for c in found if c["text"]]
    return out
