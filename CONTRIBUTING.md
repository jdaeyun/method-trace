# Contributing

Reports of wrong results, questions and changes are all welcome. MethodTrace is looked after by one person, so an
answer can take some time.

## Ask a question

Open an [issue](https://github.com/jdaeyun/method-trace/issues/new/choose) and choose "Question or idea". The
[documentation](README.md#documentation) lists a page for each task, and you can ask about anything it leaves unclear.

## Report a wrong result

A report needs no code. Choose one of these forms:

- **Wrong judgement**: the tool says a paper reports something it does not, or misses something it does.
- **Wrong reading, or an error**: text, a table or a number of a PDF or XML file comes out wrong, or a command stops.

Two things help most: the DOI or PMC id of the paper, and the place in it (the section, the page or the table).

**Please do not attach papers, and quote no more than the one sentence or cell it is about.** Issues are
public, and most papers may not be copied.

A wrong judgement on one paper is expected: the tool is made for rates over many papers, and
[the rates are corrected](docs/rates.md) for its errors. Reports still matter, because a mistake that comes back in several papers
can be mended.

## Change something

For more than a small correction, open an issue first, so that no work is lost. Then:

1. Install what is needed and run the tests, in a copy of the repository:

       python -m pip install -r requirements.txt
       python tests/run_all.py

2. Make the change. [docs/architecture/](docs/architecture/README.md) says which module does what.
3. Add a test (a change to an old one needs a line in [tests/CHANGED_TESTS.md](tests/CHANGED_TESTS.md)), and a line under "Unreleased" in [CHANGELOG.md](CHANGELOG.md). If a page of `docs/` describes what you changed, change it too.
4. Open a pull request against `main`. GitHub runs the tests on Linux and Windows and in three browsers.

Some rules hold for every change:

- **No text from papers, and no papers.** Test sentences and example papers are made up.
- **A failing test means: fix the code.** If a test itself was wrong, its change needs a reason:
  [Changing a test](docs/architecture/development.md#changing-a-test).
- **No AI in the tool.** The same input gives the same output, and every result can be traced to a rule.
- **No code under the GPL or AGPL**, copied or as a dependency. MethodTrace has the MIT license, and what you send is published under it.

**A change to the rules of a profile** needs more than one paper where it helps. Say on which papers you tried it, and what else it
changed: [how to check a rule change](docs/architecture/development.md#check-a-rule-change-on-your-check-sets). For the definitions
of the items (`annotation/items_transparency.yaml`) please open an issue first: the evaluation rests on them.

**A profile for other items** can stay in a repository of your own: [write your own profile](docs/profiles.md), or [let an AI write the rules and check them by
examples](docs/rules_with_ai.md). Tell us about it in
an issue, if you like.
