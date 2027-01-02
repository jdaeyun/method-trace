"""Make 600 made-up papers for the worked example (docs/worked_example.md),
together with the truth about each.

    python make_papers.py OUT

writes to the new or empty folder OUT:

    papers/p001.xml ...   short papers as JATS XML, 300 of 2015 and 300 of 2025
    truth.csv             paper_id, year and, for each item, 1 if the paper
                          reports it, else 0

No paper, author, funder or number is real. Each item is present with a chance
set below (SHARE), and is then said in usual words or, more rarely, in
words that rules are likely to miss; some papers that do not report it say
something close to it. The shares and the errors say nothing about real papers.
The same seed gives the same papers. Standard library only.
"""
import csv
import random
import sys
from pathlib import Path
from xml.sax.saxutils import escape

SEED = 2027
PER_YEAR = 300
ITEMS = ["coi", "fund", "reg", "data", "code", "reporting"]
# chance that a paper of the year reports the item
SHARE = {
    2015: dict(coi=0.70, fund=0.60, reg=0.05, data=0.20, code=0.02, reporting=0.05),
    2025: dict(coi=0.95, fund=0.65, reg=0.12, data=0.50, code=0.15, reporting=0.20),
}
UNUSUAL = 0.25      # of the papers that report an item: said in unusual words
CLOSE = 0.15        # of the papers that do not: something close to it is said

# item -> (heading of its statement, or None for the Methods,
#          usual words, unusual words, close to it but not reported)
SAYS = {
    "coi": ("Competing interests",
            ["The authors declare no competing interests.", "AB has received fees from a maker of lamps. CD declares no conflict of interest."],
            ["None of us stands to gain from what is written here."],
            []),
    "fund": ("Funding",
             ["This study was funded by the Foundation for Everyday Life (grant number 0000).", "This work was supported by a grant from the Ministry of Small Things."],
             ["The Foundation for Everyday Life paid the wages of two of us while we did this work."],
             ["This research received no external funding."]),
    "reg": (None,
            ["The protocol of this study was registered at the Open Science Framework before the first visit."],
            ["Before the first visit we lodged our plan with a public registry, where it can still be read."],
            ["The study was not registered."]),
    "data": ("Data availability",
             ["The data of this study are available in Zenodo at https://doi.org/10.5281/zenodo.0000000.",
              "All data generated in this study are included in the article and its supplementary files."],
             ["Every answer we were given can be read in Table S1.", "Whoever wants to repeat our sums finds the numbers in Additional file 2."],
             ["The data are available in a public repository.", "The data are available from the corresponding author on reasonable request."]),
    "code": ("Code availability",
             ["The analysis code is available at https://github.com/example/example."],
             ["What we typed to get the figures is printed in Appendix B."],
             ["The analysis code is available from the authors on request."]),
    "reporting": (None,
                  ["We followed the STROBE statement in reporting this study."],
                  ["This report has every point that STROBE asks for."],
                  []),
}
TOPICS = ["sleep after late shifts", "walking to school", "meals eaten alone", "noise in open offices", "gardens on roofs",
          "waiting at bus stops", "reading before bed", "stairs and lifts", "music at work", "light in winter"]
PLACES = ["a small town", "two villages", "a harbour city", "a suburb", "three housing blocks"]


def make_paper(rng, year):
    """(XML, {item: 1 / 0}) of one paper."""
    truth, methods, back = {}, [], []
    for item in ITEMS:
        heading, usual, unusual, close = SAYS[item]
        truth[item] = int(rng.random() < SHARE[year][item])
        if truth[item]:
            words = rng.choice(unusual if rng.random() < UNUSUAL else usual)
        elif close and rng.random() < CLOSE:
            words = rng.choice(close)
        else:
            continue
        if heading is None:
            methods.append(words)
        else:
            back.append((heading, words))
    topic, place, n = rng.choice(TOPICS), rng.choice(PLACES), rng.randint(40, 400)
    body = [("intro", "Introduction", f"Little is known about {topic}. We asked people in {place}."),
            ("methods", "Methods", " ".join([f"We sent a questionnaire to {n} adults in {place} and counted their answers."] + methods)),
            ("results", "Results", f"Of the {n} adults, {rng.randint(20, n)} answered."),
            ("discussion", "Discussion", f"Our answers on {topic} come from one place only.")]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           "<!-- A made-up paper written for the MethodTrace example (not a real study). -->",
           '<article article-type="research-article" xml:lang="en">',
           f"<front><article-meta><title-group><article-title>A made-up study of {escape(topic)}</article-title></title-group>"
           f"<pub-date><year>{year}</year></pub-date></article-meta></front>", "<body>"]
    xml += [f'<sec sec-type="{kind}"><title>{title}</title><p>{escape(text)}</p></sec>' for kind, title, text in body]
    xml += ["</body>", "<back>"] + [f"<sec><title>{title}</title><p>{escape(text)}</p></sec>" for title, text in back]
    return "\n".join(xml + ["</back>", "</article>", ""]), truth


def make(out):
    """Write the papers and truth.csv to OUT; the number of papers."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(f"{out} is there already and not empty: give a new folder.")
    (out / "papers").mkdir(parents=True)
    rng = random.Random(SEED)
    years = [year for year in SHARE for _ in range(PER_YEAR)]
    rng.shuffle(years)
    rows = []
    for k, year in enumerate(years, 1):
        paper_id = f"p{k:03d}"
        xml, truth = make_paper(rng, year)
        (out / "papers" / f"{paper_id}.xml").write_text(xml, encoding="utf-8")
        rows.append(dict(paper_id=paper_id, year=year, **truth))
    with open(out / "truth.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(years)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    print(f"{make(sys.argv[1])} made-up papers in {sys.argv[1]}")
