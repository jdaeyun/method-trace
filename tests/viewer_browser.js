// The viewer in a real browser, opened from a file as by a double-click.
//
//     node tests/viewer_browser.js                    Chromium
//     BROWSER=firefox node tests/viewer_browser.js    or webkit (Safari's engine)
//
// Needs Playwright (npm install --no-save playwright; npx playwright install
// chromium firefox webkit) and Python with requirements.txt (PYTHON=... to
// name it). The papers are made up (tests/viewer_files.py). Not part of
// tests/run_all.py: .github/workflows/tests.yml runs it in all three.
// A check says what the viewer promises, so it must hold in every browser.
"use strict";
const { execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const { pathToFileURL } = require("url");
const playwright = require("playwright");
const chooseFolder = require("./choose_folder.js");

const BROWSER = process.env.BROWSER || "chromium";
if (!["chromium", "firefox", "webkit"].includes(BROWSER)) {
  console.error(`BROWSER must be chromium, firefox or webkit, not "${BROWSER}"`);
  process.exit(2);
}
const ROOT = path.resolve(__dirname, "..");
const DIR = fs.mkdtempSync(path.join(os.tmpdir(), "viewer-"));
const at = (...p) => path.join(DIR, "files", ...p);
let passed = 0, failed = 0;
const check = (name, ok, detail) => {
  ok ? passed++ : failed++;
  console.log((ok ? "ok  " : "NG  ") + name + (ok ? "" : "\n    " + JSON.stringify(detail)));
};

async function main() {
  execFileSync(process.env.PYTHON || "python", [path.join(ROOT, "tests", "viewer_files.py"), at()], { stdio: ["ignore", "ignore", "inherit"] });
  const browser = await playwright[BROWSER].launch();
  console.log(BROWSER, browser.version());
  try { await look(browser); } finally { await browser.close(); }
}

async function look(browser) {
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true });
  context.setDefaultTimeout(10000);
  const sent = [], errors = [];
  const open = async (file) => {
    const page = await context.newPage();
    page.on("request", (r) => { if (!/^(file|blob|data):/.test(r.url())) sent.push(r.url()); });
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await page.goto(pathToFileURL(file).href);
    return page;
  };
  const page = await open(at("review.html"));
  const status = (p = page) => p.textContent("#pdf-status");
  // the status line says how it ended, and a page is drawn when there is a PDF
  const settled = async (p = page) => {
    await p.waitForFunction(() => !/Looking for/.test(document.getElementById("pdf-status").textContent));
    if (await p.locator(".page").count()) await p.waitForSelector(".page canvas");
    return status(p);
  };
  const pick = (name) => page.click(`aside li button:has-text("${name}")`);
  const evidence = async (p, item) => {
    await p.click(`details.item:has(.label:text-is("${item}")) summary`);
    await p.click("details[open] .toPdf");
  };
  // dark points of the drawn page under a box given in shares of the page
  const ink = (box) => page.evaluate(([l, t, r, b]) => {
    const c = document.querySelectorAll(".page")[1].querySelector("canvas");
    const d = c.getContext("2d").getImageData(l * c.width, t * c.height, (r - l) * c.width, (b - t) * c.height).data;
    let n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128 && d[i] < 128) n++;
    return n;
  }, box);

  check("the page opens with its data", /4 papers/.test(await page.textContent("#meta")), await page.textContent("#meta"));
  await pick("one");
  await evidence(page, "Competing interests statement");
  check("without the PDFs it asks for the folder", /Choose the folder that holds one\.pdf/.test(await status()), await status());
  await chooseFolder(page, at("papers"));
  check("the PDF is found by its contents", /one\.pdf: the file the tool read/.test(await settled()), await status());
  await page.waitForSelector(".page:nth-child(2) canvas");
  check("... and shown at the page of the sentence", (await page.textContent("#pdf-page")) === "2 / 2", await page.textContent("#pdf-page"));
  const now = page.locator(".page:nth-child(2) i.now");
  check("the sentence is marked, in the visible part", await now.count() >= 1 && await now.first().evaluate((e) => {
    const m = e.getBoundingClientRect(), b = document.getElementById("pages").getBoundingClientRect();
    return m.height > 5 && m.top >= b.top && m.bottom <= b.bottom;
  }));
  const box = await now.last().evaluate((e) => {
    const m = e.getBoundingClientRect(), p = e.parentNode.getBoundingClientRect();
    return [(m.left - p.left) / p.width, (m.top - p.top) / p.height, (m.right - p.left) / p.width, (m.bottom - p.top) / p.height];
  });
  const under = await ink(box), beside = await ink([box[2] + 0.01, box[1], box[2] + 0.2, box[3]]);
  check("the mark lies on the drawn words, to their end", under > 50 && beside === 0, [box, under, beside]);

  await page.locator(".page:nth-child(2) i:not(.now)").last().click();   // the funding sentence
  check("a click on another mark opens its evidence", await page.locator("details[open]").count() === 2, await page.locator("details[open]").count());
  const wide = () => page.$eval(".page", (e) => e.offsetWidth), before = await wide();
  await page.click("#pdf-in");
  check("the page can be made larger", Math.abs(await wide() / before - 1.25) < 0.01, [before, await wide()]);
  await page.click("#pdf-back");
  await page.waitForFunction(() => document.getElementById("pdf-page").textContent !== "2 / 2");
  check("the page before", (await page.textContent("#pdf-page")) === "1 / 2", await page.textContent("#pdf-page"));
  check("the bar at the top stays in view", await page.$eval("header", (e) => e.getBoundingClientRect().top) === 0);

  await pick("three");
  check("another paper shows its own PDF", /three\.pdf: the file the tool read/.test(await settled()), await status());
  await pick("four");
  check("a paper read from XML has no PDF pane", await page.isHidden("#pdf") && await page.locator(".toPdf").count() === 0);
  await pick("two");
  check("... and the next PDF is shown again", /two\.pdf: the file the tool read/.test(await settled()), await status());
  await page.click("#pdf-close");
  await pick("one");
  check("a closed pane stays closed", await page.isHidden("#pdf"));

  await page.click(".paperinfo .toPdf");
  await chooseFolder(page, at("other"));
  check("a copy under another name is found", /my copy\.pdf: the file the tool read/.test(await settled()), await status());
  await pick("two");
  check("the same name with other contents is shown with a warning", /not the file the tool read/.test(await settled())
    && await page.locator("#pdf-status.warn").count() === 1 && await page.locator(".page").count() === 2, await status());
  await pick("three");
  check("a PDF that is not there is said to be missing", /three\.pdf is not among the 2 PDFs/.test(await settled()), await status());

  await page.click("#tab-item");
  await page.click('aside li button:has-text("Funding")');
  await page.click('details.item:has(.label:text-is("one")) summary');
  await page.click("details[open] .toPdf");
  check("by item: the PDF of the paper that was clicked", /my copy\.pdf/.test(await settled()) && (await page.textContent("#pdf-name")) === "one", await status());

  await page.click('details[open] .check button:text-is("agree")');
  await page.fill("details[open] textarea", "read, page 2");
  const [download] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
  const csv = fs.readFileSync(await download.path(), "utf8");
  check("the notes are exported", /one,\w+,\w+,yes,agree,"read, page 2"/.test(csv), csv);

  // the tables as they were read, beside the page
  await chooseFolder(page, at("papers"));
  await page.click("#tab-table");
  await pick("one");
  const table = page.locator("details.item[open]");
  await table.locator(".grid").waitFor();
  const texts = (await table.locator(".grid tr").evaluateAll((rows) => rows.map((r) => [...r.children].map((c) => c.textContent))));
  check("a table is laid out as it was read", JSON.stringify(texts) === JSON.stringify([["Drink", "Cups", "Mean (SD)"],
    ["Black tea", "120", "3.1 (0.4)"], ["Green tea", "45", "2.6 (0.3)"], ["Water", "17", "1.9 (0.2)"]]), texts);
  await table.locator('td:text-is("45")').click();
  check("a cell tells its column heading and row label", /Column heading: Cups.*Row label: Green tea/.test(await table.locator(".cellinfo").textContent()),
    await table.locator(".cellinfo").textContent());
  await table.locator(".toPdf").click();
  await settled();
  await page.waitForSelector(".page:nth-child(2) canvas");
  const frame = () => page.locator(".page i.table.now").evaluate((e) => {
    const m = e.getBoundingClientRect(), p = e.parentNode.getBoundingClientRect();
    return { page: Number(e.parentNode.dataset.n), box: [(m.left - p.left) / p.width, (m.top - p.top) / p.height, (m.right - p.left) / p.width, (m.bottom - p.top) / p.height] };
  });
  // as drawn: 72 to 372 of 612 points wide, from the upper rule at 392 to the lower one at 320 of 842
  const near = (got, want) => got.every((v, k) => Math.abs(v - want[k]) < 0.015);
  let got = await frame();
  check("the table is framed in the PDF", got.page === 2 && near(got.box, [72 / 612, 1 - 392 / 842, 372 / 612, 1 - 320 / 842]), got);
  check("... and only tables are marked", await page.locator(".page i:not(.table)").count() === 0);

  await pick("three");
  await settled();
  got = await frame();
  check("a table printed sideways is framed", got.page === 3 && near(got.box, [108 / 612, 1 - 500 / 842, 180 / 612, 1 - 200 / 842]), got);
  await page.click("#pdf-turn");
  got = await frame();
  check("the pages can be turned, and the frame with them", near(got.box, [200 / 842, 108 / 612, 500 / 842, 180 / 612])
    && await page.$eval(".page", (e) => e.offsetWidth > e.offsetHeight), got);
  await table.locator('.check button:text-is("needs correction")').click();
  await table.locator("textarea").fill("row 2");
  check("the list counts the tables checked", (await page.textContent('aside li button:has-text("three") .count')) === "1/1 checked");
  const [tables] = await Promise.all([page.waitForEvent("download"), page.click("#export")]);
  const checks = fs.readFileSync(await tables.path(), "utf8").split("\n");
  check("the notes on the tables are exported, with their place", checks.length === 2 && /^three,Table 1[^,]*,3,[\d.]+,[\d.]+,[\d.]+,[\d.]+,.*,needs correction,row 2$/.test(checks[1]), checks);
  // one level of table_level at a time: the made-up tables have a clear layout, that of the XML has none
  const choose = (value) => page.selectOption("#content .controls select", value);
  const counts = () => page.locator("aside li button .count").allTextContents();
  check("a table has a mark of its level", (await page.locator("details.item summary .chip.accuracy").allTextContents()).join() === "clear layout");
  check("the level is exported too", checks[0].includes(",table_check,table_level,check,note") && checks[1].includes(",clear,needs correction,"), checks);
  await choose("clear");
  check("one level: the list counts its tables", (await counts()).join() === "none,0/1 checked,1/1 checked", await counts());
  await choose("doubtful");
  check("... and only they are shown", (await counts()).join() === "none,none,none" && await page.locator("details.item").count() === 0, await counts());
  await choose("all");
  await pick("four");
  check("a table read from XML is shown without a PDF", await page.isHidden("#pdf") && await table.locator(".grid td").count() === 2
    && await page.locator(".toPdf").count() === 0);
  await page.click("#tab-paper");
  await pick("one");
  await settled();
  check("back at the evidence, the sentences are marked again", await page.locator(".page i").count() > 0 && await page.locator(".page i.table").count() === 0,
    await status());

  // papers changed while a PDF is being opened or closed: the last one is shown
  const shown = await page.evaluate(async () => {
    const wait = (ms) => new Promise((done) => setTimeout(done, ms)), text = () => document.getElementById("pdf-status").textContent;
    const pick = (name) => [...document.querySelectorAll("aside li button")].find((b) => b.textContent.startsWith(name)).click();
    const ends = [];
    for (let k = 0; k < 24; k++) {
      pick("three");
      await wait(3 * (k % 8));
      pick("two");
      await wait(2 * (k % 5));
      pick("one");
      for (let n = 0; n < 400 && /Looking for/.test(text()); n++) await wait(5);
      ends.push(text() + " " + document.querySelectorAll(".page").length);
    }
    return [...new Set(ends)];
  });
  check("papers changed quickly: the last one is shown", shown.length === 1 && shown[0] === "one.pdf: the file the tool read. 2", shown);

  // the viewer by itself, with PDF.js beside it
  const alone = await open(path.join(ROOT, "viewer", "index.html"));
  await alone.setInputFiles("#file", at("review.json"));
  await alone.click('aside li button:has-text("one")');
  await chooseFolder(alone, at("papers"));
  check("viewer/index.html with a JSON file: the folder alone opens the PDF of the paper shown", await alone.isVisible("#pdf"));
  check("viewer/index.html with a JSON file shows PDFs too", /one\.pdf: the file the tool read/.test(await settled(alone)), await status(alone));

  check("nothing was asked for on the network", sent.length === 0, sent);
  check("no errors on the page", errors.length === 0, errors);
}

// something that never ends would hold the job for hours without a word on where
setTimeout(() => {
  console.log("NG  stopped: not at its end after 5 minutes; the last check that ended is above");
  process.exit(1);
}, 5 * 60000).unref();
main().catch((err) => { console.log("NG  stopped: " + err.message); failed++; }).finally(() => {
  fs.rmSync(DIR, { recursive: true, force: true });
  console.log(`${passed}/${passed + failed} passed`);
  process.exit(failed ? 1 : 0);
});
