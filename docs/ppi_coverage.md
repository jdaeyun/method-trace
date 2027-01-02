# Coverage of the PPI++ rates: a simulation on a development sample

`methodtrace map --reference` corrects the tool's rate of each item with a random
sample of papers judged by hand (prediction-powered inference, PPI++;
the formulas are in [statistics.md](statistics.md), the options in
[architecture/outputs.md](architecture/outputs.md)). This page checks how often its 95%
interval holds the true rate, and how much narrower it is than the
interval from the judged papers alone, on a sample where every paper has
a reference value.

**These numbers are optimistic.** The sample is the development sample
of the transparency profile: its rules were written and revised on these
same papers, and much of the PDF reading was improved on them, so the
tool agrees with the reference better here than it will on new papers. A tool that agrees less gives a smaller lambda (the weight PPI++
gives the tool's values: the `lambda` column of `rates_ppi.csv`) and a
width ratio nearer 1 (never above it in expectation); the coverage of
the interval does not rest on the tool being good. Results on new
papers (a blind sample) are not yet available.

## Data and method

- Papers: the 2023 sample labelled for rtransparency
  (https://github.com/choxos/rtransparency, `data-raw/benchmark/`:
  `labels_2023_sample.csv` for coi, fund, reg, data, code and
  `labels_oa_reporting.csv` for the reporting guideline; version 1.2.0,
  commit 7197498), English papers
  only (954 of 1000 by the article's declared language; 911 with a PDF).
  The labels were made by that package's maintainer; those for coi, fund
  and data were reconciled against that package's detector. Its
  definitions have the same meaning as ours, but some labels do not
  follow them: for example, some papers that only say they had no funding
  are labelled as funded. The labels are used as they are. Such labels
  lower the tool's agreement but not the validity of the coverage check:
  the truth is simply the label.
- Tool: MethodTrace 0.8.0 (transparency profile 0.3.0; 0.10.0 gives the same
  judgements on all these papers but for Funding in two of the PDFs, and has the
  same formulas for these rates), run on the
  JATS XML and, separately, on the PDF of each paper. The PPI++ intervals are
  those of `src/ppi.py` with its small-sample term 2/n^2 (0.3.0; see
  below); the sample alone has the Wilson interval, which one would use
  without a tool.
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
- A sample of 954 papers leaves few unjudged ones, and their own
  variance widens the interval. In a map of many thousands of papers
  that part is gone and errors in the correction show. So the
  simulation is also run for a large corpus (`--corpus 100000`): the n
  judged papers and 100,000 unjudged ones are drawn from the sample with
  replacement (5000 repetitions).

## Results: large corpus (XML, 100,000 unjudged papers)

| item | n | true rate | tool rate | sample alone: coverage / width | PPI++: coverage / width | PPI++ bias | width ratio |
|---|---|---|---|---|---|---|---|
| coi | 50 | 0.932 | 0.937 | 0.945 / 0.145 | 0.976 / 0.119 | +0.008 | 0.82 |
| coi | 100 | 0.932 | 0.937 | 0.954 / 0.101 | 0.971 / 0.072 | +0.004 | 0.71 |
| coi | 200 | 0.932 | 0.937 | 0.956 / 0.071 | 0.978 / 0.043 | +0.002 | 0.60 |
| coi | 300 | 0.932 | 0.937 | 0.946 / 0.057 | 0.965 / 0.032 | +0.002 | 0.56 |
| fund | 50 | 0.547 | 0.529 | 0.952 / 0.264 | 0.994 / 0.169 | +0.001 | 0.64 |
| fund | 100 | 0.547 | 0.529 | 0.950 / 0.191 | 0.980 / 0.107 | +0.000 | 0.56 |
| fund | 200 | 0.547 | 0.529 | 0.952 / 0.136 | 0.961 / 0.071 | +0.000 | 0.52 |
| fund | 300 | 0.547 | 0.529 | 0.948 / 0.112 | 0.959 / 0.056 | +0.000 | 0.51 |
| reg | 50 | 0.054 | 0.068 | 0.946 / 0.133 | 1.000 / 0.108 | -0.009 | 0.81 |
| reg | 100 | 0.054 | 0.068 | 0.929 / 0.092 | 0.978 / 0.072 | -0.005 | 0.79 |
| reg | 200 | 0.054 | 0.068 | 0.956 / 0.064 | 0.970 / 0.045 | -0.003 | 0.70 |
| reg | 300 | 0.054 | 0.068 | 0.963 / 0.052 | 0.970 / 0.034 | -0.002 | 0.66 |
| data | 50 | 0.123 | 0.146 | 0.949 / 0.180 | 0.984 / 0.153 | -0.008 | 0.85 |
| data | 100 | 0.123 | 0.146 | 0.956 / 0.128 | 0.968 / 0.095 | -0.005 | 0.75 |
| data | 200 | 0.123 | 0.146 | 0.951 / 0.091 | 0.965 / 0.062 | -0.003 | 0.68 |
| data | 300 | 0.123 | 0.146 | 0.944 / 0.074 | 0.957 / 0.049 | -0.002 | 0.66 |
| code | 50 | 0.035 | 0.033 | 0.972 / 0.114 | 1.000 / 0.086 | -0.008 | 0.75 |
| code | 100 | 0.035 | 0.033 | 0.975 / 0.076 | 0.975 / 0.059 | -0.004 | 0.77 |
| code | 200 | 0.035 | 0.033 | 0.946 / 0.052 | 0.970 / 0.035 | -0.002 | 0.68 |
| code | 300 | 0.035 | 0.033 | 0.946 / 0.042 | 0.975 / 0.026 | -0.002 | 0.61 |
| reporting | 50 | 0.063 | 0.070 | 0.965 / 0.140 | 0.964 / 0.110 | -0.008 | 0.78 |
| reporting | 100 | 0.063 | 0.070 | 0.966 / 0.097 | 0.987 / 0.067 | -0.005 | 0.69 |
| reporting | 200 | 0.063 | 0.070 | 0.960 / 0.068 | 0.984 / 0.038 | -0.003 | 0.56 |
| reporting | 300 | 0.063 | 0.070 | 0.957 / 0.055 | 0.979 / 0.028 | -0.002 | 0.51 |

## Results: the sample itself (XML)

| item | n | true rate | tool rate | sample alone: coverage / width | PPI++: coverage / width | PPI++ bias | width ratio |
|---|---|---|---|---|---|---|---|
| coi | 25 | 0.932 | 0.937 | 0.970 / 0.209 | 1.000 / 0.173 | +0.015 | 0.83 |
| coi | 50 | 0.932 | 0.937 | 0.949 / 0.144 | 0.969 / 0.120 | +0.009 | 0.84 |
| coi | 100 | 0.932 | 0.937 | 0.971 / 0.101 | 0.985 / 0.077 | +0.005 | 0.77 |
| coi | 200 | 0.932 | 0.937 | 0.974 / 0.071 | 0.991 / 0.051 | +0.003 | 0.72 |
| fund | 25 | 0.547 | 0.529 | 0.961 / 0.357 | 0.996 / 0.290 | +0.004 | 0.81 |
| fund | 50 | 0.547 | 0.529 | 0.950 / 0.264 | 0.994 / 0.178 | +0.001 | 0.68 |
| fund | 100 | 0.547 | 0.529 | 0.961 / 0.191 | 0.995 / 0.121 | +0.001 | 0.63 |
| fund | 200 | 0.547 | 0.529 | 0.976 / 0.136 | 0.997 / 0.090 | +0.000 | 0.66 |
| reg | 25 | 0.054 | 0.068 | 0.964 / 0.195 | 1.000 / 0.159 | -0.015 | 0.81 |
| reg | 50 | 0.054 | 0.068 | 0.956 / 0.133 | 1.000 / 0.109 | -0.008 | 0.82 |
| reg | 100 | 0.054 | 0.068 | 0.947 / 0.092 | 0.983 / 0.076 | -0.005 | 0.83 |
| reg | 200 | 0.054 | 0.068 | 0.978 / 0.064 | 0.985 / 0.051 | -0.003 | 0.79 |
| data | 25 | 0.123 | 0.146 | 0.972 / 0.252 | 0.964 / 0.233 | -0.016 | 0.93 |
| data | 50 | 0.123 | 0.146 | 0.960 / 0.181 | 0.988 / 0.157 | -0.009 | 0.87 |
| data | 100 | 0.123 | 0.146 | 0.969 / 0.128 | 0.987 / 0.101 | -0.005 | 0.79 |
| data | 200 | 0.123 | 0.146 | 0.974 / 0.091 | 0.992 / 0.070 | -0.002 | 0.77 |
| code | 25 | 0.035 | 0.033 | 0.949 / 0.177 | 1.000 / 0.135 | -0.014 | 0.76 |
| code | 50 | 0.035 | 0.033 | 0.974 / 0.115 | 1.000 / 0.087 | -0.008 | 0.76 |
| code | 100 | 0.035 | 0.033 | 0.989 / 0.076 | 0.973 / 0.062 | -0.004 | 0.81 |
| code | 200 | 0.035 | 0.033 | 0.969 / 0.052 | 0.989 / 0.041 | -0.003 | 0.78 |
| reporting | 25 | 0.063 | 0.070 | 0.914 / 0.205 | 1.000 / 0.164 | -0.015 | 0.80 |
| reporting | 50 | 0.063 | 0.070 | 0.971 / 0.140 | 0.967 / 0.112 | -0.009 | 0.80 |
| reporting | 100 | 0.063 | 0.070 | 0.971 / 0.097 | 0.989 / 0.072 | -0.005 | 0.75 |
| reporting | 200 | 0.063 | 0.070 | 0.975 / 0.068 | 0.991 / 0.048 | -0.003 | 0.70 |

Coverage of the sample-alone interval is shown for comparison;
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

## Results: the sample itself (PDF, n = 50 and 100)

| item | n | true rate | tool rate | sample alone: coverage / width | PPI++: coverage / width | PPI++ bias | width ratio |
|---|---|---|---|---|---|---|---|
| coi | 50 | 0.934 | 0.942 | 0.961 / 0.142 | 0.966 / 0.120 | +0.008 | 0.84 |
| coi | 100 | 0.934 | 0.942 | 0.972 / 0.099 | 0.986 / 0.076 | +0.005 | 0.77 |
| fund | 50 | 0.565 | 0.537 | 0.962 / 0.263 | 0.995 / 0.176 | +0.000 | 0.67 |
| fund | 100 | 0.565 | 0.537 | 0.967 / 0.190 | 0.994 / 0.121 | +0.001 | 0.64 |
| reg | 50 | 0.053 | 0.068 | 0.962 / 0.132 | 1.000 / 0.108 | -0.008 | 0.82 |
| reg | 100 | 0.053 | 0.068 | 0.971 / 0.090 | 0.978 / 0.075 | -0.005 | 0.83 |
| data | 50 | 0.128 | 0.159 | 0.981 / 0.183 | 0.978 / 0.162 | -0.008 | 0.89 |
| data | 100 | 0.128 | 0.159 | 0.968 / 0.130 | 0.982 / 0.105 | -0.005 | 0.81 |
| code | 50 | 0.036 | 0.033 | 0.971 / 0.116 | 1.000 / 0.088 | -0.008 | 0.76 |
| code | 100 | 0.036 | 0.033 | 0.978 / 0.078 | 0.979 / 0.063 | -0.005 | 0.81 |
| reporting | 50 | 0.061 | 0.069 | 0.964 / 0.140 | 0.965 / 0.112 | -0.008 | 0.80 |
| reporting | 100 | 0.061 | 0.069 | 0.958 / 0.097 | 0.993 / 0.072 | -0.005 | 0.75 |

The tool's own rate of fund on PDFs (0.537) is below the true rate
(0.565): read alone, it would be biased. PPI++ removes that bias.

## What this shows, and what changed

- In a large corpus PPI++ held the true rate in 0.957 to 1.000 of the
  repetitions. With 100 judged papers its interval was 0.56 to 0.79
  times as wide as the Wilson interval of the judged papers alone, with
  300 papers 0.51 to 0.66 times. With 50 judged papers it covers more than
  it needs to.
- Up to 0.2.x the interval had two special cases: a variance floor of
  1/n^2 when the tool and the reference agreed on every judged paper,
  and the Wilson interval when every judged paper had the same reference
  value. They were set on the sample itself, where coverage was 0.91 to
  1.00. In the large corpus the same rules gave less: 0.89 to 0.91 for
  coi (n = 100 to 300), 0.90 to 0.91 for code (n = 200 and 300) and 0.90
  for reg (n = 100). With one to a few disagreements neither case
  applied, and the variance was still too small.
- Since 0.3.0 one term, 2/n^2, is always added to the variance instead
  (the reasons are in [statistics.md](statistics.md)). It makes the
  intervals wider: with 100 judged papers by about 15 to 55%, with 300
  by about 5 to 36%, most for items on which the tool rarely errs.
- The size of the term was chosen with simulations of made-up rates and
  error rates, before it was run on these papers; no other size was
  tried on them.
- Up to 0.4.0 this page compared PPI++ with an interval of the judged
  papers alone that had the term 2/n^2 too. It is wider than Wilson's when
  few papers are judged, so PPI++ looked better than it is: with 25 papers
  the ratio for fund was given as 0.65 instead of 0.82. The PPI++
  intervals are the same as before.
- Up to 0.7.0 the tables were made with the results of 0.2.1, and so were
  the comparisons in the points above. On the XML almost nothing is
  different with 0.8.0 (only fund, by 0.01 at most in the width ratio). On PDFs the tool now agrees
  better with the reference: its rate of fund was 0.517, and with 100 judged
  papers the width ratio was 0.85 for coi and 0.69 for fund (now 0.77 and
  0.64).
