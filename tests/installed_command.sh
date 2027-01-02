#!/usr/bin/env bash
# The installed command does its work outside the repository: nothing that it
# needs was left out of the package. Used by .github/workflows/tests.yml and
# publish.yml, after an installation.
#
#     bash tests/installed_command.sh [COMMAND]       (default: methodtrace)
#
# The last part needs openpyxl (methodtrace[annotation]); NO_WORKBOOK=1 leaves it out.
set -euo pipefail
tool="${1:-methodtrace}"
cd "$(mktemp -d)"

"$tool" --version
"$tool" profiles | grep transparency
"$tool" items | grep items_transparency
cat > paper.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<article><body>
  <sec sec-type="methods"><title>Methods</title>
    <p>Findings were coded line by line in NVivo 12.</p></sec>
</body><back>
  <sec><title>Funding</title>
    <p>This study was funded by the Example Trust.</p></sec>
</back></article>
XML
"$tool" run transparency paper.xml hits.csv
grep "Example Trust" hits.csv
"$tool" batch transparency paper.xml --out batch_out
grep "Example Trust" batch_out/paper_items.csv
sed "s/This study was funded by the Example Trust/This study received no funding/" paper.xml > paper2.xml
"$tool" batch transparency paper.xml paper2.xml --out jobs_out --jobs 2
grep "^paper,0,1,0" jobs_out/paper_item_table.csv
grep "^paper2,0,0,0" jobs_out/paper_item_table.csv
"$tool" parse paper.xml --out paper.json
grep "NVivo 12" paper.json
"$tool" export batch_out --out review.json --html review.html
grep -q methodtrace-review review.json
grep -q embedded-data review.html
"$tool" rulebook transparency --out rulebook.md
grep "Competing interests statement" rulebook.md
"$tool" phrase "free cod*" --try "Free codes were made." | grep matches
"$tool" check transparency

# rates, with two judged papers
printf 'paper_id,fund\npaper,1\npaper2,0\n' > judged.csv
"$tool" map jobs_out/paper_item_table.csv --reference judged.csv --out map_out
grep "^fund," map_out/rates.csv
test -s map_out/rates_ppi.csv

# the page for judging in the browser
"$tool" annotate records.csv paper.xml --html annotate.html
grep -q "Funding received" annotate.html

if [ -z "${NO_WORKBOOK:-}" ]; then
  # a workbook for the two papers, and the tool against what a person filled in
  "$tool" workbook judged.xlsx --from-batch jobs_out --sample 2
  test -s judged.xlsx
  printf 'paper_id,item_id,reported\npaper,fund,yes\npaper2,fund,no\n' > filled.csv
  "$tool" compare filled.csv jobs_out/hits --results compared.csv
  grep "^fund,all,2,1,0,0,1," compared.csv        # one found, one rightly not
fi
echo "the installed command works"
