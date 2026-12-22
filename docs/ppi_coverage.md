# Coverage of the PPI++ rates: a simulation on a development sample

`make_map --ppi` corrects the tool's rate of each item with a random
sample of papers judged by hand (prediction-powered inference, PPI++;
the formulas are in [statistics.md](statistics.md), the options in
[architecture/outputs.md](architecture/outputs.md)). This page checks how often its 95%
interval holds the true rate, and how much narrower it is than the
interval from the judged papers alone, on a sample where every paper has
a reference value.

**These numbers are optimistic.** The sample is the development sample
of the transparency profile: its rules were written and revised on these
same papers, so the tool agrees with the reference better here than it
will on new papers. A tool that agrees less gives a smaller lambda (the weight PPI++
gives the tool's values: the `lambda` column of `rates_ppi.csv`) and a
width ratio nearer 1 (never above it in expectation); the coverage of
the interval does not rest on the tool being good. Results on new
papers (a blind sample) are not yet available.

## Data and method

- Papers: the 2023 sample labelled for rtransparency
  (https://github.com/choxos/rtransparency, `data-raw/benchmark/`:
  `labels_2023_sample.csv` for coi, fund, reg, data, code and
  `labels_oa_reporting.csv` for the reporting guideline), English papers
  only (954 of 1000 by the article's declared language; 911 with a PDF).
  The labels were made by that package's maintainer; those for coi, fund
  and data were reconciled against that package's detector. The label
  definitions differ from ours in places (for example a "no funding"
  statement), which lowers the tool's agreement but not the validity of
  the coverage check: the truth is simply the label.
- Tool: MethodTrace 0.2.1 (transparency profile 0.2.0), run on the
  JATS XML and, separately, on the PDF of each paper. The intervals are
  those of `src/ppi.py` with the variance floor for a judged sample
  without disagreements (see below).
- For each item and n: 2000 repetitions; each judges n papers drawn at
  random without replacement and keeps only the tool's value for the
  others. The "true rate" is the share of all the papers with the label.
  Seed 20261220. Reproduce with

      python evaluation/ppi_coverage.py TABLE REFERENCE --seed 20261220

  where TABLE is the batch run's `paper_item_table.csv` and REFERENCE a
  CSV of the labels with the same paper_id and item columns.
- The intervals are for the population the papers come from, with no
  finite-population correction: when n is a large share of the sample
  (200 of 954), coverage runs above 95%.

## Results: XML

| item | n | true rate | tool rate | sample alone: coverage / width | PPI++: coverage / width | PPI++ bias | width ratio |
|---|---|---|---|---|---|---|---|
| coi | 25 | 0.932 | 0.937 | 0.993 / 0.176 | 1.000 / 0.139 | +0.015 | 0.79 |
| coi | 50 | 0.932 | 0.937 | 0.884 / 0.129 | 0.962 / 0.086 | +0.009 | 0.66 |
| coi | 100 | 0.932 | 0.937 | 0.920 / 0.097 | 0.941 / 0.056 | +0.005 | 0.58 |
| coi | 200 | 0.932 | 0.937 | 0.948 / 0.070 | 0.974 / 0.043 | +0.003 | 0.62 |
| fund | 25 | 0.547 | 0.532 | 0.961 / 0.390 | 0.973 / 0.202 | +0.004 | 0.52 |
| fund | 50 | 0.547 | 0.532 | 0.929 / 0.276 | 0.969 / 0.140 | +0.001 | 0.51 |
| fund | 100 | 0.547 | 0.532 | 0.961 / 0.195 | 0.986 / 0.108 | +0.001 | 0.55 |
| fund | 200 | 0.547 | 0.532 | 0.969 / 0.138 | 0.995 / 0.086 | +0.000 | 0.62 |
| reg | 25 | 0.054 | 0.068 | 0.999 / 0.159 | 1.000 / 0.130 | -0.015 | 0.82 |
| reg | 50 | 0.054 | 0.068 | 0.998 / 0.114 | 0.993 / 0.079 | -0.008 | 0.69 |
| reg | 100 | 0.054 | 0.068 | 0.919 / 0.086 | 0.931 / 0.055 | -0.005 | 0.64 |
| reg | 200 | 0.054 | 0.068 | 0.948 / 0.063 | 0.970 / 0.042 | -0.003 | 0.67 |
| data | 25 | 0.123 | 0.146 | 0.864 / 0.237 | 0.911 / 0.164 | -0.016 | 0.69 |
| data | 50 | 0.123 | 0.146 | 0.958 / 0.180 | 0.932 / 0.114 | -0.009 | 0.64 |
| data | 100 | 0.123 | 0.146 | 0.947 / 0.128 | 0.960 / 0.084 | -0.005 | 0.65 |
| data | 200 | 0.123 | 0.146 | 0.967 / 0.091 | 0.983 / 0.064 | -0.002 | 0.70 |
| code | 25 | 0.035 | 0.033 | 0.999 / 0.145 | 1.000 / 0.122 | -0.014 | 0.84 |
| code | 50 | 0.035 | 0.033 | 0.998 / 0.090 | 1.000 / 0.071 | -0.008 | 0.79 |
| code | 100 | 0.035 | 0.033 | 0.898 / 0.066 | 0.977 / 0.045 | -0.004 | 0.68 |
| code | 200 | 0.035 | 0.033 | 0.942 / 0.050 | 0.958 / 0.031 | -0.003 | 0.63 |
| reporting | 25 | 0.063 | 0.070 | 0.995 / 0.171 | 1.000 / 0.136 | -0.015 | 0.80 |
| reporting | 50 | 0.063 | 0.070 | 0.866 / 0.124 | 0.948 / 0.080 | -0.009 | 0.65 |
| reporting | 100 | 0.063 | 0.070 | 0.958 / 0.093 | 0.960 / 0.051 | -0.005 | 0.55 |
| reporting | 200 | 0.063 | 0.070 | 0.952 / 0.067 | 0.976 / 0.039 | -0.003 | 0.58 |

Coverage of the sample-alone interval (normal) is shown for comparison;
width ratio = PPI++ width / sample-alone width (0.5: the sample alone
would need about four times as many judged papers for the same width).

PPI++ bias is the mean PPI++ rate minus the true rate. It is not zero,
for two reasons that both fade as n grows. First, when every judged
paper has the same reference value, lambda is 0 and the rate is the
sample's own rate (0 or 1); with 25 judged papers this happens often for
rare and near-universal items and gives most of the bias (for code at
n = 25, all of it). Second, lambda is estimated from the same judged papers
whose errors it corrects, which leaves a bias of order 1/n: it about
halves each time n doubles. Its sign follows the rate: negative for rare
items, positive for near-universal ones (coi), near 0 for a rate near
0.5 (fund). From n = 100 it is about 0.005 or less.

## Results: PDF (n = 50 and 100)

| item | n | true rate | tool rate | sample alone: coverage / width | PPI++: coverage / width | PPI++ bias | width ratio |
|---|---|---|---|---|---|---|---|
| coi | 50 | 0.934 | 0.928 | 0.874 / 0.127 | 0.916 / 0.088 | +0.008 | 0.70 |
| coi | 100 | 0.934 | 0.928 | 0.904 / 0.095 | 0.944 / 0.063 | +0.005 | 0.67 |
| fund | 50 | 0.565 | 0.517 | 0.946 / 0.275 | 0.958 / 0.156 | -0.001 | 0.57 |
| fund | 100 | 0.565 | 0.517 | 0.961 / 0.194 | 0.975 / 0.119 | +0.001 | 0.61 |
| reg | 50 | 0.053 | 0.068 | 0.998 / 0.112 | 0.994 / 0.079 | -0.009 | 0.71 |
| reg | 100 | 0.053 | 0.068 | 0.902 / 0.084 | 0.922 / 0.055 | -0.006 | 0.66 |
| data | 50 | 0.128 | 0.149 | 0.907 / 0.182 | 0.934 / 0.120 | -0.008 | 0.66 |
| data | 100 | 0.128 | 0.149 | 0.954 / 0.130 | 0.953 / 0.088 | -0.005 | 0.68 |
| code | 50 | 0.036 | 0.032 | 0.999 / 0.092 | 1.000 / 0.072 | -0.008 | 0.79 |
| code | 100 | 0.036 | 0.032 | 0.913 / 0.068 | 0.965 / 0.047 | -0.005 | 0.69 |
| reporting | 50 | 0.061 | 0.068 | 0.865 / 0.123 | 0.948 / 0.081 | -0.008 | 0.66 |
| reporting | 100 | 0.061 | 0.068 | 0.960 / 0.093 | 0.962 / 0.052 | -0.005 | 0.56 |

The tool's own rate of fund on PDFs (0.517) is well below the true rate
(0.565): read alone, it would be biased. PPI++ removes that bias.

## What this shows, and what changed

- With 100 judged papers PPI++ held the true rate about as often as the
  95% interval of the judged papers alone (coverage 0.92-0.99), with an
  interval 0.55 to 0.69 times as wide.
- In 0.1.x, a judged sample with no positive paper (common for a rare
  item with 25-50 judged papers) gave an interval of no width, and the
  coverage of code at n = 25 was 0.59. Such intervals are now the
  sample's Wilson interval.
- A judged sample in which the tool and the reference never disagree
  (common for an accurate tool with 25-100 judged papers) made the
  variance of the correction term about 0, and the interval too narrow:
  coverage 0.89 for coi at n = 50 and 0.90 for code at n = 100. The
  variance of the correction term now has a floor of 1/n^2 in that case,
  the variance one disagreement among n papers gives with lambda = 1, so a
  sample with no disagreement and one with a single disagreement get
  about the same width. The floor is of order 1/n^2 against a variance of
  order 1/n and applies less often as n grows (a tool with any error has
  disagreements in a large sample), so the interval's large-sample
  behaviour is unchanged. Coverage rose to 0.96 (coi, n = 50) and 0.98
  (code, n = 100); widths at n = 25-50 rose (width ratio up to 0.84).
  `make_map` says so in the note column. The floor was set after this
  simulation was seen, so the coverage here is not an independent check
  of it.
- With few positive (or negative) papers in the judged sample and some
  disagreements, normal intervals can still be too narrow (coverage
  0.91-0.93 for data at n = 25-50 and reg at n = 100). `make_map` notes
  groups with fewer than five judged papers with (or without) the item.
