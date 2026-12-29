"""Make the made-up papers that tests/viewer_browser.js opens in the viewer.

    python tests/viewer_files.py FOLDER

FOLDER must be new or empty. It gets papers/ (three PDFs and an XML), other/
(what someone else might have: one.pdf under another name, two.pdf with other
contents, no three.pdf), review.json and review.html.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import make_layout_pdf  # noqa: E402


def paper(*back):
    """Two pages; the back matter, [(heading, sentence), ...], is on the second."""
    first = [("text", 72, 760, 14, "Methods"), ("text", 72, 740, 10, "We drank tea with ten people in one town.")]
    second = [("text", 72, 760, 10, "They all liked it.")]
    y = 700
    for heading, sentence in back:
        second += [("text", 72, y, 14, heading), ("text", 72, y - 20, 10, sentence)]
        y -= 80
    return [first, second]


def main(folder):
    papers, other = folder / "papers", folder / "other"
    papers.mkdir(parents=True)
    other.mkdir()
    none = ("Competing interests", "The authors declare no competing interests.")
    make_layout_pdf(papers / "one.pdf", paper(none, ("Funding", "This work was funded by the Tea Board of Smalltown.")))
    make_layout_pdf(papers / "two.pdf", paper(none))
    make_layout_pdf(papers / "three.pdf", paper(("Funding", "This work was funded by the Cup Fund.")))
    (papers / "four.xml").write_text(
        "<article><body><sec><title>Competing interests</title><p>None declared.</p></sec></body></article>",
        encoding="utf-8")
    (other / "my copy.pdf").write_bytes((papers / "one.pdf").read_bytes())
    (other / "two.pdf").write_bytes((papers / "two.pdf").read_bytes() + b"\n% printed today\n")
    cli = [sys.executable, str(ROOT / "src" / "cli.py")]
    subprocess.run([*cli, "batch", "transparency", str(papers), "--out", str(folder / "out")], check=True)
    subprocess.run([*cli, "export", str(folder / "out"), "--out", str(folder / "review.json"),
                    "--html", str(folder / "review.html")], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
