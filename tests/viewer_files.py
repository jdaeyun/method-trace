"""Make the made-up papers that tests/viewer_browser.js opens in the viewer.

    python tests/viewer_files.py FOLDER

FOLDER must be new or empty. It gets papers/ (three PDFs and an XML), other/
(what someone else might have: one.pdf under another name, two.pdf with other
contents, no three.pdf), review.json and review.html, with the tables.
three.pdf has a table printed sideways.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import make_layout_pdf  # noqa: E402


def paper(*back, below=()):
    """Two pages; the back matter, [(heading, sentence), ...], is on the
    second, with what is given as below."""
    first = [("text", 72, 760, 14, "Methods"), ("text", 72, 740, 10, "We drank tea with ten people in one town.")]
    second = [("text", 72, 760, 10, "They all liked it.")]
    y = 700
    for heading, sentence in back:
        second += [("text", 72, y, 14, heading), ("text", 72, y - 20, 10, sentence)]
        y -= 80
    return [first, second + list(below)]


# (row, column, text); the first column names the rows
TABLE = [(0, 0, "Drink"), (0, 1, "Cups"), (0, 2, "Mean (SD)"), (1, 0, "Black tea"), (1, 1, "120"), (1, 2, "3.1 (0.4)"),
         (2, 0, "Green tea"), (2, 1, "45"), (2, 2, "2.6 (0.3)"), (3, 0, "Water"), (3, 1, "17"), (3, 2, "1.9 (0.2)")]


def upright(top):
    """The table on a page, its caption at this height."""
    return ([("text", 72, top, 10, "Table 1. What the ten people drank.")]
            + [("rect", 72, top - y, 300, 0) for y in (8, 26, 80)]
            + [("text", 76 + 110 * col, top - 20 - 18 * row, 9, text) for row, col, text in TABLE])


def sideways():
    """A page with the table turned by 90 degrees, to be read from the right."""
    def text(x, y, size, words):
        return ("raw", f"BT /F1 {size} Tf 0 1 -1 0 {x} {y} Tm ({words.replace('(', chr(92) + '(').replace(')', chr(92) + ')')}) Tj ET")
    return ([text(100, 200, 10, "Table 1. What the ten people drank.")]
            + [("rect", 100 + x, 200, 0, 300) for x in (8, 26, 80)]
            + [text(120 + 18 * row, 204 + 110 * col, 9, words) for row, col, words in TABLE])


def main(folder):
    papers, other = folder / "papers", folder / "other"
    papers.mkdir(parents=True)
    other.mkdir()
    none = ("Competing interests", "The authors declare no competing interests.")
    make_layout_pdf(papers / "one.pdf", paper(none, ("Funding", "This work was funded by the Tea Board of Smalltown."),
                                           below=upright(400)))
    make_layout_pdf(papers / "two.pdf", paper(none))
    make_layout_pdf(papers / "three.pdf", paper(("Funding", "This work was funded by the Cup Fund.")) + [sideways()])
    (papers / "four.xml").write_text(
        "<article><body><sec><title>Competing interests</title><p>None declared.</p></sec>"
        "<sec><title>Results</title><table-wrap><label>Table 1</label><caption><p>Cups.</p></caption><table>"
        "<tr><th>Drink</th><th>Cups</th></tr><tr><td>Tea</td><td>12</td></tr></table></table-wrap></sec></body></article>",
        encoding="utf-8")
    (other / "my copy.pdf").write_bytes((papers / "one.pdf").read_bytes())
    (other / "two.pdf").write_bytes((papers / "two.pdf").read_bytes() + b"\n% printed today\n")
    cli = [sys.executable, str(ROOT / "src" / "cli.py")]
    subprocess.run([*cli, "batch", "transparency", str(papers), "--tables", "--out", str(folder / "out")], check=True)
    subprocess.run([*cli, "export", str(folder / "out"), "--out", str(folder / "review.json"),
                    "--html", str(folder / "review.html"), "--tables"], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
