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
  try { await look(browser); await alone(browser); await onSite(browser); } finally { await browser.close(); if (running()) await stop(); }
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
  const open = async () => {
    const context = await browser.newContext({ viewport: { width: 1400, height: 800 }, acceptDownloads: true });
    context.setDefaultTimeout(10000);
    const page = await context.newPage();
    page.on("request", (r) => { if (!/^(file|blob|data):/.test(r.url())) sent.push(r.url()); });
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await page.goto(pathToFileURL(made).href);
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
  await page.setInputFiles("#folder", path.join(DIR, "files", "papers"));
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

  // the papers of someone else: another name, other contents, or not there
  await page.setInputFiles("#folder", path.join(DIR, "files", "other"));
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
  check("web site: it asks for the task file", /Open the task file/.test(await page.textContent("#items")) && await page.locator("[data-task]").count() === 0, await page.textContent("#items"));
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
  await page.setInputFiles("#folder", path.join(DIR, "files", "papers"));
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

process.exitCode = 1;       // unless it comes to its end: a promise nobody keeps would end it without a word
main().catch((err) => { console.log("NG  stopped: " + err.message); failed++; }).finally(() => {
  if (running()) server.kill();
  fs.rmSync(DIR, { recursive: true, force: true });
  console.log(`${passed}/${passed + failed} passed`);
  process.exit(failed ? 1 : 0);
});
