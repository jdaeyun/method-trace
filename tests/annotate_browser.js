// The annotation page in a real browser, with the server of `methodtrace
// annotate` behind it. Run as viewer_browser.js:
//
//     BROWSER=firefox node tests/annotate_browser.js
//
// The papers are made up. A check says what the page promises, so it must
// hold in every browser.
"use strict";
const { execFileSync, spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const playwright = require("playwright");

const BROWSER = process.env.BROWSER || "chromium";
if (!["chromium", "firefox", "webkit"].includes(BROWSER)) {
  console.error(`BROWSER must be chromium, firefox or webkit, not "${BROWSER}"`);
  process.exit(2);
}
const ROOT = path.resolve(__dirname, ".."), PYTHON = process.env.PYTHON || "python";
const DIR = fs.mkdtempSync(path.join(os.tmpdir(), "annotate-"));
const RECORDS = path.join(DIR, "judged.csv");
let passed = 0, failed = 0, server = null;
const check = (name, ok, detail) => {
  ok ? passed++ : failed++;
  console.log((ok ? "ok  " : "NG  ") + name + (ok ? "" : "\n    " + JSON.stringify(detail)));
};
// the rows of the file as Python reads them: {"paper item": row}
const saved = () => JSON.parse(execFileSync(PYTHON, ["-c",
  "import csv, json, sys\nprint(json.dumps({r['paper_id'] + ' ' + r['item_id']: r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig', newline=''))}))",
  RECORDS], { encoding: "utf8" }));
// start `methodtrace annotate`; its address
const start = (...more) => new Promise((done, failedTo) => {
  server = spawn(PYTHON, [path.join(ROOT, "src", "cli.py"), "annotate", RECORDS, "--no-browser", ...more]);
  let said = "";
  for (const from of [server.stdout, server.stderr]) from.on("data", (d) => {
    said += d;
    const at = said.match(/http:\S+/);
    if (at) done(at[0]);
  });
  server.on("exit", () => failedTo(new Error("the server ended: " + said)));
});
const stop = () => new Promise((done) => { server.removeAllListeners("exit"); server.on("exit", done); server.kill(); });

async function main() {
  execFileSync(PYTHON, [path.join(ROOT, "tests", "viewer_files.py"), path.join(DIR, "files")], { stdio: ["ignore", "ignore", "inherit"] });
  const browser = await playwright[BROWSER].launch();
  console.log(BROWSER, browser.version());
  try { await look(browser); } finally { await browser.close(); if (server.exitCode === null) await stop(); }
}

async function look(browser) {
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 } });
  context.setDefaultTimeout(10000);
  const sent = [], errors = [], page = await context.newPage();
  page.on("request", (r) => { if (!/^(blob|data):/.test(r.url())) sent.push(new URL(r.url()).origin); });
  page.on("pageerror", (e) => errors.push(e.message));
  let url = await start(path.join(DIR, "files", "papers"), "--annotator", "AB");
  const home = new URL(url).origin;
  await page.goto(url);
  const done = () => page.waitForFunction(() => /^Saved in/.test(document.getElementById("saved").textContent));
  const text = (where) => page.textContent(where);
  const item = (id) => page.locator(`.item[data-item="${id}"]`);
  const pick = async (name) => {
    await page.click(`#papers button:has-text("${name}")`);
    await page.waitForFunction((n) => document.getElementById("name").textContent.startsWith(n)
      && !/Opening/.test(document.getElementById("status").textContent), name);
  };

  await page.waitForSelector(".item");
  check("the page lists the papers and the items", await page.locator("#papers li").count() === 4
    && await page.locator(".item").count() === await page.evaluate(() => state.data.items.length), await text("#papers"));
  check("each item has its definition", (await item("coi").textContent()).includes("Reported if: The paper has a statement on competing"), await item("coi").textContent());

  await pick("one");
  await page.waitForSelector(".page canvas");
  check("the PDF is shown", await page.locator(".page").count() === 2 && await text("#at") === "1 / 2", await text("#at"));
  await page.click("#on");
  await page.waitForFunction(() => document.getElementById("at").textContent === "2 / 2");
  await item("coi").locator('[data-answer="yes"]').click();
  await done();
  let row = saved()["one coi"];
  check("a click is in the file, with the page shown", row.reported === "yes" && row.page === "2" && row.annotator === "AB", row);
  check("the list counts it", /one\s*1\/6/.test(await page.locator('#papers li:has-text("one")').textContent()), await text("#papers"));

  // without a mouse
  await page.keyboard.press("j");
  await page.keyboard.press("n");
  await page.keyboard.press("j");
  await page.keyboard.press("u");
  await done();
  let all = saved();
  check("answers with the keys", all["one fund"].reported === "no" && all["one reg"].reported === "unclear", [all["one fund"], all["one reg"]]);
  await page.fill("#reg-comment", "no yes 1 / 2");
  await page.locator("#reg-comment").press("n");
  await page.locator("#reg-comment").blur();
  await done();
  all = saved();
  check("letters typed into a field are not answers", all["one reg"].reported === "unclear" && all["one reg"].comment === "no yes 1 / 2n", all["one reg"]);
  await item("fund").locator('[data-answer="no"]').click();
  await done();
  check("the same answer again takes it back", saved()["one fund"].reported === "", saved()["one fund"]);

  await pick("four");
  check("an XML paper is shown as text", (await page.locator(".xml h3").allTextContents()).join() === "Competing interests,Results"
    && await page.locator(".xml td").count() === 2, await text("#pages"));
  await item("coi").locator('[data-answer="yes"]').click();
  await done();
  check("with the heading of the text shown", saved()["four coi"].section === "Results", saved()["four coi"]);

  // papers changed while one is being opened: the last one is shown
  const ends = await page.evaluate(async () => {
    const wait = (ms) => new Promise((ready) => setTimeout(ready, ms)), got = [];
    const click = (name) => [...document.querySelectorAll("#papers button")].find((b) => b.textContent.startsWith(name)).click();
    for (let k = 0; k < 16; k++) {
      click("three");
      await wait(3 * (k % 8));
      click("two");
      await wait(2 * (k % 5));
      click("one");
      for (let n = 0; n < 400 && /Opening/.test(document.getElementById("status").textContent); n++) await wait(5);
      got.push(document.getElementById("name").textContent + " " + document.querySelectorAll(".page").length + document.getElementById("status").textContent);
    }
    return [...new Set(got)];
  });
  check("papers changed quickly: the last one is shown", ends.length === 1 && ends[0] === "one.pdf 2", ends);

  await page.route(/\/paper\/0$/, async (route) => { await new Promise((ready) => setTimeout(ready, 600)); await route.continue(); });
  const late = page.waitForResponse(/\/paper\/0$/);
  await page.click('#papers button:has-text("four")');
  await pick("one");
  await late;
  await page.waitForTimeout(200);
  check("a paper that comes late is not put under another", await page.locator(".xml").count() === 0 && await page.locator(".page").count() === 2, await text("#name"));

  // the file cannot be written for a while: the answer waits
  fs.mkdirSync(RECORDS + ".part");
  await item("data").locator('[data-answer="no"]').click();
  await page.waitForFunction(() => /^Not saved/.test(document.getElementById("saved").textContent));
  check("a file that cannot be written is told", /judged\.csv cannot be written/.test(await text("#saved")) && saved()["one data"].reported === "", await text("#saved"));
  await item("data").locator('[data-answer="yes"]').click();
  await item("coi").locator('[data-answer="no"]').click();
  await page.waitForFunction(() => !saving && waiting.size === 2);    // every try has failed
  fs.rmdirSync(RECORDS + ".part");
  await page.click("#saved button");
  await done();
  check("then all that waited is saved, the newest answer of each item", saved()["one data"].reported === "yes" && saved()["one coi"].reported === "no", [saved()["one data"], saved()["one coi"]]);
  await item("coi").locator('[data-answer="yes"]').click();
  await done();

  // the server stops
  const port = new URL(url).port, before = saved();
  await stop();
  await item("fund").locator('[data-answer="yes"]').click();
  await page.waitForFunction(() => /^Not saved/.test(document.getElementById("saved").textContent));
  check("an answer that was not saved is told", /does not answer/.test(await text("#saved")) && JSON.stringify(saved()) === JSON.stringify(before), await text("#saved"));
  check("leaving the page then asks first", await page.evaluate(() => !window.dispatchEvent(new Event("beforeunload", { cancelable: true }))));

  // started again: it goes on where it was
  url = await start("--port", port);
  page.on("dialog", (d) => d.accept());
  await page.goto(url);
  await page.waitForSelector(".item");
  await pick("one");
  check("started again, the answers are there", await item("coi").locator('[data-answer="yes"]').getAttribute("aria-pressed") === "true"
    && await page.inputValue("#reg-comment") === "no yes 1 / 2n", await item("reg").textContent());

  check("nothing was asked of another address", sent.every((s) => s === home), [...new Set(sent)]);
  check("no errors on the page", errors.length === 0, errors);
}

main().catch((err) => { console.log("NG  stopped: " + err.message); failed++; }).finally(() => {
  if (server && server.exitCode === null) server.kill();
  fs.rmSync(DIR, { recursive: true, force: true });
  console.log(`${passed}/${passed + failed} passed`);
  process.exit(failed ? 1 : 0);
});
