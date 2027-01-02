// The annotation page (annotate.html): the papers, the items to judge and
// the paper itself. MIT licence.
"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined && k !== false)
    e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
};

// ---------- where the papers and the answers are ----------
// The rest of the page knows only these three: another place (a page that
// needs no Python) needs other three.
const server = {
  async load() { return reply(await fetch("data")); },
  // {data, same: the file is the one the records were started with, open: opens it by itself}
  async paper(n) {
    const r = await fetch("paper/" + n);
    if (!r.ok) await reply(r);
    return { data: await r.arrayBuffer(), same: r.headers.get("X-Same-File") === "yes", open: () => window.open("paper/" + n, "_blank", "noopener") };
  },
  async save(answer) {
    return reply(await fetch("save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(answer) }));
  },
};
async function reply(r) {
  const got = await r.json();
  if (!r.ok) throw Object.assign(new Error(got.error), { told: true });
  return got;
}

// The page without a server: one file with its task (methodtrace annotate
// --html), or on the web site, where a task file is opened. The papers are in a
// folder the person chooses, the answers in this browser until they are
// saved as a CSV of the same kind as the server writes (annotation/records.py).
function onePage(data) {
  const told = (text, button) => Object.assign(new Error(text), { told: true, button });
  const key = (what) => `${data.page_id}:${what}`, rowKey = (paper, item) => `row\u0001${paper}\u0001${item}`;
  const keep = (what, value) => browserKeep(key(what), value), kept = (what) => browserKept(key(what));
  const FILLED = data.columns.slice(data.columns.indexOf("reported"), data.columns.indexOf("annotator"));
  const rows = new Map(), hashes = new Map();        // rows: what is answered, {values, annotator, saved_at, at}
  const unkept = new Set();        // the rows this browser did not keep (its storage is full or closed): only the page has them
  let files = null, last = Number(kept("csv")) || 0;
  const tidy = (value) => value.replace(/[\p{C}\p{Z}\s]+/gu, " ").trim();      // one line, as records.py
  const chooser = () => el("button", { type: "button", onclick: () => $("folder").click() }, "Choose the folder…");
  const unsent = () => [...rows.values()].filter((r) => r.at > last).length;
  // the button stands out when many answers are in no CSV yet, or any when all papers are done; whether it does
  const remind = () => {
    const n = unsent(), due = n >= MANY_UNSENT || n > 0 && data.papers.every((p) => answered(p.id) >= needed(p.id).length);
    $("write").classList.toggle("due", due);
    return due;
  };
  const hold = (k, row) => {
    rows.set(k, row);
    unkept.add(k);
    for (const one of unkept) if (keep(one, JSON.stringify(rows.get(one)))) unkept.delete(one);
  };
  const put = (paper, item, row) => {
    hold(rowKey(paper, item), row);
    Object.assign(recordOf(paper, item), Object.fromEntries(FILLED.map((c) => [c, row.values[c] || ""])));
  };
  const each = function* () { for (const p of data.papers) for (const i of data.items) yield [p, i]; };

  async function hash(file) {
    if (!hashes.has(file)) hashes.set(file, crypto.subtle.digest("SHA-256", await file.arrayBuffer())
      .then((d) => [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("")));
    return hashes.get(file);
  }
  // [file, it is the one the records were started with (null: not known)]
  async function find(paper) {
    const named = files.filter((f) => f.name.toLowerCase() === paper.file.toLowerCase());
    if (!paper.file_sha256 || !window.crypto || !crypto.subtle) return [named[0], null];
    const others = files.filter((f) => !named.includes(f) && (!paper.file_size || f.size === paper.file_size));
    for (const f of [...named, ...others]) if (await hash(f) === paper.file_sha256) return [f, true];
    return [named[0], false];
  }

  const cell = (v) => (/[",\r\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  function csv() {
    const out = [data.columns];
    for (const [p, i] of each()) {
      const r = rows.get(rowKey(p.id, i.id)) || { values: {} };
      const row = { paper_id: p.id, item_id: i.id, label: i.label, status: i.status, ...r.values, annotator: r.annotator || (r.saved_at ? data.annotator : ""),
        saved_at: r.saved_at, ...ofPeople(p.id, i.id), file: p.file, file_sha256: p.file_sha256, items_file: data.items_file, items_version: data.items_version, definition: i.definition };
      out.push(data.columns.map((c) => row[c] || ""));
    }
    return "\ufeff" + out.map((r) => r.map(cell).join(",") + "\r\n").join("");
  }
  // the further columns of a file of several people (annotation/agree.py)
  function ofPeople(paper, item) {
    const one = data.decide && data.decide.papers[paper][item], out = {};
    if (!one) return out;
    out.settled_by = one.settled_by;
    one.said.forEach((got, n) => {
      out[`person${n + 1}_annotator`] = data.decide.names[n];
      for (const [c, v] of Object.entries(got)) out[`person${n + 1}_${c}`] = v;
    });
    return out;
  }
  function parse(text) {
    const out = [[]];
    for (const [, quoted, plain, end] of text.matchAll(/(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r?\n|$)/g)) {
      out[out.length - 1].push(quoted === undefined ? plain : quoted.replace(/""/g, '"'));
      if (!end) break;
      if (end !== ",") out.push([]);
    }
    const [header, ...body] = out.filter((r) => r.length > 1);
    return [header || [], body.map((r) => Object.fromEntries(header.map((c, n) => [c, r[n] || ""])))];
  }
  async function open(file) {
    let text;
    try { text = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()); } catch (err) { throw told(`${file.name} is not a UTF-8 file.`); }
    const [header, body] = parse(text.replace(/^\ufeff/, ""));
    if (!data.columns.every((c) => header.includes(c) || c === "value")) throw told(`${file.name} is not a CSV saved by this page.`);
    const known = new Map([...each()].map(([p, i]) => [rowKey(p.id, i.id), i])), time = (t) => (/^\d{4}-\d\d-\d\dT[\d:]{8}Z$/.test(t || "") ? t : "");
    let taken = 0, unknown = 0, changed = 0;
    for (const r of body) {
      const k = rowKey(r.paper_id, r.item_id), own = rows.get(k);
      if (!FILLED.some((c) => r[c]) && !r.saved_at) continue;
      if (!known.has(k) || FILLED.some((c) => r[c] && data.choices[c] && !data.choices[c].includes(r[c])) || tidyNumber(r.value || "") === null) { unknown++; continue; }
      if (settled(r.paper_id, r.item_id) || (own && time(own.saved_at) >= time(r.saved_at))) continue;      // the newer answer stays
      // the same words as upgrade_workbook.py
      if (r.definition !== known.get(k).definition) {
        r.comment = `Definition changed (items ${data.items_version}): please check this row.` + (r.comment ? " " + r.comment : "");
        changed++;
      }
      put(r.paper_id, r.item_id, { values: Object.fromEntries(FILLED.map((c) => [c, c === "value" ? tidyNumber(r[c] || "") : r[c] || ""])), annotator: r.annotator, saved_at: r.saved_at, at: 0 });      // at 0: it is in a CSV
      taken++;
    }
    if (!data.annotator && body.some((r) => r.annotator)) name(body.find((r) => r.annotator).annotator);
    remind();
    showPaper(state.paper);
    return `${taken} answers taken from ${file.name}` + (changed ? `; the definition of ${changed} has changed: see their comments` : "") + (unknown ? `; ${unknown} rows left out: not of this page, or not one of the answers` : "");
  }
  function name(value) {
    data.annotator = $("who").value = tidy(value);
    keep("who", data.annotator);
  }

  $("file").hidden = false;
  $("who").addEventListener("change", (e) => { name(e.target.value); });
  $("choose").addEventListener("click", () => $("folder").click());
  $("folder").addEventListener("change", (e) => {
    files = [...e.target.files].filter((f) => /\.(pdf|xml|nxml)$/i.test(f.name));
    hashes.clear();
    $("choose").textContent = `${files.length} papers chosen`;
    e.target.value = "";
    openPaper(state.paper);
  });
  $("read").addEventListener("click", () => $("csv").click());
  $("csv").addEventListener("change", (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) open(file).then((text) => tell(text), (err) => tell(err.message, el("button", { type: "button", onclick: () => $("csv").click() }, "Choose another")));
  });
  $("write").addEventListener("click", async () => {
    if (document.activeElement) document.activeElement.blur();      // a field still being filled in counts
    while (saving) await null;
    if (!data.annotator) { $("who").focus(); return tell("Write your name or initials first: they stand beside each answer.", null, true); }
    const url = URL.createObjectURL(new Blob([csv()], { type: "text/csv" }));
    el("a", { href: url, download: `${data.name.replace(/\.csv$/, "")}_${data.annotator.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "")}.csv` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    last = Date.now();
    keep("csv", String(last));
    unkept.clear();
    remind();
    const open = data.papers.reduce((n, p) => n + unexplained(p.id), 0);
    tell("CSV saved: look in your downloads" + (open ? ` · ${open} “unclear” without a comment` : ""));
  });
  return {
    async load() {
      state.data = data;
      for (const [paper, items] of Object.entries(data.final || {})) for (const [item, row] of Object.entries(items)) {
        rows.set(rowKey(paper, item), { ...row, at: 0 });
        Object.assign(recordOf(paper, item), row.values);
      }
      for (const [p, i] of each()) {
        const row = kept(rowKey(p.id, i.id));
        if (row) put(p.id, i.id, JSON.parse(row));
      }
      name(kept("who") || "");
      remind();
      return data;
    },
    async paper(n) {
      const paper = data.papers[n];
      if (!files) throw told(`Choose the folder that holds ${paper.file}. The papers stay on this computer.`, chooser());
      const [file, same] = await find(paper);
      if (!file) throw told(`${paper.file} is not among the ${files.length} papers chosen.`, chooser());
      return { data: await file.arrayBuffer(), same: same !== false, open() {
        const url = URL.createObjectURL(file);
        window.open(url, "_blank", "noopener");
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      } };
    },
    async save({ paper, item, values }) {
      const old = rows.get(rowKey(paper, item)) || { values: {} };
      const row = { values: { ...old.values, ...Object.fromEntries(Object.entries(values).map(([c, v]) => [c, tidy(v)])) }, annotator: data.annotator,
        saved_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"), at: Date.now() };
      hold(rowKey(paper, item), row);
    },
    unkept: () => unkept.size,
    saved() {
      const n = unsent(), due = remind();
      if (unkept.size) return tell(`Not saved: this browser does not keep the answers (${unkept.size} so far). Save the CSV before you close the page.`, null, true);
      tell("Kept in this browser" + (n ? ` · ${n} new since the last CSV` : "") + (due ? ": save it now" : ""));
    },
  };
}

const MANY_UNSENT = 20;      // so many answers in no CSV yet: the page asks to save one
const browserKeep = (what, value) => { try { localStorage.setItem("methodtrace-annotation:" + what, value); return true; } catch (err) { return false; } };
const browserKept = (what) => { try { return localStorage.getItem("methodtrace-annotation:" + what); } catch (err) { return null; } };

// how to judge, for the people who do it (docs/judging.md)
const guideLink = (text) => el("a", { href: "https://jdaeyun.github.io/method-trace/judging.html", target: "_blank", rel: "noopener noreferrer" }, text);

// ---------- the task file ----------
const TASK_VERSION = 2;
function checkTask(data, name) {
  const list = (x, ...fields) => Array.isArray(x) && x.length > 0 && x.every((i) => i && fields.every((f) => typeof i[f] === "string"));
  if (!data || data.format !== "methodtrace-annotation" || !/^[0-9a-f]{16}$/.test(data.page_id)) throw new Error(`${name} is not a task file of methodtrace annotate.`);
  if (data.schema_version > TASK_VERSION) throw new Error(`${name} was made by a newer MethodTrace than this page. Ask for the page of the same release (methodtrace annotate --html).`);
  if (!list(data.papers, "id", "file", "file_sha256") || !list(data.items, "id", "label", "reported_if") || !Array.isArray(data.columns)
    || !data.items.every((i) => Array.isArray(i.fields)) || !data.choices || !Array.isArray(data.choices.reported) || !Array.isArray(data.notes) || !data.help)
    throw new Error(`${name} is not complete.`);
  if (data.decide && !(data.final && Array.isArray(data.decide.names) && data.papers.every((p) => data.items.every((i) => {
    const one = ((data.decide.papers || {})[p.id] || {})[i.id];
    return one && Array.isArray(one.said) && one.said.length === data.decide.names.length;
  })))) throw new Error(`${name} is not complete.`);
  return Object.assign(data, { records: {}, annotator: "" });
}
const tasksKept = () => { try { return JSON.parse(browserKept("tasks")) || []; } catch (err) { return []; } };
// a page without a task: open one, or go on with one opened before in this browser
function askTask() {
  const wrong = el("p", { class: "warn", role: "alert" });
  const use = (text, name) => {
    let data;
    try { data = JSON.parse(text); } catch (err) { data = null; }
    try { checkTask(data, name); } catch (err) { return void wrong.replaceChildren(err.message); }
    browserKeep(data.page_id + ":task", text);
    browserKeep("tasks", JSON.stringify([{ id: data.page_id, name }, ...tasksKept().filter((t) => t.id !== data.page_id)]));
    begin(onePage(data));
  };
  const input = el("input", { type: "file", id: "task", accept: ".json,application/json", hidden: true, onchange: async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) use(await file.text(), file.name);
  } });
  const old = tasksKept().filter((t) => browserKept(t.id + ":task"));
  $("items").replaceChildren(el("h2", {}, "Judge papers for MethodTrace"),
    el("p", {}, "Open the task file (.json) you were given: the list of papers, and what to look for in them. New to this? ", guideLink("How it is done"), "."), input,
    el("button", { type: "button", onclick: () => input.click() }, "Open the task file…"), wrong,
    ...(old.length ? [el("h3", {}, "Opened before in this browser"), ...old.map((t) => el("p", {}, el("button", { type: "button", "data-task": t.id,
      onclick: () => use(browserKept(t.id + ":task"), t.name) }, "Go on with " + t.name)))] : []),
    el("p", { class: "guide" }, "The task, the papers and your answers stay on this computer: this page sends nothing. When you are done, save the CSV and send it back yourself."));
  $("name").textContent = "";
  $("tab").hidden = true;
}

// ---------- the answers ----------
const state = { data: null, paper: 0, item: 0 };        // paper, item: the numbers of those shown
const paperNow = () => state.data.papers[state.paper];
const recordOf = (paper, item) => ((state.data.records[paper] = state.data.records[paper] || {})[item] = state.data.records[paper][item] || {});
// "unclear" needs a reason
const unexplained = (paper) => needed(paper).filter((i) => { const r = recordOf(paper, i.id); return r.reported === "unclear" && !(r.comment || "").trim(); }).length;
// an item that asks for a number is answered with yes only when the number is there
const asksNumber = (item) => item.fields.includes("value");
const complete = (item, rec) => !!rec.reported && !(asksNumber(item) && rec.reported === "yes" && !rec.value);
// as tidy_number of annotation/records.py: "48.50" -> "48.5"; null: not only a number
const tidyNumber = (text) => {
  const plainText = text.trim().replace("\u2212", "-");
  return !plainText ? "" : /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d{1,2})?$/.test(plainText) ? String(Number(plainText)) : null;
};
// several people settle their answers (annotation/agree.py): an answer all of them gave is final
const settled = (paper, item) => !!state.data.decide && state.data.decide.papers[paper][item].settled_by !== "discussion";
const listed = (p) => !state.data.decide || state.data.items.some((i) => !settled(p.id, i.id));
// a paper that is not eligible needs no other answer
const stopped = (paper) => !!state.data.eligibility && recordOf(paper, state.data.eligibility).reported === "no";
const needed = (paper) => state.data.items.filter((i) => !settled(paper, i.id) && (i.id === state.data.eligibility || !stopped(paper)));
const answered = (paper) => needed(paper).filter((i) => complete(i, (state.data.records[paper] || {})[i.id] || {})).length;

// what is not saved yet, the newest answer of each paper and item; one request at a time
const waiting = new Map();
let saving = false, trouble = false;
function change(paper, item, values) {
  Object.assign(recordOf(paper, item), values);
  const key = paper + "\u0001" + item;
  waiting.set(key, { paper, item, values: { ...((waiting.get(key) || {}).values), ...values } });
  countPapers();
  save();
}
async function save() {
  if (saving) return;
  saving = true;
  while (waiting.size) {
    const [key, answer] = waiting.entries().next().value;
    waiting.delete(key);
    tell("Saving…");
    try {
      await source.save(answer);
      trouble = false;
    } catch (err) {
      const newer = waiting.get(key);     // given while this one was on its way
      waiting.set(key, newer ? { ...newer, values: { ...answer.values, ...newer.values } } : answer);
      trouble = true;
      tell("Not saved: " + (err.told ? err.message : "methodtrace annotate does not answer. If it was stopped, start it again and open its new address; what is not saved yet has to be answered again."),
        el("button", { type: "button", onclick: save }, "Try again"));
      break;
    }
  }
  saving = false;
  if (trouble) return;
  if (source.saved) source.saved(); else tell(`Saved in ${state.data.name}`);
}
function tell(text, button, warn) {
  $("saved").classList.toggle("warn", !!(button || warn));
  $("saved").replaceChildren(text, ...(button ? [" ", button] : []));
}
window.addEventListener("beforeunload", (e) => { if (waiting.size || saving || (source && source.unkept && source.unkept())) e.preventDefault(); });

// ---------- papers and items ----------
function listPapers() {
  $("papers").replaceChildren(...state.data.papers.map((p, n) => {
    return el("li", { hidden: !listed(p) }, el("button", { type: "button", "aria-current": String(n === state.paper), onclick: () => showPaper(n) },
      p.id, el("span", { class: "count" })));
  }));
  countPapers();
}
// changes only words, so that a click on its way still finds its button
function countPapers() {
  state.data.papers.forEach((p, n) => {
    const all = needed(p.id).length, got = answered(p.id), open = unexplained(p.id), count = $("papers").children[n].querySelector(".count");
    count.textContent = got < all ? `${got}/${all}` : open ? "why?" : "done";
    count.className = "count" + (got < all ? "" : open ? " ask" : " done");
    count.title = open ? `${open} “unclear” without a comment` : "";
  });
  const all = state.data.papers.filter(listed), done = all.filter((p) => answered(p.id) === needed(p.id).length).length;
  $("items").classList.toggle("only", stopped(paperNow().id));
  $("meta").textContent = `${done} of ${all.length} papers ` + (state.data.decide ? `settled · other papers, with nothing to settle: ${state.data.papers.length - all.length}` : "done") + (state.data.annotator && !source.saved ? ` · ${state.data.annotator}` : "");
}

function showPaper(n) {
  state.paper = n;
  const asked = needed(paperNow().id), open = (i) => { if (!asked.includes(i)) return false; const r = recordOf(paperNow().id, i.id); return !complete(i, r) || (r.reported === "unclear" && !r.comment); };
  const d = state.data, next = d.papers.findIndex((p, k) => k > n && listed(p));
  state.item = Math.max(0, d.items.findIndex(open), d.items.findIndex(open) < 0 ? d.items.findIndex((i) => !settled(paperNow().id, i.id)) : 0);
  listPapers();
  const parts = [el("h2", {}, paperNow().id), el("details", { class: "guide", open: n === 0 && !answered(paperNow().id) },
    el("summary", {}, d.decide ? "How to settle" : "How to judge"),
    d.decide && el("p", {}, `Here are the items to which ${d.decide.names.slice(0, -1).join(", ")} and ${d.decide.names[d.decide.names.length - 1]} gave different answers, or one of them none, or “unclear”. Look at the paper together, then give the final `,
      "answer, or take over the one that is right. What each had answered stays in the file, so say in the comment why you decided as you did."),
    el("p", {}, el("b", {}, "Where to look: "), d.scope),
    d.notes.map((note) => el("p", {}, el("b", {}, note.label + ": "), note.text)),
    el("p", {}, el("b", {}, "Answers: "), `yes = reported; no = not reported; unclear = you cannot decide (say why in the comment); n/a = the item cannot apply to this paper (${d.na}).`),
    Object.entries(d.help).map(([c, help]) => el("p", {}, el("b", {}, LABELS[c] + ": "), help)),
    d.eligibility && !settled(paperNow().id, d.eligibility) && el("p", {}, el("b", {}, "Eligible? "), `Answer “${d.items.find((i) => i.id === d.eligibility).label}” first. If it is no, the paper needs no other answer.`),
    el("p", {}, "Do not look at what the tool found in a paper before you have judged it.", !d.decide && " Judge the papers in the order given."),
    el("p", {}, "Evidence: select the words in the paper and press the button beside them, or ", el("kbd", {}, "e"), ". They go to the item with the blue frame, with their ",
      "page or heading."),
    el("p", {}, "Keys: ", el("kbd", {}, "y"), " ", el("kbd", {}, "n"), " ", el("kbd", {}, "u"), " ", el("kbd", {}, "a"), " answer the item with the blue frame (a: n/a), ",
      el("kbd", {}, "j"), " ", el("kbd", {}, "k"), " next and previous item."),
    el("p", {}, guideLink("The whole guide"), " (on the web)"))];
  let group = null;
  const fixed = (item) => settled(paperNow().id, item.id), hidden = d.items.filter(fixed).length;
  d.items.forEach((item, k) => {
    if (item.group !== group) {
      group = item.group;
      parts.push(el("h3", { class: d.items.every((i) => i.group !== group || fixed(i)) ? "settled" : "" }, group));
    }
    parts.push(el("div", { class: "item" + (item.id === d.eligibility ? " first" : "") + (fixed(item) ? " settled" : ""), "data-n": k, "data-item": item.id, onfocusin: () => mark(k), onclick: () => mark(k) }));
  });
  if (hidden) parts.push(el("p", { class: "guide" }, el("label", {}, el("input", { type: "checkbox", id: "all", onchange: (e) => $("items").classList.toggle("all", e.target.checked) }),
    ` Show the items that are settled already (${hidden})`)));
  $("items").classList.remove("all");
  parts.push(el("button", { type: "button", id: "next", hidden: next < 0, onclick: () => showPaper(next) }, "Next paper →"));
  $("items").replaceChildren(...parts);
  d.items.forEach((_, k) => fill(k));
  $("items").scrollTop = 0;
  mark(state.item, state.item > 0);
  openPaper(n);
}
const card = (k) => $("items").querySelector(`.item[data-n="${k}"]`);
function mark(k, scroll) {
  if (settled(paperNow().id, state.data.items[k].id)) return;
  state.item = k;
  if (!take.hidden) offer();        // it names the item
  for (const c of $("items").querySelectorAll(".item")) c.classList.toggle("now", Number(c.dataset.n) === k);
  if (scroll) card(k).scrollIntoView({ block: "nearest" });
}

// WebKit takes the selection away when something else gets the focus
function focusOn(node) {
  const s = window.getSelection(), was = s.isCollapsed ? null : [s.anchorNode, s.anchorOffset, s.focusNode, s.focusOffset];
  node.focus({ preventScroll: true });
  if (was && s.isCollapsed) { s.setBaseAndExtent(...was); offer(); }
}

const LABELS = { value: "Number", page: "Page", section: "Section", tool_names: "Tool names", use_basis: "Basis of the use", analysis_step: "Step checked",
                 evidence_note: "Evidence", comment: "Comment", outside_methods: "Only outside the Methods" };
function fill(k) {
  const paper = paperNow(), item = state.data.items[k], rec = recordOf(paper.id, item.id), id = (c) => `${item.id}-${c}`;
  const set = (values) => change(paper.id, item.id, values);
  const text = (c, attrs = {}) => { const e = el("input", { id: id(c), type: "text", onchange: (ev) => set({ [c]: ev.target.value }), ...attrs }); e.value = rec[c] || ""; return e; };
  const area = (c, hint) => { const e = el("textarea", { id: id(c), placeholder: hint, onchange: (ev) => set({ [c]: ev.target.value }) }); e.value = rec[c] || ""; return e; };
  const choice = (c) => { const e = el("select", { id: id(c), onchange: (ev) => set({ [c]: ev.target.value }) },
    ["", ...state.data.choices[c]].map((v) => el("option", { value: v }, v))); e.value = rec[c] || ""; return e; };
  // what is not there has no place in the paper: "no" and n/a ask for a comment only
  if (settled(paper.id, item.id)) return card(k).replaceChildren(el("h4", {}, item.label), said(paper, item));
  const yes = rec.reported === "yes", place = yes || rec.reported === "unclear" || rec.outside_methods === "yes", rows = [];
  const row = (c, field, when = true) => { if (when || rec[c]) rows.push(el("label", { for: id(c), title: state.data.help[c] }, LABELS[c]), field); };
  if (yes && asksNumber(item)) {
    const wrong = el("p", { class: "warn", role: "alert" });
    row("value", el("span", { class: "number" }, text("value", { inputmode: "decimal", autocomplete: "off", placeholder: "e.g. 48.5",
      onchange: (ev) => {
        const got = tidyNumber(ev.target.value);
        // a slip of the pen does not take away the number that is saved
        wrong.textContent = got !== null ? "" : "Only the number, such as 48.5: no unit, no % sign, a point for the decimals. Not saved" + (rec.value ? `: ${rec.value} stays.` : ".");
        if (got === null) return;
        ev.target.value = got;
        if (got !== (rec.value || "")) set({ value: got });
      },
      onkeydown: (ev) => {
        if (ev.key !== "Enter") return;
        ev.preventDefault();        // else it presses the button too, which takes the yes back
        card(k).querySelector('[data-answer="yes"]').focus({ preventScroll: true });
      } }), wrong));
  }
  if (rec.reported || rec.evidence_note) {
    const page = text("page", { inputmode: "numeric" });
    row("page", el("span", { class: "pageof" }, page, paper.type === "pdf" && el("button", { type: "button", title: "Take the page shown on the right",
      onclick: () => { const at = pageNow(); if (at) { page.value = at; set({ page: String(at) }); } } }, "page shown")), place && paper.type === "pdf");
    row("section", text("section", { placeholder: "nearest heading" }), place);
    row("tool_names", text("tool_names", { placeholder: "e.g. NVivo 12; several: with ;" }), yes && item.fields.includes("tool_names"));
    row("use_basis", choice("use_basis"), yes && item.fields.includes("use_basis"));
    row("analysis_step", choice("analysis_step"), yes && item.fields.includes("analysis_step"));
    const outside = el("input", { id: id("outside_methods"), type: "checkbox", onchange: (ev) => {
      set({ outside_methods: ev.target.checked ? "yes" : "" });
      fill(k);
      focusOn($(id("outside_methods")) || card(k).querySelector("[data-answer]"));      // after another answer the box goes with its mark
    } });
    outside.checked = rec.outside_methods === "yes";
    row("outside_methods", outside, rec.reported === "no" && state.data.methods_only);
    row("evidence_note", area("evidence_note", "select words in the paper, or say in a few words why"), place);
    const comment = area("comment", rec.reported === "unclear" ? "why it is unclear" : " ");
    comment.classList.toggle("ask", rec.reported === "unclear");
    row("comment", comment);
  }
  card(k).replaceChildren(
    el("h4", {}, item.label),
    el("p", { class: "def" }, el("b", {}, "Reported if: "), item.reported_if),
    item.not_if && el("p", { class: "def" }, el("b", {}, "Not if: "), item.not_if),
    said(paper, item, k) || "",
    el("div", { class: "answer", role: "group", "aria-label": item.label }, state.data.decide && el("span", {}, "Final answer:"), state.data.choices.reported.map((v) =>
      el("button", { type: "button", "data-answer": v, "aria-pressed": String(rec.reported === v), onclick: () => answer(k, v) }, v))),
    ...(rows.length ? [el("div", { class: "more" }, rows)] : []));
}
// what each person had answered; k: the item is still to settle
function said(paper, item, k) {
  const d = state.data;
  if (!d.decide) return null;
  const one = d.decide.papers[paper.id][item.id];
  return el("div", { class: "said" }, one.said.map((got, n) => {
    const more = ["use_basis", "analysis_step", "tool_names", "section"].map((c) => got[c]);
    if (got.outside_methods) more.push(LABELS.outside_methods.toLowerCase());
    const page = got.page && paper.type === "pdf" && /^\d+/.test(got.page) ? el("button", { type: "button", title: "Go to this page", onclick: () => goPage(parseInt(got.page, 10)) }, "p. " + got.page)
      : got.page && "p. " + got.page;
    return el("div", { "data-who": n }, el("p", {}, el("b", {}, d.decide.names[n] + ": "), el("b", { class: "gave" }, (got.reported || "no answer") + (got.value ? ": " + got.value : "")),
      more.filter(Boolean).map((v) => " · " + v), page && [" · ", page]),
      got.evidence_note && el("p", { class: "quote" }, got.evidence_note), got.comment && el("p", {}, got.comment),
      k !== undefined && got.reported && el("button", { type: "button", "data-take": n, onclick: () => takeOver(k, got) }, "Take over"));
  }));
}
// one of these answers becomes the final one, with its evidence
function takeOver(k, got) {
  const paper = paperNow(), item = state.data.items[k], rec = recordOf(paper.id, item.id);
  const values = Object.fromEntries(["reported", ...Object.keys(LABELS)].map((c) => [c, got[c] || ""]));
  if (rec.comment) values.comment = rec.comment;        // typed here
  change(paper.id, item.id, values);
  fill(k);
  mark(k);
  focusOn(card(k).querySelector('[data-answer][aria-pressed="true"]'));
  listPapers();
}
const guessed = new Map();      // paper and item -> the page or heading filled in with "yes"
// the same answer again takes it back
function answer(k, value) {
  const paper = paperNow(), item = state.data.items[k], rec = recordOf(paper.id, item.id);
  const values = { reported: rec.reported === value ? "" : value }, key = paper.id + "\u0001" + item.id, was = guessed.get(key);
  // where the reader is now; a person can correct it
  const c = paper.type === "pdf" ? "page" : "section", at = paper.type === "pdf" ? pageNow() && String(pageNow()) : headingNow();
  if (values.reported === "yes" && !rec[c] && at) { values[c] = at; guessed.set(key, at); }
  if (values.reported !== "yes" && rec.value) values.value = "";
  // it was only a guess for "yes"
  if (values.reported !== "yes" && was && rec[c] === was && !rec.evidence_note) { values[c] = ""; guessed.delete(key); }
  change(paper.id, item.id, values);
  fill(k);
  mark(k);
  focusOn((values.reported === "yes" && $(item.id + "-value")) || card(k).querySelector(`[data-answer="${value}"]`));
  listPapers();
}
document.addEventListener("keydown", (e) => {
  if (!state.data || e.ctrlKey || e.metaKey || e.altKey || e.repeat || e.target.closest("input, textarea, select")) return;
  const value = { y: "yes", n: "no", u: "unclear", a: "n/a" }[e.key], by = { j: 1, k: -1 }[e.key];
  const fixed = (k) => settled(paperNow().id, state.data.items[k].id);
  let to = state.item + by;
  while (by && card(to) && fixed(to)) to += by;
  if (value && !fixed(state.item)) answer(state.item, value);
  else if (e.key === "e" && !take.hidden) take.click();
  else if (by && card(to)) {
    mark(to, true);
    focusOn(card(state.item).querySelector("[data-answer]"));
  } else return;
  e.preventDefault();
});

// ---------- the paper ----------
const shown = { run: 0, task: null, pages: [], seen: null, zoom: 1, turn: 0, open: null };
const say = (text, warn, button) => { $("status").replaceChildren(text, ...(button ? [" ", button] : [])); $("status").classList.toggle("warn", !!warn); };
// PDF.js from the server, or from inside the page. One worker for all PDFs, given to
// getDocument by hand: closing a PDF then leaves it alone.
let library = null;
function pdfLibrary() {
  const inside = (id) => $(id) && URL.createObjectURL(new Blob([JSON.parse($(id).textContent)], { type: "text/javascript" }));
  return library = library || new Promise((done, failed) => {
    const worker = inside("pdf.worker.min.js");
    document.head.append(el("script", { src: inside("pdf.min.js") || "pdf.min.js", onerror: () => { library = null; failed(new Error("PDF.js is not there")); }, onload: () => {
      if (!worker) pdfjsLib.GlobalWorkerOptions.workerSrc = "pdf.worker.min.js";
      done([pdfjsLib, new pdfjsLib.PDFWorker(worker ? { port: new Worker(worker) } : {})]);
    } }));
  });
}
async function openPaper(n) {
  const run = ++shown.run, old = () => run !== shown.run, paper = state.data.papers[n];
  if (shown.seen) shown.seen.disconnect();
  if (shown.task) shown.task.destroy().catch(() => {});
  Object.assign(shown, { task: null, pages: [], seen: null, turn: 0, open: null });
  take.hidden = true;
  $("pages").replaceChildren();
  $("tools").hidden = $("search").hidden = $("tab").hidden = true;
  clearPlaces();
  $("find").value = "";
  $("name").textContent = paper.file || paper.id;
  $("at").textContent = "";
  if (!paper.type) return say("The file of this paper was not found. Stop methodtrace annotate and start it again with --folder FOLDER.", true);
  say("Opening the paper…");
  try {
    const got = await source.paper(n);
    if (old()) return;
    const note = got.same ? [""] : ["This file is not the one the records were started with.", true];
    if (paper.type === "xml") $("pages").append(readXml(new TextDecoder().decode(got.data)));
    else {
      const [lib, worker] = await pdfLibrary();
      if (old()) return;
      // isEvalSupported false: a font in a crafted PDF cannot run code (CVE-2024-4367)
      const doc = await (shown.task = lib.getDocument({ data: got.data, worker, isEvalSupported: false })).promise;
      if (old()) return;
      const pages = await Promise.all(Array.from({ length: doc.numPages }, (_, k) => doc.getPage(k + 1)));
      if (old()) return;
      layPages(pages);
      $("tools").hidden = $("search").hidden = false;
    }
    shown.open = got.open;
    $("tab").hidden = paper.type !== "pdf";     // the text of an XML can be searched here
    $("pages").scrollTop = 0;
    say(...note);
    where();
  } catch (err) {
    if (!old()) say(err.told ? err.message : "This paper cannot be shown: " + err.message, true, err.button);
  }
}
function layPages(pages) {
  shown.pages = pages.map((page, k) => ({ page, div: el("div", { class: "page", "data-n": k }), near: false }));
  shown.seen = new IntersectionObserver((entries) => entries.forEach((e) => draw(shown.pages[e.target.dataset.n], e.isIntersecting)),
    { root: $("pages"), rootMargin: "600px 0px" });
  $("pages").replaceChildren(...shown.pages.map((p) => p.div));
  sizePages();
  shown.pages.forEach((p) => shown.seen.observe(p.div));
}
// at zoom 1 the widest page fills the pane
function sizePages() {
  const turned = (p, scale) => p.page.getViewport({ scale, rotation: (p.page.rotate + shown.turn) % 360 });
  const widest = Math.max(...shown.pages.map((p) => turned(p, 1).width));
  const scale = shown.zoom * Math.max($("pages").clientWidth - 22, 200) / widest;
  for (const p of shown.pages) {
    p.view = turned(p, scale);
    p.div.style.width = p.view.width + "px";
    p.div.style.height = p.view.height + "px";
    if (p.near) draw(p, true);
  }
  places.list.forEach(setPlace);
  offer();
}
async function draw(p, near) {
  if (!p) return;
  p.near = near;
  if (p.task) p.task.cancel();
  if (near) layText(p);
  if (!near) { if (p.canvas) p.canvas.remove(); p.canvas = p.task = null; return; }
  const sharp = Math.min(window.devicePixelRatio || 1, 2), view = p.view.clone({ scale: p.view.scale * sharp });
  const canvas = el("canvas", { width: Math.floor(view.width), height: Math.floor(view.height) });
  const task = p.task = p.page.render({ canvasContext: canvas.getContext("2d"), viewport: view });
  try { await task.promise; } catch (err) { return; }   // cancelled: drawn again, or far away now
  if (p.task !== task) return;
  if (p.canvas) p.canvas.remove();
  p.canvas = canvas;
  p.task = null;
  p.div.append(canvas);
}
// a third down the pane: where a person reads
const readingLine = () => $("pages").getBoundingClientRect().top + $("pages").clientHeight / 3;
function pageNow() {
  const line = readingLine();
  return shown.pages.findIndex((p) => p.div.getBoundingClientRect().bottom > line) + 1 || shown.pages.length;
}
function headingNow() {
  const line = readingLine(), above = [...$("pages").querySelectorAll("h2, h3, h4")].filter((h) => h.getBoundingClientRect().top <= line);
  const last = above.pop();
  return last && last.tagName !== "H2" ? last.textContent.trim() : "";
}
const where = () => { if (shown.pages.length) $("at").textContent = `${pageNow()} / ${shown.pages.length}`; };
$("pages").addEventListener("scroll", where);
const goPage = (n) => { const p = shown.pages[n - 1]; if (p) p.div.scrollIntoView({ block: "start" }); };
const leaf = (by) => goPage(pageNow() + by);
$("back").addEventListener("click", () => leaf(-1));
$("on").addEventListener("click", () => leaf(1));
function zoom(by) {
  if (!shown.pages.length) return;
  const box = $("pages"), p = shown.pages[pageNow() - 1].div, at = (box.scrollTop - p.offsetTop) / p.offsetHeight;
  shown.zoom = Math.min(4, Math.max(0.5, shown.zoom * by));
  sizePages();
  box.scrollTop = p.offsetTop + at * p.offsetHeight;
}
$("in").addEventListener("click", () => zoom(1.25));
$("out").addEventListener("click", () => zoom(0.8));
$("turn").addEventListener("click", () => {
  if (!shown.pages.length) return;
  const n = pageNow();
  shown.turn = (shown.turn + 90) % 360;
  sizePages();
  shown.pages[n - 1].div.scrollIntoView({ block: "start" });
});
$("tab").addEventListener("click", () => shown.open && shown.open());
let resized = 0;
window.addEventListener("resize", () => { clearTimeout(resized); resized = setTimeout(() => zoom(1), 200); });

// ---------- words of the paper as evidence ----------
// The words of a PDF page, unseen over its picture, so that they can be
// selected. They stay when the page is out of sight: a selection may reach there.
async function layText(p) {
  const view = p.view;
  if (p.laid === view) return;
  p.laid = view;
  const words = el("div", { class: "words" });
  words.style.setProperty("--scale-factor", view.scale);
  try {
    const [lib] = await pdfLibrary(), { items, styles } = await contentOf(p);
    if (p.laid !== view) return;
    await lib.renderTextLayer({ textContentSource: { items, styles }, container: words, viewport: view }).promise;
  } catch (err) { return; }       // the paper was closed, or its text cannot be read
  if (p.laid !== view) return;
  if (p.words) p.words.remove();
  p.div.append(p.words = words);
}
const contentOf = (p) => p.content = p.content || p.page.getTextContent();

// one line: a word broken at a line end is whole again; other hyphens stay, without a gap
const joined = (text) => text.replace(/(\p{Ll})[-\u00ad\u2010]\s*\n\s*(?=\p{Ll})/gu, "$1").replace(/([-\u2010])\s*\n\s*/g, "$1").replace(/[\p{C}\p{Z}\s]+/gu, " ").trim();
const TAKE_MOST = 2000;     // characters: a statement, not a section
const take = el("button", { type: "button", id: "take", hidden: true });
// {text, page, section} of what is selected in the paper, or null
function selected() {
  const s = window.getSelection(), box = $("pages");
  if (!s.rangeCount || s.isCollapsed || !box.contains(s.getRangeAt(0).commonAncestorContainer)) return null;
  const range = s.getRangeAt(0), text = joined(s.toString());
  if (!text) return null;
  const page = shown.pages.findIndex((p) => p.div.contains(range.startContainer)) + 1;
  const above = shown.pages.length ? [] : [...box.querySelectorAll("h3, h4")].filter((h) => range.comparePoint(h, 0) < 0 || h.contains(range.startContainer));
  return { text, range, page: page ? String(page) : "", section: above.length ? above.pop().textContent.trim() : "" };
}
// Browsers select wildly when the mouse goes down or up beside the words (a
// margin, a gap between lines): nothing, or all from the top of the page. So
// here a drag goes from the nearest letter to the nearest letter.
function letterAt(x, y) {
  const off = (r) => Math.max(0, r.top - y, y - r.bottom);
  const page = shown.pages.filter((p) => p.words).map((p) => [p, p.div.getBoundingClientRect()]).sort((a, b) => off(a[1]) - off(b[1]))[0];
  let best = null, least = Infinity;
  for (const span of page ? page[0].words.querySelectorAll("span") : []) {
    if (!span.textContent.trim() || !span.firstChild) continue;
    const r = span.getBoundingClientRect(), far = Math.hypot(Math.max(0, r.left - x, x - r.right), off(r));
    if (far < least) { least = far; best = span; }
  }
  if (!best) return null;
  // the letters whose middle comes before the point, along the line of text
  const node = best.firstChild, range = document.createRange(), mids = [];
  for (let k = 0; k < node.length; k++) {
    range.setStart(node, k);
    range.setEnd(node, k + 1);
    const r = range.getBoundingClientRect();
    mids.push([r.left + r.width / 2, r.top + r.height / 2]);
  }
  const turn = page[0].view.rotation * Math.PI / 180, end = mids[mids.length - 1];
  const along = mids.length > 1 ? [end[0] - mids[0][0], end[1] - mids[0][1]] : [Math.cos(turn), Math.sin(turn)];
  const place = (q) => q[0] * along[0] + q[1] * along[1];
  return [node, mids.filter((q) => place(q) < place([x, y])).length];
}
let pressing = false, from = null;
$("pages").addEventListener("mousedown", (e) => {
  // two clicks select a word and Shift selects on, as the browser does it
  if (e.button || e.detail > 1 || e.shiftKey || !e.target.closest(".page")) return;
  from = letterAt(e.clientX, e.clientY);
  if (!from) return;
  e.preventDefault();
  $("pages").focus({ preventScroll: true });
  window.getSelection().removeAllRanges();
});
window.addEventListener("mousemove", (e) => {
  if (!from) return;
  if (!(e.buttons & 1)) { from = null; return; }       // let go outside the window
  const box = $("pages"), pane = box.getBoundingClientRect();
  if (e.clientY < pane.top) box.scrollTop -= 20;
  if (e.clientY > pane.bottom) box.scrollTop += 20;
  const to = letterAt(e.clientX, e.clientY);
  if (to && from[0].isConnected) window.getSelection().setBaseAndExtent(...from, ...to);
});
window.addEventListener("mouseup", () => { from = null; });
function offer() {
  const got = !state.data || pressing || settled(paperNow().id, state.data.items[state.item].id) ? null : selected();
  take.hidden = !got;
  if (!got) return;
  const long = got.text.length > TAKE_MOST, box = $("pages"), pane = box.getBoundingClientRect();
  take.disabled = long;
  take.textContent = long ? `Too long for evidence (at most ${TAKE_MOST} characters)` : `Evidence for: ${state.data.items[state.item].label}`;
  if (take.parentNode !== box) box.append(take);
  const rects = [...got.range.getClientRects()].filter((r) => r.width && r.height), last = rects.pop() || pane;
  const left = Math.min(Math.max(last.left, pane.left + 8), pane.left + box.clientWidth - take.offsetWidth - 8);
  Object.assign(take.style, { left: left - pane.left + box.scrollLeft + "px", top: last.bottom - pane.top + box.scrollTop + 4 + "px" });
}
take.addEventListener("pointerdown", (e) => { e.preventDefault(); e.stopPropagation(); });
take.addEventListener("mousedown", (e) => e.preventDefault());      // keeps the selection
take.addEventListener("click", (e) => {
  e.stopPropagation();
  const got = selected(), paper = paperNow(), item = state.data.items[state.item], rec = recordOf(paper.id, item.id);
  if (!got || got.text.length > TAKE_MOST) return;
  const values = {}, add = (c, value, by) => {
    // the first words say where the evidence is; further ones are added
    if (value) values[c] = !rec.evidence_note || !rec[c] ? value : rec[c].split(by).includes(value) ? rec[c] : rec[c] + by + value;
  };
  add("page", got.page, ", ");
  add("section", got.section, "; ");
  values.evidence_note = rec.evidence_note ? rec.evidence_note + " [...] " + got.text : got.text;
  change(paper.id, item.id, values);
  fill(state.item);
  mark(state.item, true);
  window.getSelection().removeAllRanges();
  take.hidden = true;
});
$("pages").addEventListener("pointerdown", () => { pressing = true; });
for (const what of ["pointerup", "pointercancel"]) window.addEventListener(what, () => {
  if (!pressing) return;
  pressing = false;
  setTimeout(offer);
});
document.addEventListener("selectionchange", offer);

// ---------- find in a PDF ----------
// The pages are pictures, so the browser's own search finds nothing in them.
// Spaces and line ends count as one space; hyphens do not count, so that a
// word broken at a line end is found.
const places = { run: 0, list: [], now: 0 };
const plain = (text) => text.normalize("NFKC").replace(/\u2206/g, "\u0394").toLowerCase().replace(/[-\u00ad\u2010\u2011]/g, "").replace(/\s+/g, " ");
// {text, from: for each character [item, its place in the item (0 to 1)]}
async function textOf(p) {
  if (p.text) return p.text;
  const { items } = await contentOf(p), from = [];
  let text = "";
  items.forEach((item, n) => {
    const chars = [...(item.str || "")];
    chars.forEach((ch, k) => {
      for (const c of plain(ch)) if (c !== " " || !text.endsWith(" ")) { text += c; from.push([n, k / chars.length, (k + 1) / chars.length]); }
    });
    if (item.hasEOL && !/[-\u00ad\u2010]$/.test(item.str) && !text.endsWith(" ")) { text += " "; from.push([n, 1, 1]); }
  });
  return p.text = { text, from, items };
}
function clearPlaces() {
  places.run++;
  for (const place of places.list) place.marks.forEach((m) => m.mark.remove());
  Object.assign(places, { list: [], now: 0 });
  $("found").textContent = "";
}
async function find() {
  clearPlaces();
  const run = places.run, wanted = plain($("find").value).trim(), start = pageNow() - 1;
  if (!wanted) return;
  $("found").textContent = "…";
  let any = false;
  for (const p of shown.pages) {
    const got = await textOf(p).catch(() => null);       // closed, or a page whose text cannot be read
    if (run !== places.run) return;
    if (!got) continue;
    const { text, from, items } = got;
    any = any || !!text.trim();
    for (let at = text.indexOf(wanted); at >= 0; at = text.indexOf(wanted, at + wanted.length)) {
      const parts = new Map();        // item -> [from, to]
      for (const [n, a, b] of from.slice(at, at + wanted.length)) parts.set(n, [Math.min(a, (parts.get(n) || [1])[0]), b]);
      const place = { p, marks: [...parts].filter(([, [a, b]]) => b > a).map(([n, share]) => ({ item: items[n], share, mark: el("i") })) };
      place.marks.forEach((m) => p.div.append(m.mark));
      setPlace(place);
      places.list.push(place);
    }
  }
  if (!places.list.length) $("found").textContent = any ? "not found" : "no text (a scan?)";
  else goPlace(Math.max(0, places.list.findIndex((x) => shown.pages.indexOf(x.p) >= start)));
}
// where a part of an item of the text is on the page as it is shown now
function setPlace({ p, marks }) {
  for (const { item, share, mark } of marks) {
    const [a, b, c, d, e, f] = item.transform, along = Math.hypot(a, b) || 1, up = Math.hypot(c, d) || 1, corners = [];
    for (const x of share) for (const y of [-0.2, 0.9])
      corners.push(p.view.convertToViewportPoint(e + a / along * x * item.width + c / up * y * up, f + b / along * x * item.width + d / up * y * up));
    const xs = corners.map((q) => q[0]), ys = corners.map((q) => q[1]), share100 = (v, of) => 100 * v / of + "%";
    Object.assign(mark.style, { left: share100(Math.min(...xs), p.view.width), top: share100(Math.min(...ys), p.view.height),
      width: share100(Math.max(...xs) - Math.min(...xs), p.view.width), height: share100(Math.max(...ys) - Math.min(...ys), p.view.height) });
  }
}
function goPlace(n) {
  if (!places.list.length) return;
  places.now = (n + places.list.length) % places.list.length;
  places.list.forEach((x, k) => x.marks.forEach((m) => m.mark.classList.toggle("now", k === places.now)));
  $("found").textContent = `${places.now + 1} / ${places.list.length}`;
  // a little above the line where the page number is taken
  const box = $("pages"), mark = places.list[places.now].marks[0].mark.getBoundingClientRect(), pane = box.getBoundingClientRect();
  box.scrollTop += mark.top - pane.top - box.clientHeight * 0.28;
  if (mark.left < pane.left || mark.right > pane.right) box.scrollLeft += mark.left - pane.left - 40;
}
let typed = 0;
$("find").addEventListener("input", () => { clearTimeout(typed); typed = setTimeout(find, 250); });
$("find").addEventListener("keydown", (e) => { if (e.key === "Enter") goPlace(places.now + (e.shiftKey ? -1 : 1)); });
$("before").addEventListener("click", () => goPlace(places.now - 1));
$("after").addEventListener("click", () => goPlace(places.now + 1));
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "f" && !$("search").hidden) {
    e.preventDefault();
    $("find").focus();
    $("find").select();
  }
});

// ---------- JATS XML as a text to read ----------
// Everything in the file that has text, in its order, but what is about the
// journal and the file. Only text is taken over, never markup.
const INLINE = { __proto__: null, italic: "i", bold: "b", sup: "sup", sub: "sub" };
const CELLS = { __proto__: null, table: "table", thead: "thead", tbody: "tbody", tfoot: "tfoot", tr: "tr", th: "th", td: "td" };
const RUNNING = new Set(["xref", "ext-link", "uri", "email", "styled-content", "underline", "sc", "monospace", "named-content", "inline-formula",
  "math", "institution", "country", "surname", "given-names", "name", "string-name", "year", "volume", "fpage", "lpage", "source",
  "person-group", "etal", "pub-id", "issue", "label", "award-id", "funding-source", "institution-wrap", "break", "abbrev", "email", "suffix"]);
const LEFT_OUT = new Set(["journal-meta", "processing-meta", "pub-history", "history", "pub-date", "article-id", "object-id", "tex-math", "annotation",
  "article-version", "volume-id", "issue-id", "elocation-id", "counts", "institution-id", "contrib-id"]);
function readXml(text) {
  const doc = new DOMParser().parseFromString(text, "application/xml");
  if (doc.querySelector("parsererror")) throw new Error("the XML is not well-formed");
  const box = el("div", { class: "xml" });
  const inLine = (node, to) => { for (const n of node.childNodes) piece(n, to, 0, true); };
  const piece = (n, to, depth, running) => {
    if (n.nodeType === Node.TEXT_NODE || n.nodeType === Node.CDATA_SECTION_NODE) return void to.append(n.data);
    if (n.nodeType !== Node.ELEMENT_NODE) return;
    const tag = n.localName;
    if (LEFT_OUT.has(tag) || (tag === "custom-meta" && /^pmc-/.test(n.textContent.trim()))) return;
    const go = (e, inner) => { to.append(e); for (const kid of n.childNodes) piece(kid, e, inner === undefined ? depth : inner, running); };
    if (INLINE[tag]) return go(el(INLINE[tag]));
    if (tag === "table") { const wide = el("div", { class: "wide" }); to.append(wide); to = wide; return go(el("table")); }
    if (CELLS[tag]) return go(el(CELLS[tag], { colspan: n.getAttribute("colspan"), rowspan: n.getAttribute("rowspan") }));
    if (tag === "article-title" && !n.closest("ref")) return go(el("h2"));
    if (tag === "title") { const h = el(depth > 1 ? "h4" : "h3"); to.append(h); return inLine(n, h); }
    if (RUNNING.has(tag) || running) {
      const span = el("span");
      go(span);
      const link = n.getAttribute("xlink:href") || "";     // the address of a link that does not show it
      if ((tag === "ext-link" || tag === "uri") && link && !span.textContent.includes(link.replace(/^https?:\/\//, ""))) span.append(` [${link}]`);
      return void to.append(" ".repeat(tag === "label" || /name|year|volume|page|source|country|institution/.test(tag)));
    }
    if (n.textContent.trim()) go(el(tag === "p" ? "p" : "div", tag === "p" ? {} : { class: "part" }), tag === "sec" ? depth + 1 : depth);
  };
  piece(doc.documentElement, box, 0, false);
  return box;
}

let source = null;
function begin(from) {
  source = from;
  source.load().then((data) => {
    state.data = data;
    document.title = data.name + " – MethodTrace annotation";
    const open = data.papers.findIndex((p) => answered(p.id) < needed(p.id).length);
    showPaper(Math.max(0, open < 0 ? data.papers.findIndex(listed) : open));
    if (source.saved) source.saved(); else tell(`Every answer is saved in ${data.name} at once`);
  }).catch((err) => tell("The records cannot be read: " + err.message, el("button", { type: "button", onclick: () => location.reload() }, "Try again")));
}
const embedded = $("embedded-data"), given = embedded && JSON.parse(embedded.textContent);
if (!embedded) begin(server);
else if (given) begin(onePage(given));
else askTask();
