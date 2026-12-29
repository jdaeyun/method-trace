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
  await page.setInputFiles("#folder", at("papers"));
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
  await page.waitForFunction(() => document.getElementById("pdf-page").textContent === "1 / 2");
  check("the page before", true);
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
  await page.setInputFiles("#folder", at("other"));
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

  // the viewer by itself, with PDF.js beside it
  const alone = await open(path.join(ROOT, "viewer", "index.html"));
  await alone.setInputFiles("#file", at("review.json"));
  await alone.click('aside li button:has-text("one")');
  await alone.setInputFiles("#folder", at("papers"));
  if (await alone.isHidden("#pdf")) await alone.click(".paperinfo .toPdf");
  check("viewer/index.html with a JSON file shows PDFs too", /one\.pdf: the file the tool read/.test(await settled(alone)), await status(alone));

  check("nothing was asked for on the network", sent.length === 0, sent);
  check("no errors on the page", errors.length === 0, errors);
}

main().catch((err) => { console.log("NG  stopped: " + err.message); failed++; }).finally(() => {
  fs.rmSync(DIR, { recursive: true, force: true });
  console.log(`${passed}/${passed + failed} passed`);
  process.exit(failed ? 1 : 0);
});
