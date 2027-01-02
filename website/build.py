"""Build the project's web site: the README and the pages of docs/ as they
are, the annotation page and the viewer.

Usage:
    pip install -r requirements.txt -r website/requirements.txt
    npm install --no-save katex@0.19.5
    python website/build.py OUT [--ref v0.7.0]

OUT is a new or empty folder. The texts stay in docs/, written for GitHub;
they are turned into HTML by the same rules (CommonMark with tables,
$`formulas`$ and ```math). --ref: the tag or branch that links to other
files of the repository name.

The build stops when a page of docs/ is not in PAGES, a link or an anchor
leads nowhere, or a formula cannot be read. The pages have no script and ask
nothing of another site; the formulas are set here, by KaTeX, and pictures are
PNG files in docs/. Each page names its title, first paragraph and first
picture for the sites that link to it (og:title ...). How the site is published:
.github/workflows/pages.yml.
"""
import argparse
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "annotation"))
from annotate import one_page  # noqa: E402
from export_json import html_page  # noqa: E402

REPO = "https://github.com/jdaeyun/method-trace"
SITE = "https://jdaeyun.github.io/method-trace/"
# (heading in the menu, [(source, title in the menu)]); docs/architecture/ is for
# people who change the code, and stays on GitHub
PAGES = [
    ("", [("README.md", "MethodTrace")]),
    ("Use", [("docs/worked_example.md", "A worked example"), ("docs/batch.md", "Read papers and find items"), ("docs/tables.md", "Tables and values"),
             ("docs/rates.md", "Rates over many papers"), ("docs/judging.md", "For people who judge papers"),
             ("docs/profiles.md", "Profiles"),
             ("docs/pdf_reading.md", "How PDFs are read"), ("docs/parsed_papers.md", "Texts for other programs"),
             ("docs/r.md", "From R"),
             ("docs/corpus.md", "Build a set of papers")]),
    ("What it looks for", [("docs/rulebook_transparency.md", "Transparency"), ("docs/rulebook_ts.md", "Thematic synthesis"),
                           ("docs/rulebook_tte.md", "Target trial emulation"), ("docs/rulebook_cerqual.md", "GRADE-CERQual")]),
    ("How well it works", [("docs/evaluation.md", "Evaluation"), ("docs/pdf_vs_xml.md", "PDF against XML"),
                           ("docs/pdf_tools.md", "Other PDF tools"),
                           ("docs/pdf_tools_arxiv.md", "The same on arXiv papers"), ("docs/statistics.md", "Statistics"),
                           ("docs/ppi_coverage.md", "Coverage of the intervals")]),
    ("Articles", [("docs/pdf_parser_no_ai.md", "A PDF parser that uses no AI")]),
]
APPS = [("annotate/", "Judge papers"), ("viewer/", "Viewer")]
SOURCES = [source for _, pages in PAGES for source, _ in pages]


class BuildError(Exception):
    """Something the site cannot be built with."""


def out_name(source):
    return "index.html" if source == "README.md" else Path(source).stem + ".html"


def slug(text, seen):
    """The anchor GitHub gives a heading."""
    base = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    n = seen.get(base, -1) + 1
    seen[base] = n
    return base if n == 0 else f"{base}-{n}"


def math_plugin(md):
    """$`x`$ and ```math, as GitHub has them; the TeX goes to md.formulas."""
    def inline(state, silent):
        found = re.compile(r"\$`([^`]+)`\$").match(state.src, state.pos)
        if not found:
            return False
        if not silent:
            state.push("math", "", 0).content = found[1]
        state.pos = found.end()
        return True

    def keep(tex, display):
        md.formulas.append((tex, display))
        return f"\0{len(md.formulas) - 1}\0"

    md.formulas = []
    md.inline.ruler.before("escape", "math", inline)
    md.add_render_rule("math", lambda self, tokens, k, options, env: keep(tokens[k].content, False))
    fence = md.renderer.rules["fence"]
    md.add_render_rule("fence", lambda self, tokens, k, options, env: (
        f"<p class=\"math\">{keep(tokens[k].content, True)}</p>\n" if tokens[k].info.strip() == "math"
        else fence(tokens, k, options, env)))


def link_target(href, source, ref):
    """(where a link of the source leads on the site, the page and the
    anchor to check or None)"""
    blob = f"{REPO}/blob/main/"
    if href.startswith(blob):
        path, _, anchor = href[len(blob):].partition("#")
    elif re.match(r"[a-z]+:", href):
        return href, None
    else:
        path, _, anchor = href.partition("#")
        path = posixpath.normpath(posixpath.join(posixpath.dirname(source), path)) if path else source
    if path in SOURCES:
        return out_name(path) + (f"#{anchor}" if anchor else ""), (path, anchor)
    if not (ROOT / path).exists():
        raise BuildError(f"{source}: a link to {href}, which does not exist")
    kind = "tree" if (ROOT / path).is_dir() else "blob"
    return f"{REPO}/{kind}/{ref}/{path}" + (f"#{anchor}" if anchor else ""), None


def plain(token):
    """The words of a heading or paragraph, without its marks."""
    return "".join(" " if t.type == "softbreak" else t.content for t in token.children
                   if t.type in ("text", "code_inline", "math", "softbreak"))


def picture(token, source):
    """The place of a picture on the site: a PNG file of docs/, where it
    lies beside the pages as it does there."""
    src = token.attrGet("src")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), src))
    if not (path.startswith("docs/") and path.endswith(".png") and (ROOT / path).is_file()):
        raise BuildError(f"{source}: the picture {src} is not a PNG file in docs/")
    if not token.content.strip():
        raise BuildError(f"{source}: the picture {src} has no text that says what it shows")
    return path[len("docs/"):]


def render(source, ref):
    """{html, headings: [(level, anchor, text)], links: [(page, anchor)],
    formulas, pictures: [place], about: the first paragraph as plain text}
    of a page"""
    md = MarkdownIt("commonmark", {"html": False}).enable("table").use(math_plugin)
    text = (ROOT / source).read_text(encoding="utf-8")
    if source == "README.md":       # the badges are pictures of other sites
        text = re.sub(r"^\[!\[.*\n", "", text, flags=re.M)
    tokens, seen, headings, links, pictures = md.parse(text), {}, [], [], []
    about = next((plain(tokens[k + 1]) for k, token in enumerate(tokens) if token.type == "paragraph_open"), "")
    for k, token in enumerate(tokens):
        if token.type == "heading_open":
            words = plain(tokens[k + 1])
            anchor = slug(words, seen)
            token.attrSet("id", anchor)
            headings.append((int(token.tag[1]), anchor, words))
        for child in token.children or []:
            if child.type == "image":
                pictures.append(picture(child, source))
                child.attrSet("src", pictures[-1])
            if child.type == "link_open":
                href, check = link_target(child.attrGet("href"), source, ref)
                child.attrSet("href", href)
                if check:
                    links.append(check)
    body = md.renderer.render(tokens, md.options, {})
    body = body.replace("<table>", '<div class="wide"><table>').replace("</table>", "</table></div>")
    return dict(html=body, headings=headings, links=links, formulas=md.formulas, pictures=pictures, about=about)


def set_formulas(formulas):
    """The formulas [(TeX, on a line of its own)] as HTML, by KaTeX."""
    code = ("const k = require('katex'), all = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "console.log(JSON.stringify(all.map(([tex, displayMode]) => { try { return [k.renderToString(tex, { displayMode, "
            "strict: 'error', trust: false }), null]; } catch (e) { return [null, tex + ': ' + e.message]; } })))")
    done = subprocess.run(["node", "-e", code], input=json.dumps(formulas), capture_output=True, text=True,
                          encoding="utf-8", cwd=katex().parents[1])
    if done.returncode:
        raise BuildError(f"KaTeX did not run: {done.stderr[-500:]}")
    got = json.loads(done.stdout)
    wrong = [error for _, error in got if error]
    if wrong:
        raise BuildError("formulas that cannot be read:\n" + "\n".join(wrong))
    return [text for text, _ in got]


def katex():
    """The folder of KaTeX: node_modules/katex of the repository, or in
    $NODE_PATH."""
    places = [ROOT / "node_modules", *(Path(p) for p in os.environ.get("NODE_PATH", "").split(os.pathsep) if p)]
    for place in places:
        if (place / "katex" / "dist" / "katex.min.css").is_file():
            return (place / "katex").resolve()
    raise BuildError("KaTeX not found: npm install --no-save katex@0.19.5")


def menu(now):
    parts = []
    for heading, pages in PAGES:
        if heading:
            parts.append(f"<h2>{html.escape(heading)}</h2>")
        parts.append("<ul>" + "".join(
            f'<li><a href="{out_name(source)}"{" aria-current=page" if source == now else ""}>{html.escape(title)}</a></li>'
            for source, title in pages) + "</ul>")
    parts.append("<h2>In the browser</h2><ul>" + "".join(
        f'<li><a href="{place}">{html.escape(title)}</a></li>' for place, title in APPS)
        + f'</ul><h2>Project</h2><ul><li><a href="{REPO}">GitHub</a></li></ul>')
    return "".join(parts)


def page_html(source, page, version, math, ref):
    """A whole page. math: it needs the style of KaTeX."""
    title = next((text for level, _, text in page["headings"] if level == 1), "MethodTrace")
    contents = [(anchor, text) for level, anchor, text in page["headings"] if level == 2]
    inside = ("<details class=\"contents\"><summary>On this page</summary><ul>" + "".join(
        f'<li><a href="#{anchor}">{html.escape(text)}</a></li>' for anchor, text in contents) + "</ul></details>"
        if len(contents) > 2 and source != "README.md" else "")
    # the first heading, then the contents
    body = page["html"].replace("</h1>\n", "</h1>\n" + inside, 1)
    style = '<link rel="stylesheet" href="katex/katex.min.css">\n' if math else ""
    name = "" if title == "MethodTrace" else " – MethodTrace"
    images = "; img-src 'self'" if page["pictures"] else ""
    # what other sites show for a link to the page
    card = [("og:title", title), ("og:description", page["about"]), ("og:type", "article"), ("og:site_name", "MethodTrace"),
            ("og:url", SITE + ("" if source == "README.md" else out_name(source)))]
    if page["pictures"]:
        card.append(("og:image", SITE + page["pictures"][0]))
    card = "".join(f'<meta property="{key}" content="{html.escape(value)}">\n' for key, value in card)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self' 'unsafe-inline'; font-src 'self'{images}; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}{name}</title>
{card}{style}<link rel="stylesheet" href="style.css">
</head>
<body>
<nav id="menu" aria-label="Pages">{menu(source)}</nav>
<main>
<a class="to-menu" href="#menu">Menu ↓</a>
{body}
<footer>Written for {html.escape(version)}. Source: <a href="{REPO}/blob/{html.escape(ref)}/{source}">{source}</a></footer>
</main>
</body>
</html>
"""


def check_anchors(pages):
    """Stops when a link of these pages ({source: render()}) names a
    heading that is not there."""
    anchors = {source: {anchor for _, anchor, _ in page["headings"]} for source, page in pages.items()}
    lost = [f"{source}: no heading #{anchor} in {target}" for source, page in pages.items()
            for target, anchor in page["links"] if anchor and anchor not in anchors[target]]
    if lost:
        raise BuildError("\n".join(lost))


def build(out, ref):
    """Write the site to the folder out. Returns the number of pages."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise BuildError(f"{out} is not empty")
    left_out = sorted({f"docs/{p.name}" for p in (ROOT / "docs").glob("*.md")} - set(SOURCES))
    if left_out:
        raise BuildError(f"not in PAGES of website/build.py: {', '.join(left_out)}")
    pages = {source: render(source, ref) for source in SOURCES}
    check_anchors(pages)
    formulas = [f for page in pages.values() for f in page["formulas"]]
    done = iter(set_formulas(formulas))
    out.mkdir(parents=True, exist_ok=True)
    version = "the version in development" if ref == "main" else f"release {ref.lstrip('v')}"
    for source, page in pages.items():
        here = [next(done) for _ in page["formulas"]]
        page["html"] = re.sub("\0(\\d+)\0", lambda m: here[int(m[1])], page["html"])
        (out / out_name(source)).write_text(page_html(source, page, version, bool(here), ref), encoding="utf-8")
        for place in page["pictures"]:
            (out / place).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / "docs" / place, out / place)
    shutil.copy(Path(__file__).with_name("style.css"), out / "style.css")
    fonts = out / "katex" / "fonts"
    fonts.mkdir(parents=True)
    for font in (katex() / "dist" / "fonts").glob("*.woff2"):
        shutil.copy(font, fonts)
    shutil.copy(katex() / "dist" / "katex.min.css", out / "katex")
    shutil.copy(katex() / "LICENSE", out / "katex")
    (out / "annotate").mkdir()
    (out / "annotate" / "index.html").write_text(one_page(None), encoding="utf-8")
    shutil.copytree(ROOT / "viewer" / "pdfjs", out / "viewer" / "pdfjs")
    (out / "viewer" / "index.html").write_text(html_page(None), encoding="utf-8")
    shutil.copy(ROOT / "LICENSE", out)
    return len(pages)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the project's web site.")
    ap.add_argument("out", help="a new or empty folder")
    ap.add_argument("--ref", default="main", help="tag or branch for links to other files (default: %(default)s)")
    args = ap.parse_args(argv)
    try:
        print(f"{build(args.out, args.ref)} pages, the annotation page and the viewer in {args.out}")
    except BuildError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
