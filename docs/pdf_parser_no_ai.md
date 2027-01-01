# I used AI to write a PDF parser that uses no AI

MethodTrace reads PDFs of research papers and gives you the text, the sections, and the tables. There is no model inside: no neural network, no LLM, no GPU. It looks for white space, compares font sizes, and applies a lot of small rules. It takes about half a second per paper on one CPU core.

An AI wrote the code. I chose what to build, how to test it, and what to throw away.

I started with a smaller goal. I wanted a tool that could tell what papers on qualitative research report about their methods. I decided against an LLM: the answers can change from run to run, and the cost adds up over many papers. So I went with rules, and it was a hard road.

Then I found an answer key (more on that below). Now I could check every rule against it, and the output became fairly accurate. So I changed course. Instead of one kind of paper, I went for whole research papers with the usual layout: introduction, methods, results, and discussion.

## What it does

Here is a page from a made-up paper. It has two columns, and a table with no vertical lines and a two-row header. Many real papers look like this.

![A made-up paper: two columns of text above a table with a two-row header](pdf_parser_no_ai/page.png)

```bash
pip install methodtrace
methodtrace parse paper.pdf --out - --format md
```

This is the table it writes:

```text
| Outcome | Tea (n = 120) / Mean | Tea (n = 120) / SD | Water (n = 120) / Mean | Water (n = 120) / SD | P value |
| --- | --- | --- | --- | --- | --- |
| Sleep, hours |  |  |  |  |  |
| All workers | 6.9 | 0.8 | 6.6 | 0.9 | 0.007 |
| Under 6 h at start | 6.3 | 0.7 | 5.8 | 0.8 | 0.002 |
| Change in score | -1.4 | 2.1 | -0.6 | 2.0 | 0.003 |
```

The JSON output gives each cell with its column heading, row label, and row group. So `6.9` comes with "Sleep, hours", "All workers", "Tea (n = 120) / Mean".

## The parts are old

None of the ideas are new.

- **Table columns:** find the vertical strips of the table that almost no text covers. Those are the gaps between columns.
- **Table rows:** look at the distance between lines, and at the horizontal rules.
- **Numbered headings:** "2. Methods" is a heading, but "2. Turn off the lamp" may be an item in a list. The tool collects every numbered line and uses dynamic programming to pick the best chain: 1, 2, 2.1, 2.2, 3, and so on.
- **Broken symbols:** some PDFs do not say which character a minus or a "≤" is. So the tool draws that one character and looks at its shape with simple rules: one bar is a minus, two bars are an equals sign. Yes, this is character recognition from an old textbook. It knows nine math signs, and that is all.
- **Everything else:** medians, quartiles, regular expressions, and many small rules.

"Many" is not a figure of speech. The PDF and table code is about 13,000 lines of Python, and most of it deals with special cases. If you hoped for one elegant algorithm, I am sorry.

## How it compares

Many open-access papers come as both a PDF and an XML file tagged by the publisher. That gives you an answer key. I took 200 research articles, read the PDFs with four tools, and compared the results with the XML.

| | MethodTrace | Docling | PyMuPDF4LLM | GROBID |
|---|---|---|---|---|
| Mean time per paper, no GPU | **0.5 s** | 18.6 s | 4.5 s | 2.1 s |
| Table cells found | **96%** | 85% | 90% | 47% |
| Table cells that are right | **94%** | 87% | 85% | 80% |
| Tables with the right grid | **81%** | 74% | 71% | 31% |
| Headings found | **95%** | 82% | 80% | 80% |
| Headings that are right | 82% | 82% | 82% | **88%** |

"The right grid" means that at least 90% of the cells that are neighbors in the XML are also neighbors in the output. Times are from 20 of the papers, on a 4-core cloud machine: MethodTrace used one core, the others up to four.

Please read this table with care:

- **I made the test, and I made one of the tools.** The measures are my own, and they may favor MethodTrace.
- **My early version lost.** Release 0.3.0 got the grid right in 68% of the tables, and Docling got 73%. I then worked on tables, using other papers. I wrote no rules from the 200 papers, but I did know the scores. So this is not a blind test.
- **About half of the grid difference from Docling comes from tables printed sideways.** On upright tables alone, the difference is within the margin of error.
- **The other tools do things that mine cannot.** Docling reads scans and Word files, and it is faster with a GPU. GROBID is made for references, and tables are a side job for it.

The [full comparison](pdf_tools.md) has the intervals, the versions, and the list of papers.

## Outside medicine, try Docling first

My rules were written on medical papers, so I ran the same kind of test on 100 papers from arXiv: computer science, math, physics, statistics, economics, and a few neighbors. This time the answer key was the LaTeX source.

| | MethodTrace | Docling | PyMuPDF4LLM | GROBID |
|---|---|---|---|---|
| Table cells found | 85% | 85% | **93%** | 35% |
| Table cells that are right | **96%** | 91% | 86% | 75% |
| Tables with the right grid | **78%** | 76% | 68% | 7% |
| Headings found | 89% | **93%** | 89% | 89% |
| Headings that are right | 93% | **97%** | 96% | 92% |

Docling is better at headings, and it does not need a caption to find a table. My tool does, most of the time. Our difference in the grid is well within the margin of error. My tool also reports "Theorem 1." and "Proof." as headings. I did not count those here; if they count as wrong, my 93% drops to 78%, and Docling's 97% to 95%.

So if your papers are not in PubMed Central and you want the structure right, take Docling. I would still use my tool when the numbers in the tables matter most, or when there are very many papers and no GPU. One more thing to know: I had improved my rules on other arXiv papers before this test, and the other tools did not get that chance. [The details are here](pdf_tools_arxiv.md).

## If the parts are old, why now?

I don't think the algorithms were the hard part. The hard part was the work around them.

A rule that fixes one table often breaks two others. So every new rule has to be tested on hundreds of papers, and thrown away if it does not help. Nobody can keep that up by hand. I suspect this is one reason why so much of the field moved from rules to models: the rules did not stop working, but people ran out of patience.

I left the coding and the test runs to an AI. That made each try cheap, and it also changed how I felt about failure. When you have spent a weekend on a rule, it is hard to delete it. I had not spent a weekend on any of them. There was no sunk cost, so I could just try the next one.

Many ideas that sounded good did not survive:

- **A different reading order.** Recursive XY-cut is a classic way to order the blocks on a page. It made about as many papers better as worse, so it is off by default.
- **Even spacing.** Columns in a table should be evenly spaced, right? They are not.
- **Capital letters.** A label that starts with a capital should start a new row. But labels that ran over several lines got cut into pieces.
- **Colored boxes.** Using the edges of shaded boxes to find columns helped one table.
- **Labels cut in two by a narrow column.** I tried 14 ways to join them. Each one did nothing or made more tables worse.

The failed ideas are written down in the [design notes](architecture/README.md), next to the rules that stayed. The AI was good at writing the next rule. The answer key was what told me to delete it.

## What I learned about working with an AI

- **Say what it must not do, and say it first.** Without limits, it runs off and builds things you never asked for. One of my rules from the start: no LLM in the core.
- **Keep its writing honest, too.** It likes to boast in the documentation. My rule for the README is to claim only what has been shown.
- **Write many tests, and don't let it move the goalposts.** When a test fails, the code has to change, not the expected value. If a test really has to change, the change goes on [a public list](../tests/CHANGED_TESTS.md) with a reason. A pull request without the reason fails.
- **The design is yours. Don't let go of it.**

## Why not just use a model?

For many jobs, you should. But rules have a few advantages:

- The same file gives the same output every time.
- When a table comes out wrong, you can find the rule that did it.
- It runs on an ordinary laptop, and the papers never leave it.
- It is small enough to use as a first step before an LLM.

## What it cannot do

- **No scans.** The PDF must have real text in it. Knowing nine math signs by their shape does not count as OCR.
- **No math.** It records where a formula is, not what it says.
- **Research papers in English only.** I have not measured anything else.
- **Some tables come out wrong.** In both tests, about one table in five did not get the right grid. In a larger set of medical papers, about one in twenty was badly broken. The tool marks tables that look doubtful, but it does not catch them all. Check important numbers against the PDF.
- **If you can get the XML, use the XML.** MethodTrace reads that too (JATS, the format of PubMed Central).

## Try to break it

It is MIT licensed: [github.com/jdaeyun/method-trace](https://github.com/jdaeyun/method-trace)

The most useful thing you can send me is a paper that it reads badly. A DOI and a table number in an [issue](https://github.com/jdaeyun/method-trace/issues) are enough.

*Dae Yun Jeong, January 2027. Written for release 0.9.2.*
