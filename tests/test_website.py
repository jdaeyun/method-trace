"""Checks for website/build.py: the texts of docs/ as web pages. They need
website/requirements.txt, and the build needs Node and KaTeX; without them
they are skipped, but not with REQUIRE_WEBSITE=1 (GitHub Actions has a job
with both)."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "website"))
REQUIRED = os.environ.get("REQUIRE_WEBSITE") == "1"
try:
    import markdown_it  # noqa: F401
except ImportError:
    if REQUIRED:
        raise
    print("skip: markdown-it-py is not installed (website/requirements.txt)")
    print("0/0 passed")
    sys.exit(0)
import build  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


def refused(call, *args):
    try:
        call(*args)
    except build.BuildError as e:
        return str(e)
    return ""


def page(text, name="docs/batch.md"):
    """render() of a made-up text in place of this page"""
    with tempfile.TemporaryDirectory() as tmp:
        root, build.ROOT = build.ROOT, Path(tmp)
        try:
            for source in build.SOURCES + ["docs/data.csv"]:
                (Path(tmp) / source).parent.mkdir(exist_ok=True)
                (Path(tmp) / source).write_text("# A page\n", encoding="utf-8")
            (Path(tmp) / name).write_text(text, encoding="utf-8")
            return build.render(name, "v1.2.3")
        finally:
            build.ROOT = root


# --- anchors, as GitHub makes them (worked out by hand) ---
seen = {}
check("anchors", [build.slug(t, seen) for t in ("Judge a random sample", "Cluster-Robust PPI++", "Why `x`, and y?", "Judge a random sample")]
      == ["judge-a-random-sample", "cluster-robust-ppi", "why-x-and-y", "judge-a-random-sample-1"], seen)

# --- links ---
got = page("# Tea\n\n[a](tables.md#cups) [b](../README.md) [c](#tea) [d](data.csv) [e](https://example.org/x) "
           "[f](https://github.com/jdaeyun/method-trace/blob/main/docs/rates.md)\n")
hrefs = re.findall(r'href="([^"]*)"', got["html"])
check("links to pages stay on the site, others go to the files of the release", hrefs == [
    "tables.html#cups", "index.html", "batch.html#tea", "https://github.com/jdaeyun/method-trace/blob/v1.2.3/docs/data.csv",
    "https://example.org/x", "rates.html"], hrefs)
check("the anchors of links are kept to be checked", ("docs/tables.md", "cups") in got["links"]
      and ("docs/batch.md", "tea") in got["links"], got["links"])
def anchors(link):
    return refused(build.check_anchors, {"docs/batch.md": page(f"# Tea\n\n## Two cups\n\n[a]({link})\n")})


check("a link to a heading that is not there stops the build", (anchors("#two-cups"), anchors("#three-cups"))
      == ("", "docs/batch.md: no heading #three-cups in docs/batch.md"), (anchors("#two-cups"), anchors("#three-cups")))
check("a link to a file that is not there stops the build", "does not exist" in refused(page, "[a](nothing.md)\n"))

# --- the text ---
got = page("# Tea\n\nText:\n- one $`a_1 < b`$ `$x`\n  - two\n\n```math\n\\frac{1}{2}\n```\n\n```\n$`not this`$\n```\n\n<script>alert(1)</script>\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
check("formulas are taken out, not those in code", got["formulas"] == [("a_1 < b", False), ("\\frac{1}{2}\n", True)], got["formulas"])
check("a list needs no empty line, and two spaces nest", got["html"].count("<ul>") == 2, got["html"])
check("HTML in a text is shown, not run", "<script" not in got["html"] and "&lt;script&gt;" in got["html"], got["html"])
check("tables", "<th>a</th>" in got["html"] and '<div class="wide"><table>' in got["html"], got["html"])

# --- pictures ---
def pictured(text, files=("docs/cups/red.png",)):
    """render() of a made-up page beside these files"""
    with tempfile.TemporaryDirectory() as tmp:
        root, build.ROOT = build.ROOT, Path(tmp)
        try:
            for f in files:
                (Path(tmp) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / f).write_bytes(b"made up")
            (Path(tmp) / "docs/batch.md").write_text(text, encoding="utf-8")
            return build.render("docs/batch.md", "v1.2.3")
        finally:
            build.ROOT = root


got = pictured("# Tea\n\nA *cup* of\n`tea` & milk.\n\n![A red cup](cups/red.png)\n")
check("a picture of docs/ stays beside the page", got["pictures"] == ["cups/red.png"]
      and '<img src="cups/red.png" alt="A red cup"' in got["html"], got)
check("a picture without words, not in docs/, of another site or not a PNG stops the build", all("the picture" in refused(pictured, f"![{alt}]({src})\n",
      ("docs/cups/red.png", "out.png", "docs/a.svg")) for alt, src in (("", "cups/red.png"), ("x", "../out.png"), ("x", "https://example.org/a.png"), ("x", "a.svg"), ("x", "cups/blue.png"))))
whole = build.page_html("docs/batch.md", got, "release 1.2.3", False, "v1.2.3")
check("a link to the page shows its title, first paragraph and picture", all(f'<meta property="{key}" content="{value}">' in whole for key, value in (
      ("og:title", "Tea"), ("og:description", "A cup of tea &amp; milk."), ("og:url", "https://jdaeyun.github.io/method-trace/batch.html"),
      ("og:image", "https://jdaeyun.github.io/method-trace/cups/red.png"))), whole[:1500])
check("the policy of the page allows pictures of the site only", "; img-src 'self'; base-uri" in whole)
plain = build.page_html("docs/batch.md", page("# Tea\n\nText.\n"), "release 1.2.3", False, "v1.2.3")
check("... and none where there is none", "img-src" not in plain and "og:image" not in plain)

# --- the whole site ---
try:
    build.katex()
except build.BuildError as e:
    if REQUIRED:
        raise
    print(f"skip: the whole site ({e})")
else:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "site"
        build.build(out, "v1.2.3")
        texts = {p.name: p.read_text(encoding="utf-8") for p in out.glob("*.html")}
        check("a page for each text", len(texts) == len(build.SOURCES) and set(texts) == {build.out_name(s) for s in build.SOURCES})
        check("no script in them", not any(re.search(r"<(script|iframe|object)\b", t) for t in texts.values()))
        shown = [src for t in texts.values() for src in re.findall(r'<img[^>]*src="([^"]*)"', t)]
        check("every picture is on the site", shown and all((out / src).is_file() for src in shown), shown)
        asked = {u for t in texts.values() for u in re.findall(r'<link[^>]*href="([^"]*)"', t)}
        check("only styles of the site itself", asked == {"style.css", "katex/katex.min.css"}, asked)
        check("the formulas are set", texts["statistics.html"].count('class="katex"') > 100 and "\0" not in texts["statistics.html"]
              and "katex.min.css" in texts["statistics.html"] and "katex.min.css" not in texts["tables.html"])
        fonts = set(re.findall(r"url\((fonts/[^)]*\.woff2)\)", (out / "katex/katex.min.css").read_text(encoding="utf-8")))
        check("with their fonts", fonts and all((out / "katex" / f).is_file() for f in fonts), len(fonts))
        check("the page says which release it is for", "Written for release 1.2.3." in texts["index.html"])
        lost = [(name, href) for name, t in texts.items() for href in re.findall(r'<a[^>]*href="([^":#]+)["#]', t)
                if not (out / href / "index.html").is_file() and not (out / href).is_file()]
        check("every place a page leads to is there", lost == [], lost[:5])
        check("the annotation page has no task in it", '>null</script>' in (out / "annotate/index.html").read_text(encoding="utf-8"))
        check("the viewer has PDF.js and its licence beside it", all((out / "viewer/pdfjs" / n).is_file()
              for n in ("pdf.min.js", "pdf.worker.min.js", "LICENSE")))
        viewer = (out / "viewer/index.html").read_text(encoding="utf-8")
        check("... and in it, where its worker is under the policy of the page", all(f'id="{n}"' in viewer for n in ("pdf.min.js", "pdf.worker.min.js"))
              and 'id="embedded-data"' not in viewer)
        check("the source of a page is that of the release", "/blob/v1.2.3/docs/rates.md\">docs/rates.md</a></footer>" in texts["rates.html"], texts["rates.html"][-300:])
        check("a folder that is not empty is left alone", "not empty" in refused(build.build, out, "main"))
        check("a formula with a mistake stops the build", "cannot be read" in refused(build.set_formulas, [("\\frac{1", False)]))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
