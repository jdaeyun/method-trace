// The annotation page in a real browser, with the server of `methodtrace
// annotate` behind it, and as one file (--html). Run as viewer_browser.js:
//
//     BROWSER=firefox node tests/annotate_browser.js
//
// The papers are made up. A check says what the page promises, so it must
// hold in every browser.
"use strict";
const { execFileSync, spawn } = require("child_process");
const fs = require("fs"), http = require("http"), os = require("os"), path = require("path");
const { pathToFileURL } = require("url");
const playwright = require("playwright");
const chooseFolder = require("./choose_folder.js");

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
const saved = (file = RECORDS) => JSON.parse(execFileSync(PYTHON, ["-c",
  "import csv, json, sys\nprint(json.dumps({r['paper_id'] + ' ' + r['item_id']: r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig', newline=''))}))",
  file], { encoding: "utf8" }));
// waits until the page has told that all is saved, and takes these words away: the next wait
// needs them anew, so it does not end with those of the save before it
const savedBy = (page) => page.waitForFunction(() => {
  const told = document.getElementById("saved");
  if (saving || waiting.size || !/^Saved in/.test(told.textContent)) return false;
  told.textContent = "";
  return true;
});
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
const running = () => server && server.exitCode === null && server.signalCode === null;
const stop = () => new Promise((done) => { server.removeAllListeners("exit"); server.on("exit", done); server.kill(); });

async function main() {
  execFileSync(PYTHON, [path.join(ROOT, "tests", "viewer_files.py"), path.join(DIR, "files")], { stdio: ["ignore", "ignore", "inherit"] });
  // a word broken at a line end, and a text printed sideways
  execFileSync(PYTHON, ["-c", `import sys; sys.path.insert(0, sys.argv[1]); from make_pdf import make_layout_pdf
make_layout_pdf(sys.argv[2], [[("text", 72, 700, 12, "The first page.")], [("text", 72, 700, 12, "We used one measure-"), ("text", 72, 684, 12, "ment of non-profit tea,"),
    ("text", 72, 668, 12, "and a second measurement."), ("raw", "BT /F1 12 Tf 0 1 -1 0 400 200 Tm (Sideways kettle) Tj ET")]])`,
    path.join(ROOT, "tests"), path.join(DIR, "files", "papers", "words.pdf")]);
  const browser = await playwright[BROWSER].launch();
  console.log(BROWSER, browser.version());
  try { await look(browser); await alone(browser); await onSite(browser); await evidence(browser); await eligible(browser); await settle(browser); await numbers(browser); } finally { await browser.close(); if (running()) await stop(); }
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
  const done = () => savedBy(page);
  const text = (where) => page.textContent(where);
  const item = (id) => page.locator(`.item[data-item="${id}"]`);
  const pick = async (name) => {
    await page.click(`#papers button:has-text("${name}")`);
    await page.waitForFunction((n) => document.getElementById("name").textContent.startsWith(n)
      && !/Opening/.test(document.getElementById("status").textContent), name);
  };

  await page.waitForSelector(".item");
  check("the page lists the papers and the items", await page.locator("#papers li").count() === 5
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

  // find: the pages are pictures, so the page has its own
  await pick("words");
  await page.keyboard.press("Control+f");
  await page.keyboard.type("Measurement  of nonprofit");
  const found = (what) => page.waitForFunction((t) => document.getElementById("found").textContent === t, what);
  await found("1 / 1");
  check("a word broken at a line end is found, with other hyphens and spaces", await page.locator(".page i.now").count() === 2 && await text("#at") === "2 / 2", await text("#at"));
  await page.fill("#find", "measurement");
  await found("1 / 2");
  await page.press("#find", "Enter");
  await found("2 / 2");
  await page.press("#find", "Enter");
  await found("1 / 2");
  check("Enter goes to the next place and round again", await page.locator(".page i").count() === 3, await page.locator(".page i").count());
  await page.fill("#find", "kettle");
  await found("1 / 1");
  // dark points of the page under the mark, and beside it where the page is empty
  const inks = () => page.evaluate(() => {
    const div = document.querySelectorAll(".page")[1], c = div.querySelector("canvas"), i = div.querySelector("i.now");
    const [l, t, w, h] = ["left", "top", "width", "height"].map((k) => parseFloat(i.style[k]) / 100);
    const dark = (x, y) => {
      const d = c.getContext("2d").getImageData(x * c.width, y * c.height, w * c.width, h * c.height).data;
      let n = 0;
      for (let k = 0; k < d.length; k += 4) if (d[k + 3] > 128 && d[k] < 128) n++;
      return n;
    };
    return [dark(l, t) > 20, w < h ? dark(l + 2 * w, t) : dark(l, t + 2 * h), w < h];
  });
  const drawn = () => page.waitForFunction(() => { const p = shown.pages[1]; return p.canvas && !p.task && Math.abs(p.canvas.width / p.canvas.height - p.view.width / p.view.height) < 0.01; });
  await drawn();
  const before0 = await inks();
  await page.click("#turn");
  await drawn();
  check("the mark is on the words, also when they or the pages are turned", JSON.stringify([before0, await inks()]) === "[[true,0,true],[true,0,false]]", [before0, await inks()]);
  await page.fill("#find", "coffee");
  await found("not found");
  check("what is not there is said to be not found", await page.locator(".page i").count() === 0);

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

  // closed while its text is being read and searched
  await page.evaluate(async () => {
    const number = [...document.querySelectorAll("#papers button")].findIndex((b) => b.textContent.startsWith("one"));
    for (let k = 0; k < 6; k++) {
      showPaper(number);
      for (let n = 0; !shown.pages.length; n++) {
        if (n > 2000) throw new Error(`the paper is not opened: ${document.getElementById("status").textContent}`);
        await new Promise((ready) => setTimeout(ready, 1));
      }
      const page = shown.pages[0].page;       // the reading ends as it does when the PDF is closed under it
      page.getTextContent = () => new Promise((_, failed) => setTimeout(() => failed(new Error("Transport destroyed")), 5));
      layText(Object.assign(shown.pages[0], { laid: null, content: null }));
      document.getElementById("find").value = "tea";
      find();
    }
    showPaper(number);
  });
  await page.waitForFunction(() => document.getElementById("status").textContent === "" && document.querySelector(".page canvas"));
  await page.waitForTimeout(100);
  check("a paper closed while its text is read gives no error", errors.length === 0, errors);

  const strange = await page.evaluate(() => { try { return readXml("<article><body><p>Tea <constructor>and cups</constructor></p></body></article>").textContent; } catch (err) { return err.message; } });
  check("an XML element named like a part of JavaScript is only text", strange === "Tea and cups", strange);

  // PDF.js does not come the first time. The route stays: with { times: 1 } Playwright takes
  // it away while the page already asks again, and then the second answer is left to chance
  let asked = 0;
  await page.route(/\/pdf\.min\.js$/, (route) => (asked++ ? route.continue() : route.abort()));
  const tries = await page.evaluate(async () => { library = null; const got = []; for (let k = 0; k < 2; k++) got.push(await pdfLibrary().then(() => "there", (err) => err.message)); return got; });
  check("PDF.js that did not come is asked for again", tries.join() === "PDF.js is not there,there", tries);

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

  await stop();
  check("nothing was asked of another address", sent.every((s) => s === home), [...new Set(sent)]);
  check("no errors on the page", errors.length === 0, errors);
}

// the page as one file: no server, no Python for the person who judges
async function alone(browser) {
  const made = path.join(DIR, "set.html"), cli = path.join(ROOT, "src", "cli.py");
  execFileSync(PYTHON, [cli, "annotate", RECORDS, "--html", made]);       // RECORDS has answers by now
  const sent = [], errors = [];
  const open = async (file = made) => {
    const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true });
    context.setDefaultTimeout(10000);
    const page = await context.newPage();
    page.on("request", (r) => { if (!/^(file|blob|data):/.test(r.url())) sent.push(r.url()); });
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await page.goto(pathToFileURL(file).href);
    await page.waitForSelector(".item");
    return page;
  };
  const answer = (page, item, value) => page.click(`.item[data-item="${item}"] [data-answer="${value}"]`);
  const pressed = (page) => page.locator('[data-answer][aria-pressed="true"]').count();
  const pick = async (page, name) => {
    await page.click(`#papers button:has-text("${name}")`);
    await page.waitForFunction(() => !/Opening/.test(document.getElementById("status").textContent));
  };
  const status = (page) => page.textContent("#status");
  const csv = async (page) => {
    const [file] = await Promise.all([page.waitForEvent("download"), page.click("#write")]);
    await file.saveAs(path.join(DIR, file.suggestedFilename()));
    return path.join(DIR, file.suggestedFilename());
  };

  const page = await open();
  await pick(page, "one");
  check("one file: it has none of the answers of the records", await pressed(page) === 0, await pressed(page));
  check("one file: it asks for the papers", /Choose the folder that holds one\.pdf/.test(await status(page)), await status(page));
  await chooseFolder(page, path.join(DIR, "files", "papers"));
  await page.waitForSelector(".page canvas");
  await page.click("#on");
  await page.waitForFunction(() => document.getElementById("at").textContent === "2 / 2");
  await answer(page, "coi", "yes");
  await page.fill("#coi-comment", 'says "none",\nin two lines');
  await answer(page, "fund", "no");
  await page.click("#write");
  check("one file: a name is asked for before the CSV", /name or initials/.test(await page.textContent("#saved")), await page.textContent("#saved"));
  await page.fill("#who", "CD");
  const back = await csv(page), row = saved(back)["one coi"];
  check("one file: the CSV has the answers", path.basename(back) === "set_CD.csv" && row.reported === "yes" && row.page === "2"
    && row.comment === 'says "none", in two lines' && row.annotator === "CD", row);
  check("one file: and an empty row for each other item", Object.values(saved(back)).filter((r) => r.reported).length === 2
    && Object.keys(saved(back)).join() === Object.keys(saved()).join(), Object.keys(saved(back)));

  await page.reload();
  await page.waitForSelector(".item");
  await pick(page, "one");
  check("one file: opened again, the answers and the name are there", await pressed(page) === 2 && await page.inputValue("#who") === "CD"
    && await page.inputValue("#coi-comment") === 'says "none", in two lines', await pressed(page));

  // a page made where the papers are not: their sizes are not in it
  const far = path.join(DIR, "far", "deep", "records.csv"), gone = path.join(DIR, "gone.html");
  fs.mkdirSync(path.dirname(far), { recursive: true });
  fs.copyFileSync(RECORDS, far);
  execFileSync(PYTHON, [cli, "annotate", far, "--html", gone], { stdio: "ignore" });
  const unsized = await open(gone);
  await pick(unsized, "one");
  await chooseFolder(unsized, path.join(DIR, "files", "other"));
  await unsized.waitForSelector(".page canvas");
  check("one file: ... also when the page was made without the papers", await unsized.evaluate(() => state.data.papers.every((p) => p.file_size === null))
    && await status(unsized) === "", await status(unsized));
  await unsized.context().close();

  // the papers of someone else: another name, other contents, or not there
  await chooseFolder(page, path.join(DIR, "files", "other"));
  await page.waitForSelector(".page canvas");
  check("one file: the same paper is found under another name", await status(page) === "", await status(page));
  await pick(page, "two");
  check("one file: another version of a paper is marked", /not the one/.test(await status(page)), await status(page));
  await pick(page, "three");
  check("one file: a paper that is not there is told", /three\.pdf is not among the 2 papers/.test(await status(page)), await status(page));

  // on another computer: the CSV brings the answers back, but not over newer ones
  const other = await open();
  await pick(other, "one");
  check("one file: another browser knows nothing of them", await pressed(other) === 0, await pressed(other));
  await other.waitForTimeout(1100);         // times are in seconds
  await answer(other, "coi", "unclear");
  await other.setInputFiles("#csv", back);
  await other.waitForFunction(() => /answers taken/.test(document.getElementById("saved").textContent));
  check("one file: a CSV is taken over, the newer answer stays", /^1 answers taken/.test(await other.textContent("#saved"))
    && await other.locator('.item[data-item="coi"] [data-answer="unclear"]').getAttribute("aria-pressed") === "true"
    && await other.locator('.item[data-item="fund"] [data-answer="no"]').getAttribute("aria-pressed") === "true", await other.textContent("#saved"));
  await other.setInputFiles("#csv", { name: "x.csv", mimeType: "text/csv", buffer: Buffer.from("a,b\n1,2\n") });
  await other.waitForFunction(() => /not a CSV saved by this page/.test(document.getElementById("saved").textContent));
  check("one file: another CSV is refused", await pressed(other) === 2, await pressed(other));
  const again = saved(await csv(other));
  check("one file: the next CSV has both", again["one coi"].reported === "unclear" && again["one fund"].reported === "no"
    && again["one fund"].annotator === "CD", [again["one coi"], again["one fund"]]);

  await pick(page, "one");
  await page.setInputFiles("#csv", path.join(DIR, "set_CD.csv"));
  await page.waitForFunction(() => /answers taken/.test(document.getElementById("saved").textContent));
  check("one file: a newer answer of a CSV takes the place of an older one", /^1 answers taken/.test(await page.textContent("#saved"))
    && await page.locator('.item[data-item="coi"] [data-answer="unclear"]').getAttribute("aria-pressed") === "true", await page.textContent("#saved"));

  // a browser that keeps nothing (its storage is full or closed): the CSV has every answer all the same
  const full = await open();
  await full.evaluate(() => { Storage.prototype.setItem = () => { throw new Error("full"); }; });
  await full.fill("#who", "KL");
  await pick(full, "one");
  const asks = (p) => p.evaluate(() => !window.dispatchEvent(new Event("beforeunload", { cancelable: true })));
  for (const [id, value] of [["coi", "no"], ["fund", "no"], ["reg", "no"], ["data", "unclear"]]) await answer(full, id, value);
  await full.fill("#data-comment", "two places");
  await full.keyboard.press("Tab");
  await full.waitForFunction(() => /4 so far/.test(document.getElementById("saved").textContent));
  check("one file: a browser that does not keep the answers says so", /^Not saved: this browser does not keep/.test(await full.textContent("#saved")) && await asks(full), await full.textContent("#saved"));
  await full.focus("#data-comment");
  await full.keyboard.type("!");                   // still being filled in when the CSV is saved
  const [last] = await Promise.all([full.waitForEvent("download"), full.evaluate(() => document.getElementById("write").click())]);     // the field keeps the focus until then
  await last.saveAs(path.join(DIR, "full.csv"));
  await full.waitForTimeout(50);
  const all = saved(path.join(DIR, "full.csv"));
  check("one file: ... and the CSV has all of them", ["coi", "fund", "reg", "data"].map((i) => all["one " + i].reported).join() === "no,no,no,unclear"
    && /two places/.test(all["one data"].comment) && all["one data"].comment.includes("!"), [all["one coi"], all["one data"]]);
  check("one file: ... after which it says so and may be closed", /^CSV saved/.test(await full.textContent("#saved")) && !(await asks(full)), await full.textContent("#saved"));

  // the button for the CSV stands out when 20 answers are in none yet, or when all papers are done
  const due = (p) => p.evaluate(() => document.getElementById("write").classList.contains("due"));
  const items = ["coi", "fund", "reg", "data"], copies = async (ids) => {
    const csvFile = path.join(DIR, `${ids.join("")}.csv`), html = path.join(DIR, `${ids.join("")}.html`);
    execFileSync(PYTHON, ["-c", `import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig", newline="")))
with open(sys.argv[2], "w", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, rows[0])
    out.writeheader()
    out.writerows(dict(r, paper_id=p) for p in sys.argv[3] for r in rows if r["paper_id"] == "two")`, RECORDS, csvFile, ids.join("")]);
    execFileSync(PYTHON, [cli, "annotate", csvFile, "--html", html], { stdio: "ignore" });
    return open(html);
  };
  const many = await copies(["a", "b", "c", "d", "e", "f"]), seen = [];
  await many.fill("#who", "MN");
  for (const id of ["a", "b", "c", "d", "e"]) {
    await many.click(`#papers button:text-matches("^${id}")`);
    for (const item of items) {
      await answer(many, item, "no");
      await many.waitForFunction((n) => document.getElementById("saved").textContent.includes(` ${n} new `), seen.length + 1);
      seen.push(await due(many));
    }
  }
  check("one file: with 20 answers in no CSV yet the button for it stands out", seen.length === 20 && seen.indexOf(true) === 19
    && /20 new since the last CSV: save it now/.test(await many.textContent("#saved")), [seen, await many.textContent("#saved")]);
  await many.reload();
  await many.waitForSelector(".item");
  const still = await due(many);
  await csv(many);
  check("one file: ... also when it is opened again, until the CSV is saved", still && !(await due(many)), still);
  // the same answers in another browser, from a CSV: they are in a CSV, and the button does not ask for one
  const given = await copies(["a", "b", "c", "d", "e", "f"]);
  await given.setInputFiles("#csv", await csv(many));
  await given.waitForFunction(() => /answers taken/.test(document.getElementById("saved").textContent));
  check("one file: answers taken from a CSV are not new", /^20 answers taken/.test(await given.textContent("#saved")) && !(await due(given)), await given.textContent("#saved"));
  await given.fill("#who", "MN");
  await given.click(`#papers button:text-matches("^f")`);
  await answer(given, "coi", "no");
  await given.waitForFunction(() => document.getElementById("saved").textContent.includes(" 1 new "));
  check("one file: ... the next one is the first new one", !(await due(given)), await given.textContent("#saved"));
  await given.context().close();
  await many.context().close();
  // a browser that keeps nothing: the button stands out as well
  const lost = await copies(["a", "b", "c", "d", "e", "f"]), lit = [];
  await lost.evaluate(() => { Storage.prototype.setItem = () => { throw new Error("full"); }; });
  await lost.fill("#who", "MN");
  for (const id of ["a", "b", "c", "d", "e"]) {
    await lost.click(`#papers button:text-matches("^${id}")`);
    for (const item of items) {
      await answer(lost, item, "no");
      await lost.waitForFunction((n) => document.getElementById("saved").textContent.includes(`(${n} so far)`), lit.length + 1);
      lit.push(await due(lost));
    }
  }
  check("one file: ... and in a browser that does not keep the answers", lit.length === 20 && lit.indexOf(true) === 19, lit);
  await lost.context().close();
  const single = await copies(["a"]);
  await single.fill("#who", "MN");
  await single.click("#papers button");
  seen.length = 0;
  const every = await single.evaluate(() => state.data.items.map((i) => i.id));
  for (const item of every) {
    await answer(single, item, "no");
    await single.waitForFunction((n) => document.getElementById("saved").textContent.includes(` ${n} new `), seen.length + 1);
    seen.push(await due(single));
  }
  check("one file: ... and when all papers are done", every.length > 3 && seen.indexOf(true) === every.length - 1, [every, seen]);
  // a CSV brings all other answers: the paper is done, and the one newer answer is in no CSV yet
  const rest = await copies(["a"]);
  await rest.fill("#who", "MN");
  await rest.waitForTimeout(1100);         // times are in seconds
  await rest.click("#papers button");
  await answer(rest, every[0], "yes");
  await rest.waitForFunction(() => document.getElementById("saved").textContent.includes(" 1 new "));
  const early = await due(rest);
  await rest.setInputFiles("#csv", await csv(single));
  await rest.waitForFunction(() => /answers taken/.test(document.getElementById("saved").textContent));
  check("one file: ... also when a CSV fills in the rest", !early && await due(rest), [early, await rest.textContent("#saved")]);
  await rest.context().close();
  await single.context().close();

  // the CSV sent back is a file of records like that of the server
  execFileSync(PYTHON, [cli, "annotate", back, "--folder", path.join(DIR, "files", "papers"), "--html", path.join(DIR, "again.html")]);
  check("one file: nothing was asked for on the network", sent.length === 0, sent);
  check("one file: no errors on the page", errors.length === 0, errors);
}

// the page on the web site: it has no task until a person opens one
async function onSite(browser) {
  const cli = path.join(ROOT, "src", "cli.py"), task = path.join(DIR, "judge.json");
  execFileSync(PYTHON, [cli, "annotate", RECORDS, "--task", task]);
  const empty = execFileSync(PYTHON, ["-c", "import sys; sys.path[:0] = sys.argv[1:]; sys.stdout.reconfigure(encoding='utf-8'); import annotate; print(annotate.one_page(None))",
    path.join(ROOT, "annotation")], { encoding: "utf8", maxBuffer: 1e8 });
  const site = http.createServer((q, r) => { r.setHeader("Content-Type", "text/html; charset=utf-8"); r.end(q.url === "/annotate/" ? empty : ""); });
  await new Promise((ready) => site.listen(0, "127.0.0.1", ready));
  const url = `http://127.0.0.1:${site.address().port}/annotate/`, sent = [], errors = [];
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true });
  context.setDefaultTimeout(10000);
  const page = await context.newPage();
  page.on("request", (r) => { if (!/^(blob|data):/.test(r.url())) sent.push(r.url()); });
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(url);
  await page.waitForSelector("#task", { state: "attached" });
  await page.evaluate(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector("#items p")); getSelection().removeAllRanges(); getSelection().addRange(r); });
  await page.waitForTimeout(100);           // words selected before there is a task: nothing to offer, and no error
  check("web site: it asks for the task file", /Open the task file/.test(await page.textContent("#items")) && await page.locator("[data-task]").count() === 0, await page.textContent("#items"));
  // [address, tab, what the other page is told] of the links to docs/judging.md
  const guide = (p) => p.locator('#items a[href$="/judging.html"]').evaluateAll((a) => a.map((x) => [x.href, x.target, x.rel]));
  const GUIDE = JSON.stringify([["https://jdaeyun.github.io/method-trace/judging.html", "_blank", "noopener noreferrer"]]);
  check("web site: a link to the guide for people who judge", JSON.stringify(await guide(page)) === GUIDE, JSON.stringify(await guide(page)));
  const wrong = async (name, change) => {
    const data = JSON.parse(fs.readFileSync(task, "utf8"));
    await page.setInputFiles("#task", { name, mimeType: "application/json", buffer: Buffer.from(change ? JSON.stringify(change(data)) : "{") });
    await page.waitForFunction((n) => document.querySelector("#items .warn").textContent.startsWith(n), name);
    return page.textContent("#items .warn");
  };
  check("web site: another file is refused", /not a task file/.test(await wrong("a.json")) && /not a task file/.test(await wrong("b.json", (d) => ({ ...d, format: "methodtrace-review" }))));
  check("web site: a task of a newer release is refused", /newer MethodTrace/.test(await wrong("c.json", (d) => ({ ...d, schema_version: 99 }))));
  check("web site: a task without its papers is refused", /not complete/.test(await wrong("d.json", (d) => ({ ...d, papers: [] }))));
  await page.setInputFiles("#task", task);
  await page.waitForSelector(".item");
  check("the same link in \"How to judge\"", JSON.stringify(await guide(page)) === GUIDE, JSON.stringify(await guide(page)));
  await chooseFolder(page, path.join(DIR, "files", "papers"));
  await page.click('#papers button:has-text("one")');
  await page.waitForSelector(".page canvas");
  await page.fill("#who", "EF");
  await page.click('.item[data-item="coi"] [data-answer="yes"]');
  await page.waitForFunction(() => /1 new/.test(document.getElementById("saved").textContent));

  await page.goto(url);
  await page.click('[data-task]:has-text("judge.json")');
  await page.waitForSelector(".item");
  await page.click('#papers button:has-text("one")');
  check("web site: next time it goes on with the task", await page.locator('[data-answer][aria-pressed="true"]').count() === 1 && await page.inputValue("#who") === "EF");
  const [file] = await Promise.all([page.waitForEvent("download"), page.click("#write")]);
  await file.saveAs(path.join(DIR, "site.csv"));
  check("web site: the CSV has the answer", file.suggestedFilename() === "judge_EF.csv" && saved(path.join(DIR, "site.csv"))["one coi"].reported === "yes", file.suggestedFilename());
  check("web site: it asked for nothing but itself", sent.every((s) => s === url || s.endsWith("/favicon.ico")), sent);
  check("web site: no errors on the page", errors.length === 0, errors);
  await context.close();
  site.close();
}

// words of the paper as evidence, and what is asked after an answer
async function evidence(browser) {
  const errors = [], context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true });
  context.setDefaultTimeout(10000);
  const page = await context.newPage(), item = (id) => page.locator(`.item[data-item="${id}"]`), value = (id) => page.inputValue("#" + id);
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(pathToFileURL(path.join(DIR, "set.html")).href);
  await page.waitForSelector(".item");
  await chooseFolder(page, path.join(DIR, "files", "papers"));
  const pick = async (name) => {
    await page.click(`#papers button:has-text("${name}")`);
    await page.waitForFunction((n) => document.getElementById("name").textContent.startsWith(n) && !/Opening/.test(document.getElementById("status").textContent), name);
  };
  // drag the mouse from the first letter of one text to behind the last letter of another
  // beside: so many points before the one and behind the other, in the margin
  const drag = async (first, last, beside = 0, where = ".words span") => {
    await page.waitForFunction(([w, a, b]) => [a, b].every((t) => [...document.querySelectorAll(w)].some((e) => e.textContent.includes(t))), [where, first, last]);
    const ends = await page.evaluate(([w, a, b]) => {
      const at = (text, end) => {
        const e = [...document.querySelectorAll(w)].find((x) => x.textContent.includes(text)), r = document.createRange(), n = e.textContent.indexOf(text);
        if (!end) e.scrollIntoView({ block: "center" });
        return () => {
          r.setStart(e.firstChild, end ? n + text.length - 1 : n);
          r.setEnd(e.firstChild, end ? n + text.length : n + 1);
          const q = r.getBoundingClientRect(), turned = !!e.closest('[data-main-rotation="90"]');       // then a line goes down
          return turned ? [q.left + q.width / 2, end ? q.bottom - 0.5 : q.top + 0.5] : [end ? q.right - 0.5 : q.left + 0.5, q.top + q.height / 2];
        };
      };
      return [at(a, false), at(b, true)].map((f) => f());
    }, [where, first, last]);
    ends[0][0] -= beside;
    ends[1][0] += beside;
    await page.mouse.move(...ends[0]);
    await page.mouse.down();
    await page.mouse.move((ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2, { steps: 5 });
    await page.mouse.move(...ends[1], { steps: 5 });
    check(`no button while the mouse is down (${first})`, await page.isHidden("#take"));
    await page.mouse.up();
    await page.waitForSelector("#take:not([hidden])");
  };

  await pick("words");
  await item("reg").locator("h4").click();
  await drag("We used", "profit tea,");
  check("the button names the item with the frame", await page.textContent("#take") === "Evidence for: Registration", await page.textContent("#take"));
  await page.keyboard.press("k");
  check("also when another item gets it", await page.textContent("#take") === "Evidence for: Funding received", await page.textContent("#take"));
  await page.keyboard.press("j");
  await page.click("#take");
  check("the words are the evidence, with a broken word made whole, and their page", await value("reg-evidence_note") === "We used one measurement of non-profit tea,"
    && await value("reg-page") === "2" && await page.isHidden("#take"), [await value("reg-evidence_note"), await value("reg-page")]);
  await drag("The first", "page.");
  await page.keyboard.press("e");
  check("more words are added, with their page", await value("reg-evidence_note") === "We used one measurement of non-profit tea, [...] The first page."
    && await value("reg-page") === "2, 1", [await value("reg-evidence_note"), await value("reg-page")]);
  await item("code").locator('[data-answer="yes"]').click();
  await item("fund").locator('[data-answer="yes"]').click();
  const guess = await value("fund-page");
  await drag("and a second", "measurement.", 20);
  await page.keyboard.press("e");
  check("a drag from margin to margin takes the line, and its page in place of a guess", guess === "1" && await value("fund-evidence_note") === "and a second measurement."
    && await value("fund-page") === "2", [guess, await value("fund-evidence_note"), await value("fund-page")]);
  await page.locator(".words span", { hasText: "The first page." }).dblclick();
  await page.waitForSelector("#take:not([hidden])");
  check("two clicks select a word", await page.evaluate(() => getSelection().toString().trim()) === "first", await page.evaluate(() => getSelection().toString()));
  await item("code").locator("h4").click();
  await drag("The first", "page.");
  await page.keyboard.press("n");
  check("the words stay selected when a key gives the answer", await page.isVisible("#take") && await page.evaluate(() => getSelection().toString().trim()) === "The first page.",
    await page.evaluate(() => getSelection().toString()));
  await page.click("#turn");
  await page.waitForFunction(() => { const w = document.querySelector(".words"); return w && w.dataset.mainRotation === "90"; });
  await item("data").locator("h4").click();
  await drag("The first", "page.");
  await page.click("#take");
  check("words of a turned page", await value("data-evidence_note") === "The first page." && await value("data-page") === "1", await value("data-evidence_note"));
  await page.evaluate(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector(".item h4")); getSelection().removeAllRanges(); getSelection().addRange(r); });
  await page.waitForTimeout(100);
  check("words that are not of the paper are not offered", await page.isHidden("#take"));

  await pick("four");
  await item("coi").locator("h4").click();
  await page.evaluate(() => { const p = [...document.querySelectorAll(".xml p")].find((x) => x.textContent.trim()), r = document.createRange(); r.selectNodeContents(p); getSelection().removeAllRanges(); getSelection().addRange(r); });
  await page.waitForSelector("#take:not([hidden])");
  const [words, heading] = await page.evaluate(() => { const p = [...document.querySelectorAll(".xml p")].find((x) => x.textContent.trim()); let h = p; while (h && h.tagName !== "H3") h = h.previousElementSibling || h.parentElement; return [p.textContent.trim(), h && h.textContent.trim()]; });
  await page.click("#take");
  check("in an XML paper they come with their heading", heading && await value("coi-evidence_note") === words && await value("coi-section") === heading, [words, heading, await value("coi-section")]);
  await page.evaluate(() => { document.querySelector(".xml p").textContent = "tea ".repeat(600); const r = document.createRange(); r.selectNodeContents(document.querySelector(".xml p")); getSelection().removeAllRanges(); getSelection().addRange(r); });
  await page.waitForSelector("#take:not([hidden])");
  check("a whole section is too long", await page.isDisabled("#take") && /Too long/.test(await page.textContent("#take")), await page.textContent("#take"));

  // what is asked after each answer
  await pick("two");
  const asked = (id) => item(id).locator(".more label").allTextContents();
  await item("coi").locator('[data-answer="yes"]').click();
  const yes = await asked("coi"), at = await value("coi-page");
  await item("coi").locator('[data-answer="no"]').click();
  check("yes asks for the place, no for a comment only", yes.join() === "Page,Section,Evidence,Comment" && (await asked("coi")).join() === "Comment", [yes, await asked("coi")]);
  await item("coi").locator('[data-answer="yes"]').click();
  await page.fill("#coi-page", "7");
  await item("coi").locator('[data-answer="no"]').click();
  check("a page that was only a guess goes with the yes, one a person wrote stays", at === "1" && (await asked("coi")).join() === "Page,Comment" && await value("coi-page") === "7", [at, await asked("coi")]);
  for (const id of ["fund", "reg", "data", "code"]) await item(id).locator('[data-answer="no"]').click();
  await item("reporting").locator('[data-answer="unclear"]').click();
  const count = () => page.locator('#papers li:has-text("two") .count').textContent();
  const before = await count();
  await page.fill("#reporting-comment", "two guidelines");
  // straight to another paper: the click must arrive though the list changes
  await page.click('#papers button:has-text("one")');
  await page.waitForFunction(() => document.getElementById("name").textContent === "one.pdf");
  check("an unclear without a comment is marked in the list, until it has one", before === "why?" && await count() === "done", [before, await count()]);

  // a CSV made with another definition of an item
  await page.fill("#who", "GH");
  const [file] = await Promise.all([page.waitForEvent("download"), page.click("#write")]);
  const old = path.join(DIR, "old.csv");
  await file.saveAs(old);
  const now = saved(old)["two reporting"].definition;
  fs.writeFileSync(old, fs.readFileSync(old, "utf8").replaceAll(now, "0123456789ab"));
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await page.waitForSelector(".item");
  await page.setInputFiles("#csv", old);
  await page.waitForFunction(() => /answers taken from old\.csv/.test(document.getElementById("saved").textContent));
  const told = await page.textContent("#saved");
  await page.click('#papers button:has-text("two")');
  const comments = [await value("reporting-comment"), await value("coi-comment")];
  const itemsVersion = /^version: "(.+)"$/m.exec(fs.readFileSync(path.join(__dirname, "..", "annotation", "items_transparency.yaml"), "utf8"))[1];
  check("answers to a definition that has changed are marked", /the definition of 1 has changed/.test(told) && comments[0] === `Definition changed (items ${itemsVersion}): please check this row. two guidelines`
    && comments[1] === "", [told, comments]);
  check("evidence: no errors on the page", errors.length === 0, errors);
  await context.close();
}

// an items file with an item on eligibility: "no" there is all that is asked
async function eligible(browser) {
  const items = path.join(DIR, "own.yaml"), one = (id, label, more = "") => `  - {id: ${id}, group: g, label: ${label}, reported_if: It is., not_if: "", status: active${more}}\n`;
  fs.writeFileSync(items, 'version: "1.0"\nitems:\n' + one("target", "A trial", ", eligibility: true") + one("cup", "Cups") + one("pot", "Pots"));
  const cli = path.join(ROOT, "src", "cli.py"), made = path.join(DIR, "own.html");
  execFileSync(PYTHON, [cli, "annotate", path.join(DIR, "own.csv"), path.join(DIR, "files", "papers"), "--items", items, "--html", made]);
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 } }), errors = [];
  context.setDefaultTimeout(10000);
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(pathToFileURL(made).href);
  await page.waitForSelector(".item");
  const answer = (item, value) => page.click(`.item[data-item="${item}"] [data-answer="${value}"]`);
  const count = () => page.locator('#papers button[aria-current="true"] .count').textContent();
  const shown = () => page.locator('.item[data-item="cup"] .def').first().isVisible();
  check("the guide says to answer the item on eligibility first", /Eligible\? Answer “A trial” first/.test(await page.textContent("details.guide")), await page.textContent("details.guide"));
  await answer("target", "yes");
  const yes = [await count(), await shown()];
  await answer("target", "no");
  const no = [await count(), await shown(), await page.textContent("#meta")];
  check("a paper that is not eligible needs no other answer", yes.join() === "1/3,true" && no.slice(0, 2).join() === "done,false" && /^1 of \d+ papers done/.test(no[2]), [yes, no]);
  await page.click("#next");
  check("the next paper asks for all items again", await count() === "0/3" && await shown(), [await count(), await shown()]);
  await answer("target", "unclear");
  check("an unclear eligibility asks for the other items too", await count() === "1/3", await count());
  await page.reload();
  await page.waitForSelector(".item");
  check("opened again, a paper that is not eligible is done: the next one is shown", await page.locator("#papers li").nth(1).locator('button[aria-current="true"]').count() === 1, await page.textContent("#papers"));
  // found only outside the Methods, then yes after all: the box goes when it is no longer ticked
  await answer("target", "yes");
  await answer("cup", "no");
  await page.check("#cup-outside_methods");
  await answer("cup", "yes");
  await page.click("#cup-outside_methods");
  check("the mark for outside the Methods goes, and the focus is on the answers", await page.locator("#cup-outside_methods").count() === 0
    && await page.evaluate(() => document.activeElement.closest(".item")?.dataset.item + " " + document.activeElement.dataset.answer) === "cup yes",
    await page.evaluate(() => document.activeElement.outerHTML.slice(0, 200)));
  check("eligibility: no errors on the page", errors.length === 0, errors);
  await context.close();
}

// an item that asks for a number: as one file, then settled with the server
async function numbers(browser) {
  const items = path.join(DIR, "numbers.yaml"), cli = path.join(ROOT, "src", "cli.py"), made = path.join(DIR, "numbers.html");
  fs.writeFileSync(items, `version: "1.0"
items:
  - {id: cup, group: g, label: Cups, reported_if: It is., not_if: "", status: active}
  - {id: I2, kind: number, group: g, label: The number, reported_if: "The main one, in percent.", not_if: "", status: active}
`);
  const list = path.join(DIR, "numbers.csv"), papers = path.join(DIR, "files", "papers");
  execFileSync(PYTHON, [cli, "annotate", list, papers, "--items", items, "--html", made]);
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true }), errors = [];
  context.setDefaultTimeout(10000);
  let page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(pathToFileURL(made).href);
  await page.waitForSelector(".item");
  const card = (name) => page.locator(`.item[data-item="${name}"]`), field = () => page.locator('[id="I2-value"]');
  const count = () => page.locator('#papers button[aria-current="true"] .count').textContent();
  const first = await page.locator('#papers button[aria-current="true"]').evaluate((b) => b.firstChild.textContent);
  check("number: the guide says how to write it", /Number: .*without a unit or % sign/.test(await page.textContent("details.guide")), await page.textContent("details.guide"));
  await page.keyboard.press("y");
  await page.keyboard.press("j");
  check("number: no field before the answer, and none for other items", await field().count() === 0 && await page.locator('[id="cup-value"]').count() === 0);
  await page.keyboard.press("y");
  check("number: after yes the field is ready to type, and the item is not done yet", await field().evaluate((e) => e === document.activeElement) && await count() === "1/2", await count());
  await page.keyboard.type("48,5%");
  await page.keyboard.press("Enter");
  check("number: what is not a number is refused with the reason, and can be corrected", /Only the number/.test(await card("I2").textContent()) && await field().inputValue() === "48,5%" && await count() === "1/2",
    [await card("I2").textContent(), await count()]);
  await field().fill(" \u221248.50 ");
  await page.keyboard.press("Enter");
  check("number: it is saved in one form, and the keys work again", await field().inputValue() === "-48.5" && await count() === "done" && !/Only the number/.test(await card("I2").textContent())
    && await card("I2").locator('[data-answer="yes"]').evaluate((e) => e === document.activeElement), [await field().inputValue(), await count()]);
  await field().fill("48.5%");
  await page.keyboard.press("Enter");
  const kept = [await card("I2").textContent(), await count()];
  check("number: a slip does not take away the number that is saved, and the page says so", /Not saved: -48\.5 stays\./.test(kept[0]) && kept[1] === "done", kept);
  await page.reload();
  await page.waitForSelector(".item");
  await page.locator("#papers button", { hasText: first }).first().click();
  check("number: still there when the page is opened again", await field().inputValue() === "-48.5" && await count() === "done", await count());
  await page.click('.item[data-item="I2"] [data-answer="no"]');
  const none = [await field().count(), await count()];
  await page.click('.item[data-item="I2"] [data-answer="yes"]');
  check("number: no takes the number away", none.join() === "0,done" && await field().inputValue() === "" && await count() === "1/2", [none, await field().inputValue()]);
  await field().fill("60");
  await field().press("Enter");
  const csv = async (who) => {
    await page.fill("#who", who);
    const [file] = await Promise.all([page.waitForEvent("download"), page.click("#write")]), to = path.join(DIR, `numbers_${who}.csv`);
    await file.saveAs(to);
    return to;
  };
  const one = await csv("AB");
  check("number: it is in the CSV", saved(one)[first + " I2"].value === "60" && saved(one)[first + " I2"].reported === "yes" && saved(one)[first + " cup"].value === "", saved(one)[first + " I2"]);
  await field().fill("61");
  await field().press("Enter");
  const two = await csv("CD"), text = fs.readFileSync(two, "utf8"), wrong = path.join(DIR, "wrong_number.csv");
  fs.writeFileSync(wrong, text.replace(",yes,61,", ",yes,61%,").replace(/T\d\d:\d\d:\d\dZ/g, "T23:59:59Z").replace(/20\d\d-\d\d-\d\dT/g, "2099-01-01T"));
  await page.setInputFiles("#csv", wrong);
  await page.waitForFunction(() => /answers taken/.test(document.getElementById("saved").textContent));
  check("number: a CSV with something else in its place: that row is left out", /; 1 rows left out/.test(await page.textContent("#saved")) && await field().inputValue() === "61", await page.textContent("#saved"));
  fs.writeFileSync(wrong, text.replace(",yes,61,", ",yes,62.50,").replace(/20\d\d-\d\d-\d\dT/g, "2099-01-01T"));
  await page.setInputFiles("#csv", wrong);
  await page.waitForFunction(() => document.getElementById("I2-value").value !== "61");
  check("number: a CSV with it in another form: taken in the form the page saves", await field().inputValue() === "62.5", await field().inputValue());
  const final = path.join(DIR, "numbers_final.csv");
  execFileSync(PYTHON, [cli, "agree", one, two, "--items", items, "--final", final, "--folder", papers]);
  if (running()) await stop();
  server = spawn(PYTHON, [cli, "annotate", final, "--items", items, "--no-browser", "--annotator", "AB + CD"]);
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(await new Promise((done) => server.stdout.on("data", (d) => { const at = String(d).match(/http:\S+/); if (at) done(at[0]); })));
  await page.waitForSelector(".item:not(.settled)");
  check("number: two numbers are settled together", (await card("I2").locator(".gave").allTextContents()).join() === "yes: 60,yes: 61" && await card("cup").isHidden(), await card("I2").textContent());
  await card("I2").locator('[data-take="1"]').click();
  await savedBy(page);
  const row = saved(final)[first + " I2"];
  check("number: one is taken over with its number", row.reported === "yes" && row.value === "61" && row.person1_value === "60" && await count() === "done", row);
  await page.locator('[id="I2-value"]').fill("60.25");
  await page.keyboard.press("Enter");
  await savedBy(page);
  check("number: the server saves it too", saved(final)[first + " I2"].value === "60.25", saved(final)[first + " I2"]);
  check("number: no errors on the page", errors.length === 0, errors);
  await context.close();
}

// the final answers of three people (methodtrace agree --final): with the server, then as one file
async function settle(browser) {
  const items = path.join(DIR, "own.yaml"), cli = path.join(ROOT, "src", "cli.py"), papers = path.join(DIR, "files", "papers"), final = path.join(DIR, "final.csv");
  // target, cup, pot of the papers one, four, three, two: nobody has to settle anything in the first
  const said = { AB: ["no - -", "yes yes no", "unclear no yes", "yes yes no"], CD: ["no - -", "yes no no", "unclear no no", "no - -"], EF: ["", "yes yes no", "", ""] };
  execFileSync(PYTHON, ["-c", `import json, sys; sys.path[:0] = [sys.argv[1] + "/annotation", sys.argv[1] + "/src"]
import annotate, records
from pathlib import Path
items, spec = annotate.load_items(sys.argv[3])
order = ["one", "four", "three", "two"]
for name, said in json.loads(sys.argv[5]).items():
    papers = sorted(annotate.named_papers([sys.argv[4]]), key=lambda p: order.index(p[0]) if p[0] in order else 9)[:4]
    r = records.RecordsFile(Path(sys.argv[2]) / (name + ".csv"), annotate.new_rows(papers, items, Path(sys.argv[2]) / "x.csv", sys.argv[3], "1.0"))
    for (paper, path), answers in zip(papers, said):
        for item, value in zip(items, answers.split()):
            if value != "-":
                place = {"evidence_note": name + " read of a cup", **({"page": "2"} if path.suffix == ".pdf" else {"section": "Results"})} if value == "yes" else {}
                r.save(paper, item["id"], dict(place, reported=value), name, "" if paper == "one" else "2026-12-01T00:00:00Z")
`, ROOT, DIR, items, papers, JSON.stringify(said)]);
  execFileSync(PYTHON, [cli, "agree", ...["AB", "CD", "EF"].map((n) => path.join(DIR, n + ".csv")), "--final", final]);
  const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true }), errors = [];
  context.setDefaultTimeout(10000);
  let page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  server = spawn(PYTHON, [cli, "annotate", final, "--no-browser", "--annotator", "AB + CD + EF"]);
  await page.goto(await new Promise((done) => server.stdout.on("data", (d) => { const at = String(d).match(/http:\S+/); if (at) done(at[0]); })));
  await page.waitForSelector(".item:not(.settled)");
  const seen = () => page.locator("#papers li:visible button").evaluateAll((all) => all.map((b) => b.firstChild.textContent + " " + b.querySelector(".count").textContent));
  const cards = () => page.locator(".item:visible").evaluateAll((all) => all.map((c) => c.dataset.item));
  const save = () => savedBy(page);
  check("settle: only papers and items with something to settle are shown", (await seen()).join() === "four 0/1,three 0/2,two 0/3" && (await cards()).join() === "cup", [await seen(), await cards()]);
  const cup = page.locator('.item[data-item="cup"]');
  check("settle: what each person had said", (await cup.locator(".gave").allTextContents()).join() === "yes,no,yes" && /AB: yes · Results\s*AB read of a cup/.test(await cup.locator(".said").textContent()), await cup.locator(".said").textContent());
  await page.keyboard.press("j");
  await page.keyboard.press("k");
  await page.keyboard.press("n");
  await save();
  check("settle: keys answer what is open, not what is settled", saved(final)["four cup"].reported === "no" && saved(final)["four pot"].annotator === "AB + CD + EF" && saved(final)["four pot"].saved_at === "2026-12-01T00:00:00Z", saved(final)["four pot"]);
  await cup.locator('[data-take="2"]').click();
  await save();
  let row = saved(final)["four cup"];
  check("settle: an answer taken over comes with its evidence", row.reported === "yes" && row.evidence_note === "EF read of a cup" && row.section === "Results" && row.annotator === "AB + CD + EF" && row.person2_reported === "no", row);
  await page.check("#all");
  check("settle: the settled items are there when asked for, without buttons", (await cards()).join() === "target,cup,pot" && await page.locator('.item[data-item="pot"] button').count() === 0, await cards());
  await page.click("#next");
  await page.waitForSelector(".page canvas");
  check("settle: the next paper with something to settle", /^three/.test(await page.textContent("#name")) && (await cards()).join() === "target,pot", [await page.textContent("#name"), await cards()]);
  await page.keyboard.press("j");
  await page.keyboard.press("y");
  await save();
  row = saved(final);
  check("settle: j goes past a settled item", row["three pot"].reported === "yes" && row["three target"].reported === "" && row["three cup"].annotator === "AB + CD", [row["three pot"], row["three target"]]);
  await page.click('.item[data-item="target"] [data-answer="yes"]');
  await page.click("#next");
  await page.waitForFunction(() => /^two/.test(document.getElementById("name").textContent) && document.querySelector(".page canvas"));
  await page.locator('.item[data-item="target"] .said button:has-text("p. 2")').first().click();
  await page.waitForFunction(() => document.getElementById("at").textContent === "2 / 2");
  await page.click('.item[data-item="target"] [data-take="1"]');
  await save();
  check("settle: not eligible, so nothing else is asked", (await seen()).join() === "four done,three done,two done" && /^3 of 3 papers settled · .*: 1/.test(await page.textContent("#meta")), [await seen(), await page.textContent("#meta")]);
  await page.reload();
  await page.waitForSelector(".item:not(.settled)");
  check("settle: all done, it opens at the first paper that had something", /^four/.test(await page.textContent("#name")), await page.textContent("#name"));
  row = saved(final);
  await page.evaluate(() => showPaper(0));      // not in the list: nothing is open in it
  await page.keyboard.press("y");
  await page.evaluate(() => showPaper(1));
  await page.keyboard.press("u");
  await save();
  check("settle: keys change nothing in a paper that is settled", JSON.stringify(saved(final)["one target"]) === JSON.stringify(row["one target"]) && saved(final)["four cup"].reported === "unclear", saved(final)["one target"]);
  await stop();

  // the same as one file
  const made = path.join(DIR, "final.html");
  execFileSync(PYTHON, [cli, "annotate", final, "--html", made]);
  await page.close();
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(pathToFileURL(made).href);
  await page.waitForSelector(".item:not(.settled)");
  check("settle, one file: what was settled on the page is open again", (await seen()).join() === "four 0/1,three 0/2,two 0/3", await seen());
  await page.fill("#who", "AB+CD");
  await page.click('.item[data-item="cup"] [data-take="1"]');
  const [file] = await Promise.all([page.waitForEvent("download"), page.click("#write")]);
  const sent = path.join(DIR, "sent.csv");
  await file.saveAs(sent);
  const got = saved(sent), own = saved(final), columns = Object.keys(own["four cup"]);
  check("settle, one file: the CSV has the same columns, the settled answers and those of each person", Object.keys(got["four cup"]).join() === columns.join()
    && got["four cup"].reported === "no" && got["four cup"].annotator === "AB+CD" && got["four cup"].person3_evidence_note === "EF read of a cup"
    && ["three cup", "one target", "one cup"].every((k) => columns.every((c) => c === "file" || c === "items_file" || got[k][c] === own[k][c])), [got["three cup"], own["three cup"]]);
  check("settle, one file: files by their names, without their folders", got["three cup"].file === "three.pdf" && got["three cup"].items_file === "own.yaml", [got["three cup"].file, got["three cup"].items_file]);
  check("settle, one file: the names beside answers without a time (a workbook has none) stay", got["one target"].annotator === "AB + CD" && got["one target"].saved_at === "", got["one target"]);
  check("settle: no errors on the page", errors.length === 0, errors);
  await context.close();
}

// something that never ends would hold the job for hours without a word on where
setTimeout(() => {
  console.log("NG  stopped: not at its end after 5 minutes; the last check that ended is above");
  if (running()) server.kill();
  process.exit(1);
}, 5 * 60000).unref();
process.exitCode = 1;       // unless it comes to its end: a promise nobody keeps would end it without a word
main().catch((err) => { console.log("NG  stopped: " + err.message); failed++; }).finally(() => {
  if (running()) server.kill();
  fs.rmSync(DIR, { recursive: true, force: true });
  console.log(`${passed}/${passed + failed} passed`);
  process.exit(failed ? 1 : 0);
});
