# MethodTrace from R

There is no R package. MethodTrace is a program of its own, written in Python: R
can start it and read the files it writes, so you need no Python code. This page shows how,
with base R and the package [jsonlite](https://cran.r-project.org/package=jsonlite).

## Install

In a terminal (this needs [pipx](https://pipx.pypa.io/); other ways are in the
[README](../README.md#install)):

    pipx install methodtrace

In R (4.1 or newer):

```text
install.packages("jsonlite")
Sys.which("methodtrace")
```

`Sys.which` should print a path. If it is empty, R does not look in the folder
where pipx puts programs, which often happens when RStudio is started from a menu. Ask the terminal
(`which methodtrace`, on Windows `where methodtrace`) and use the whole path
instead of `"methodtrace"` below.

## Read the papers

Put the papers (PDF or JATS XML) in a folder, here `papers`:

```r
status <- system2("methodtrace", c("parse", "papers", "--out", "parsed.jsonl"))
if (status != 0) stop("methodtrace did not finish")
```

If a path has spaces, write `shQuote("my papers")`. For many papers add `"--jobs", "4"`.

`parsed.jsonl` has one paper on each line. `parsed_papers.csv` beside it lists all papers, also those that
could not be read (column `error`) and those without a Methods part (`methods_found`). Look at it first:

```r
read_mt <- function(file) {
  read.csv(file, colClasses = "character", na.strings = "", fileEncoding = "UTF-8-BOM")
}
about <- read_mt("parsed_papers.csv")
about[!is.na(about$error) | about$methods_found == "no", c("paper_id", "methods_found", "error")]
```

`read_mt` reads every column as text, for two reasons: a cell "1.10" stays "1.10" and an id "0123" keeps its
zero, and a cell in which a paper printed "NA" is not taken for a missing one. The CSV files start with a mark
for Excel, which `UTF-8-BOM` leaves out.

## Sentences as a data frame

```r
lines <- readLines("parsed.jsonl", encoding = "UTF-8")
papers <- lapply(lines, jsonlite::fromJSON)
names(papers) <- vapply(papers, function(p) p$paper_id, "")

sentences_of <- function(p) {
  found <- lapply(seq_len(NROW(p$sections)), function(i) {
    s <- p$sections$sentences[[i]]
    if (NROW(s) == 0) return(NULL)        # a heading without text of its own
    data.frame(paper_id = p$paper_id, part = p$sections$part[i], heading = p$sections$heading[i],
               id = s$id, page = as.integer(s$page), text = s$text)
  })
  do.call(rbind, found)
}
sentences <- do.call(rbind, lapply(papers, sentences_of))
rownames(sentences) <- NULL
```

`part` is `abstract`, `methods`, `results` and so on; `page` is `NA` for XML. The sentences of the Methods that name a program:

```r
subset(sentences, part == "methods" & grepl("NVivo|SPSS|Stata", text), c(paper_id, id, text))
```

All fields of the JSON are in [parsed_papers.md](parsed_papers.md#json).

## Tables

```r
cells_of <- function(p) {
  found <- lapply(seq_len(NROW(p$tables)), function(i) {
    cells <- p$tables$cells[[i]]
    if (NROW(cells) == 0) return(NULL)    # a table that is a picture
    cbind(paper_id = p$paper_id, table = p$tables$id[i], label = p$tables$label[i],
          check = p$tables$check[i], level = p$tables$level[i], cells)
  })
  do.call(rbind, found)
}
cells <- do.call(rbind, lapply(papers, cells_of))    # NULL if no paper has a table
rownames(cells) <- NULL
```

Each row is one cell, with the heading over it and the label of its row, so most questions need no
further shaping:

```r
subset(cells, role == "body" & col > 1, c(paper_id, label, row_group, row_label, header, text))
```

To see one table as it was printed (a cell over several columns or rows stands in the first of them):

```r
as_grid <- function(x) {
  grid <- matrix("", max(x$row + x$row_span - 1), max(x$col + x$col_span - 1))
  grid[cbind(x$row, x$col)] <- x$text
  grid
}
as_grid(subset(cells, paper_id == paper_id[1] & table == table[1]))
```

Tables read from a PDF can be wrong. `level` says how plain the layout is and `check` names a doubt
([which tables to look at](parsed_papers.md#which-tables-to-look-at)); compare the values you use with the
paper. The cells are text, such as "42 (16%)". If a profile names the values to look for, `batch` also takes the numbers out
of them ([tables.md](tables.md)).

## Items found by rules

`batch` looks for items, here those of the transparency profile (funding, data shared, registration ...):

```r
status <- system2("methodtrace", c("batch", "transparency", "papers", "--out", "results"))
if (status != 0) stop("methodtrace did not finish")

items <- read_mt("results/paper_item_table.csv")
items[-1] <- lapply(items[-1], as.integer)    # 1 found, 0 not found, NA not read
evidence <- read_mt("results/paper_items.csv")
```

`evidence` has the sentences behind each result. The share of 1 in `items` is what the rules found, not yet the rate among the papers: rules
miss some and find some wrongly. For a rate to report, judge a random sample and use `methodtrace map`, which corrects for it
([rates.md](rates.md)).

## Answers from R

`map` also takes answers made in R, by a classifier of your own for example: one row per paper, a column
`paper_id`, and 1, 0 or empty for each item ([the form](parsed_papers.md#3-bring-the-answers-back)).

```r
methods <- subset(sentences, part == "methods")
answers <- data.frame(paper_id = names(papers))
answers$two_people <- vapply(answers$paper_id, function(id) {
  text <- methods$text[methods$paper_id == id]
  if (length(text) == 0) return(NA_integer_)  # no Methods part found: no answer, not 0
  as.integer(any(grepl("two (authors|reviewers|researchers)", text, ignore.case = TRUE)))
}, integer(1))
write.csv(answers, "answers.csv", row.names = FALSE, na = "", fileEncoding = "UTF-8")
```

With a random sample judged by a person in `judged.csv`, in the same form:

```text
system2("methodtrace", c("map", "answers.csv", "--reference", "judged.csv", "--out", "map"))
rates <- type.convert(read_mt("map/rates_ppi.csv"), as.is = TRUE)
rates[c("item_id", "group", "ppi_rate", "ppi_ci_low", "ppi_ci_high")]
```

`type.convert` makes numbers of the columns that hold only numbers. To use the answers in a regression, see
[`--dsl`](rates.md#regressions---dsl).

## Without files: reticulate

The package [reticulate](https://rstudio.github.io/reticulate/) (1.41 or newer) runs Python inside R. It is an
alternative for single papers in an R session, and it installs MethodTrace by itself:

```text
reticulate::py_require("methodtrace")
mt <- reticulate::import("methodtrace")
paper <- mt$parse_paper("paper.pdf")
```

`paper` is then a list of lists, not the data frames above.

## For your Methods section

Note the version (`methodtrace --version`; it is also in `parsed_papers.csv` and in `results/papers.csv`, as `tool_version`), and cite it
([how](../README.md#how-to-cite)). Files read with different versions should not be mixed. Whether you may share the text of
the papers depends on their licences.
