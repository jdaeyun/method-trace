# Let an AI write the rules

The rules of MethodTrace are words and short phrases, much like a search in Embase or PubMed, and, where these are not enough, regular
expressions. You may know the first and not the second. You can then give this page to an AI assistant and let it write the
rules for you.

**The AI writes a file, and does nothing else.** MethodTrace itself contains no AI. It reads your papers with the rules in the file, and gives the
same answer every time. What you have to check is the file, and you can do that without reading a regular expression: by its examples.

## Your part

1. **Write the definitions.** Copy [`examples/i2/`](https://github.com/jdaeyun/method-trace/tree/main/examples/i2) or begin with the two files below.
   In the items file, write for each item what counts (`reported_if`) and what does not (`not_if`). These are decisions of your study: do not leave
   them to the AI.
2. **Write examples.** For each item, write some sentences that must count and some that must not, above all the ones that are easy to get wrong. Make
   them up, in the way papers write. Ten or so for each item is a good start.
3. **Give the AI this page and your items file**, and ask it to write the profile.
4. **Try the examples:**

       methodtrace check my_profile.yaml

   It shows every example that does not come out as you wanted, and why. If you can, let the AI run this command itself. If not,
   paste what it printed.
5. **Ask for the sentences it would miss.** The first rules are often too narrow: they find your examples, and not the other ways to say the same. Ask
   the AI for sentences that its rules miss or count by mistake. Decide for each one whether it counts, add it to your examples, and go back to step
   4.
6. **Read the rule book:** `methodtrace rulebook my_profile.yaml --out my_rulebook.md`. It has your definitions, your examples, and every rule with the
   examples the AI wrote beside it. Ask about each rule that you would not expect.
7. **Try it on some papers**, and read the evidence sentences ([batch.md](batch.md)). For each kind of error, write a new example, and go back to step 3.
8. **Measure it on other papers.** All examples right does not mean that the rules are right on papers: the examples are the cases you
   thought of. Judge a random sample of your study yourself, and let `map` correct the rates ([rates.md](rates.md)).

Keep in mind:

- **Never measure on papers that were used to write the rules**, by you or by the AI. The rules fit those papers too well.
- **Papers are not yours to pass on.** Before you give the text of a paper to an AI service, look at its license and at the terms of the service.
  A made-up sentence with the same problem is enough to mend a rule.
- **Change `version` in the profile whenever a rule changes**, and read all papers of a study again with the same version.
- **Say it in your paper**: that an AI drafted the rules, that you checked them, and how often they were right. Publish the two files with it.

## The two files

`items_sample_size.yaml`, which is yours:

```yaml
version: "1"
items:
- id: sample_size
  label: Sample size explained
  reported_if: The paper says how the number of participants was decided, with a calculation or with another reason.
  not_if: The paper gives the number only, calls it small, or says that no calculation was made.
  match: {dimension: sample_size}
  status: active
  examples:
    counted:
    - We calculated that 120 participants were needed to detect a difference of 5 points.
    - The sample size was based on a power analysis.
    - We stopped recruiting when saturation was reached.
    - {text: All eligible patients of 2019 were included., section: Sample size}
    not_counted:
    - The sample size was 120.
    - The small sample size is a limitation.
    - No sample size calculation was performed.
    - A power analysis was not done.
    - {text: No sample size calculation was made for this small pilot study., section: Sample size}
    - {text: Earlier trials gave a power calculation., part: introduction}
# an item that asks for a number, and not for yes or no
- id: participants
  kind: number
  label: Number of participants
  reported_if: The paper gives the number of people in its study.
  not_if: The paper gives only a planned or a smallest number.
  status: active
  examples:
    counted:
    - {text: The sample size was 120., value: 120}
    - {text: "We had a final sample of 85 patients.", value: 85}
    not_counted:
    - A sample size of at least 50 is often advised.
```

`sample_size.yaml`, which the AI writes:

```yaml
profile_name: "Sample size (example)"
version: "1"
items: items_sample_size.yaml

# the parts of a paper where a sentence counts
include_parts: [abstract, methods, results, discussion, back_matter, other, unknown]

scope_rules:
  lookback_sentences: 0
  lookahead_sentences: 0
  clause_delimiters: [";"]
  negation_window: 6            # words between "no" and the match

negation_pattern: '\b(no|not|never|without)\b'
# after the match, a negation counts only behind such a word ("a power analysis was not done")
negation_after_needs: '\b(was|were|is|are|been|did|does|had|has|have|could)\s+$'

# pieces that several patterns name as {{name}}
shared_patterns:
  # "sample size", "number of participants"
  size: ['sample\s+sizes?', 'number\s+of\s+(participants|patients)']

dimensions:
  sample_size:
    # a calculation, by its name
    - name: Calculation named
      phrases: [power analys*, power/size calculation*]
    # the calculation or the reason itself
    - name: Reason given
      pattern:
        # "120 participants were needed to detect a difference"
        - '\b(needed|required|necessary)\b[^.]{0,40}\bto\s+(detect|show)\b'
        # "the sample size was based on" (not "the sample size was 120")
        - '\b({{size}})\s+(was|were)\s+(based\s+on|calculated|chosen|determined)\b'
        # "saturation was reached"
        - '\bsaturation\s+(was|had\s+been)\s+reached\b'
    # a section of this name, whatever its words
    - name: Section on the sample size
      sections: '\bsample\s+size\b'
      pattern: '.+'             # the sentence as a whole
      unless:
        # "the sample size was 120"
        - '\b({{size}})\s+(was|were)\s+\d'

# numbers: an entry for each item with `kind: number`, named as its id
values:
  - name: participants
    phrases: [sample size*, final sample, number of participants]
    window: 4                   # words between the name and the number
    per_paper:
      take: first
      order: [abstract, results, methods]
```

## For the AI: how to write a profile

Everything from here on is written for the AI.

**Your task.** You get an items file with definitions and examples. Write one profile (the second file) for all its active items: a dimension for the
`match` of each yes / no item, and an entry of `values` for each item with `kind: number`. Its `items` names the user's file. It makes every example
come out as wanted, and does the same with other sentences of the same meaning in papers the user has not shown you.

**Keep to these rules:**

1. Do not change the definitions or the examples in the items file to make a rule fit. If a definition is unclear, or two examples contradict each
   other, ask the user. You may propose more examples; the user decides.
2. Write for the meaning and not for the example. A rule that holds the whole example sentence is useless. Think of the other ways in which papers say
   the same thing (other words for the people, the thing and the action, active and passive, the noun and the verb), and of sentences with the same
   words and another meaning.
3. Use `phrases` where they are enough, and a `pattern` only where they are not. The user can read a phrase.
4. Write every pattern with more than one alternative as a list, one alternative on a line. Above each one, write a comment that begins with a short
   example in double quotes. Where it helps, add one that must not be found: `# "was based on" (not "was 120")`. `methodtrace check` tries these
   examples too. A comment that is not an example must not begin with a quote, nor have one right after a colon.
5. Put a piece that several patterns need under `shared_patterns`, and name it as `{{name}}`. Put it in brackets when it has several alternatives: `({{name}})`.
6. Run `methodtrace check my_profile.yaml`, or ask the user to run it and to paste the output. Go on until it reports no `NG`. To see what the profile
   makes of one more sentence: `methodtrace phrase --profile my_profile.yaml --try "The sentence." --part methods --section "Sample size"`.
7. If an example cannot be met without breaking others, say so, and leave it wrong. Do not write a rule for that one sentence.
8. Say at the end which sentences you expect the rules to miss, and which they may count by mistake.

**How a sentence is judged.** The paper is split into sentences. An item is found when at least one sentence, in a part that counts, matches an entry
of its dimension, is not stopped by a condition of that entry, and is not negated. It is negated when a word of `negation_pattern` stands in the same
clause, before or after the match, with at most `negation_window` words between them. After the match, `negation_after_needs` says which word must
come just before it ("was not done"). A clause ends at one of the `clause_delimiters`. A "not" inside the match negates it too: where it belongs to
the meaning ("did not know the group"), give the entry `ignore_negation: true`. `unless` and `unless_phrases` look at the whole sentence.

**An entry of a dimension** has a `name`, `phrases` or a `pattern` or both, and any of the other keys:

| Key | Meaning |
|---|---|
| `phrases` | phrases to find, a list |
| `pattern` | a regular expression (Python, case ignored), or a list of alternatives; with or instead of `phrases` |
| `unless`, `unless_phrases` | no hit if the sentence has this |
| `near`, `near_phrases` | a hit only if this is in the sentence, in the title of its section, or within `lookback_sentences` before and `lookahead_sentences` after it |
| `sections`, `not_sections` | only, or never, in a section whose title matches |
| `parts`, `not_parts` | only, or never, in these parts of the paper |
| `case_sensitive: true` | for acronyms that are also words (`CARE`) |
| `ignore_negation: true` | for items where "none" is an answer too ("no competing interests") |

The parts are `title`, `abstract`, `keywords`, `introduction`, `methods`, `results`, `discussion`, `back_matter` (funding, declarations,
acknowledgements), `references`, `tables_figures`, `other` and `unknown`.

**Phrases:**

| Written | Finds |
|---|---|
| `power analys*` | any ending: analysis, analyses |
| `line by line` | spaces or hyphens: line-by-line |
| `power/size calculation` | either word |
| `[the] sample size` | with or without the word |
| `sample size ... calculated` | up to 5 words between, in this order; `...2` for up to 2 |

**Regular expressions:**

- Write them in single quotes, so that YAML leaves the `\` alone. Use `\b` at the edge of a word and `\s+` for a space: a line can break there.
- Let a gap stop at the end of the sentence and limit its length: `[^.]{0,80}`, and not `.*`.
- To count every sentence of a section, write `sections` and `pattern: '.+'`. With `'\w'` each letter is a match of its own, and a negation stops only those near it.
- Do not nest repeats, as in `(\w+\s*)+`: they can take for ever on a long sentence. `(\w+\s+){0,3}` is fine.
- Do not copy patterns from other tools. Their licenses may not allow it.

**Numbers.** An entry of `values` has a `name` (the id of the item), and `phrases` or a `pattern` for the words before the number, not for the number itself
(so the example in a comment there is the words alone). MethodTrace takes the first
number after these words in the same clause, with at most `window` words between them. In a table, it takes the cells whose column or row has the words.

- A number that stands before its name ("a 45% response rate") is not found. Say so to the user.
- There is no `unless` and no negation here. Leave out other meanings by the words of the name, or with `parts` and `not_parts`.
- Cut-offs ("at least 50", "above 50", "> 50") and ranges ("20 to 60") do not count, whatever the pattern.
- An item with `kind: number` needs `per_paper` in its entry: it chooses one number for each paper: `take` is `first`, `median`, `smallest` or `largest`; `order` lists the parts that count, the first
  one first; `within: [0, 100]` leaves out numbers outside a range.

More on numbers: [tables.md](tables.md#values-valuescsv).

**More options**: [profiles.md](profiles.md). A larger profile written in this way is
[`transparency.yaml`](https://github.com/jdaeyun/method-trace/blob/main/config/profiles/transparency.yaml).

## What `check` tries, and what it does not

- The `examples` of an item go through the whole profile, as if the text were all there is in a paper. `part` is the part it stands in, and `section`
  the title above it. An example with neither is tried in every part that the profile reads, and counts if it counts in one.
- The examples in a comment are tried only on the one pattern or phrase below the comment, without its `unless`, its `near` and the negation. So
  `(not "assessors were not blinded")` is reported when the pattern finds these words, although the sentence does not count.
- It does not try tables, nor citations found through the reference list.

It ends with exit status 1 if an example does not come out as wanted, so it can stand in a test of your own repository.
