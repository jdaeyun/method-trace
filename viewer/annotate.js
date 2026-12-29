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
const source = {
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

// ---------- the answers ----------
const state = { data: null, paper: 0, item: 0 };
const paperNow = () => state.data.papers[state.paper];
const recordOf = (paper, item) => ((state.data.records[paper] = state.data.records[paper] || {})[item] = state.data.records[paper][item] || {});
const answered = (paper) => state.data.items.filter((i) => ((state.data.records[paper] || {})[i.id] || {}).reported).length;

// what is not saved yet, the newest answer of each paper and item; one request at a time
const waiting = new Map();
let saving = false, trouble = false;
function change(paper, item, values) {
  Object.assign(recordOf(paper, item), values);
  const key = paper + "\u0001" + item;
  waiting.set(key, { paper, item, values: { ...((waiting.get(key) || {}).values), ...values } });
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
  if (!trouble) tell(`Saved in ${state.data.name}`);
}
function tell(text, button) {
  $("saved").classList.toggle("warn", !!button);
  $("saved").replaceChildren(text, ...(button ? [" ", button] : []));
}
window.addEventListener("beforeunload", (e) => { if (waiting.size || saving) e.preventDefault(); });

// ---------- papers and items ----------
function listPapers() {
  const all = state.data.items.length;
  $("papers").replaceChildren(...state.data.papers.map((p, n) => {
    const got = answered(p.id);
    return el("li", {}, el("button", { type: "button", "aria-current": String(n === state.paper), onclick: () => showPaper(n) },
      p.id, el("span", { class: "count" + (got === all ? " done" : "") }, got === all ? "done" : `${got}/${all}`)));
  }));
  const done = state.data.papers.filter((p) => answered(p.id) === all).length;
  $("meta").textContent = `${done} of ${state.data.papers.length} papers done` + (state.data.annotator ? ` · ${state.data.annotator}` : "");
}

function showPaper(n) {
  state.paper = n;
  state.item = Math.max(0, state.data.items.findIndex((i) => !recordOf(paperNow().id, i.id).reported));
  listPapers();
  const d = state.data, last = n === d.papers.length - 1;
  const parts = [el("h2", {}, paperNow().id), el("details", { class: "guide", open: n === 0 && !answered(paperNow().id) },
    el("summary", {}, "How to judge"),
    el("p", {}, el("b", {}, "Where to look: "), d.scope),
    d.notes.map((note) => el("p", {}, el("b", {}, note.label + ": "), note.text)),
    el("p", {}, el("b", {}, "Answers: "), `yes = reported; no = not reported; unclear = you cannot decide (write why in the comment); n/a = the item cannot apply to this paper (${d.na}).`),
    Object.entries(d.help).map(([c, help]) => el("p", {}, el("b", {}, LABELS[c] + ": "), help)),
    el("p", {}, "Do not look at what the tool found in a paper before you have judged it. Judge the papers in the order given."),
    el("p", {}, "Keys: ", el("kbd", {}, "y"), " ", el("kbd", {}, "n"), " ", el("kbd", {}, "u"), " ", el("kbd", {}, "a"), " answer the item with the blue frame (a: n/a), ",
      el("kbd", {}, "j"), " ", el("kbd", {}, "k"), " next and previous item."))];
  let group = null;
  d.items.forEach((item, k) => {
    if (item.group !== group) parts.push(el("h3", {}, group = item.group));
    parts.push(el("div", { class: "item", "data-n": k, "data-item": item.id, onfocusin: () => mark(k), onclick: () => mark(k) }));
  });
  parts.push(el("button", { type: "button", id: "next", hidden: last, onclick: () => showPaper(n + 1) }, "Next paper →"));
  $("items").replaceChildren(...parts);
  d.items.forEach((_, k) => fill(k));
  $("items").scrollTop = 0;
  mark(state.item, state.item > 0);
  openPaper(n);
}
const card = (k) => $("items").querySelector(`.item[data-n="${k}"]`);
function mark(k, scroll) {
  state.item = k;
  for (const c of $("items").querySelectorAll(".item")) c.classList.toggle("now", Number(c.dataset.n) === k);
  if (scroll) card(k).scrollIntoView({ block: "nearest" });
}

const LABELS = { page: "Page", section: "Section", tool_names: "Tool names", use_basis: "Basis of the use", analysis_step: "Step checked",
                 evidence_note: "Evidence", comment: "Comment", outside_methods: "Only outside the Methods" };
function fill(k) {
  const paper = paperNow(), item = state.data.items[k], rec = recordOf(paper.id, item.id), id = (c) => `${item.id}-${c}`;
  const set = (values) => change(paper.id, item.id, values);
  const text = (c, attrs = {}) => { const e = el("input", { id: id(c), type: "text", onchange: (ev) => set({ [c]: ev.target.value }), ...attrs }); e.value = rec[c] || ""; return e; };
  const area = (c, hint) => { const e = el("textarea", { id: id(c), placeholder: hint, onchange: (ev) => set({ [c]: ev.target.value }) }); e.value = rec[c] || ""; return e; };
  const choice = (c) => { const e = el("select", { id: id(c), onchange: (ev) => set({ [c]: ev.target.value }) },
    ["", ...state.data.choices[c]].map((v) => el("option", { value: v }, v))); e.value = rec[c] || ""; return e; };
  const yes = rec.reported === "yes", rows = [];
  const row = (c, field, when = true) => { if (when || rec[c]) rows.push(el("label", { for: id(c), title: state.data.help[c] }, LABELS[c]), field); };
  if (rec.reported) {
    const page = text("page", { inputmode: "numeric" });
    row("page", el("span", { class: "pageof" }, page, paper.type === "pdf" && el("button", { type: "button", title: "Take the page shown on the right",
      onclick: () => { const at = pageNow(); if (at) { page.value = at; set({ page: String(at) }); } } }, "page shown")), paper.type === "pdf");
    row("section", text("section", { placeholder: "nearest heading" }));
    row("tool_names", text("tool_names", { placeholder: "e.g. NVivo 12; several: with ;" }), yes && item.fields.includes("tool_names"));
    row("use_basis", choice("use_basis"), yes && item.fields.includes("use_basis"));
    row("analysis_step", choice("analysis_step"), yes && item.fields.includes("analysis_step"));
    const outside = el("input", { id: id("outside_methods"), type: "checkbox", onchange: (ev) => set({ outside_methods: ev.target.checked ? "yes" : "" }) });
    outside.checked = rec.outside_methods === "yes";
    row("outside_methods", outside, rec.reported === "no" && state.data.methods_only);
    row("evidence_note", area("evidence_note", "a few words on why"));
    row("comment", area("comment", rec.reported === "unclear" ? "why it is unclear" : ""));
  }
  card(k).replaceChildren(
    el("h4", {}, item.label),
    el("p", { class: "def" }, el("b", {}, "Reported if: "), item.reported_if),
    item.not_if && el("p", { class: "def" }, el("b", {}, "Not if: "), item.not_if),
    el("div", { class: "answer", role: "group", "aria-label": item.label }, state.data.choices.reported.map((v) =>
      el("button", { type: "button", "data-answer": v, "aria-pressed": String(rec.reported === v), onclick: () => answer(k, v) }, v))),
    ...(rows.length ? [el("div", { class: "more" }, rows)] : []));
}
// the same answer again takes it back
function answer(k, value) {
  const paper = paperNow(), item = state.data.items[k], rec = recordOf(paper.id, item.id);
  const values = { reported: rec.reported === value ? "" : value };
  // where the reader is now; a person can correct it
  if (values.reported === "yes" && paper.type === "pdf" && !rec.page && pageNow()) values.page = String(pageNow());
  if (values.reported === "yes" && paper.type === "xml" && !rec.section && headingNow()) values.section = headingNow();
  change(paper.id, item.id, values);
  fill(k);
  mark(k);
  card(k).querySelector(`[data-answer="${value}"]`).focus({ preventScroll: true });
  listPapers();
}
document.addEventListener("keydown", (e) => {
  if (!state.data || e.ctrlKey || e.metaKey || e.altKey || e.repeat || e.target.closest("input, textarea, select")) return;
  const value = { y: "yes", n: "no", u: "unclear", a: "n/a" }[e.key], by = { j: 1, k: -1 }[e.key];
  if (value) answer(state.item, value);
  else if (by && card(state.item + by)) {
    mark(state.item + by, true);
    card(state.item).querySelector("[data-answer]").focus({ preventScroll: true });
  } else return;
  e.preventDefault();
});

// ---------- the paper ----------
const shown = { run: 0, task: null, pages: [], seen: null, zoom: 1, turn: 0, open: null };
const say = (text, warn) => { $("status").textContent = text; $("status").classList.toggle("warn", !!warn); };
let worker = null;
async function openPaper(n) {
  const run = ++shown.run, old = () => run !== shown.run, paper = state.data.papers[n];
  if (shown.seen) shown.seen.disconnect();
  if (shown.task) shown.task.destroy().catch(() => {});
  Object.assign(shown, { task: null, pages: [], seen: null, turn: 0, open: null });
  $("pages").replaceChildren();
  $("tools").hidden = $("tab").hidden = true;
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
      // one worker for all PDFs, given to getDocument by hand: closing a PDF then leaves it alone
      if (!worker) {
        pdfjsLib.GlobalWorkerOptions.workerSrc = "pdf.worker.min.js";
        worker = new pdfjsLib.PDFWorker();
      }
      // isEvalSupported false: a font in a crafted PDF cannot run code (CVE-2024-4367)
      const doc = await (shown.task = pdfjsLib.getDocument({ data: got.data, worker, isEvalSupported: false })).promise;
      if (old()) return;
      const pages = await Promise.all(Array.from({ length: doc.numPages }, (_, k) => doc.getPage(k + 1)));
      if (old()) return;
      layPages(pages);
      $("tools").hidden = false;
    }
    shown.open = got.open;
    $("tab").hidden = paper.type !== "pdf";     // the text of an XML can be searched here
    $("pages").scrollTop = 0;
    say(...note);
    where();
  } catch (err) {
    if (!old()) say(err.told ? err.message : "This paper cannot be shown: " + err.message, true);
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
}
async function draw(p, near) {
  if (!p) return;
  p.near = near;
  if (p.task) p.task.cancel();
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
const leaf = (by) => { const p = shown.pages[pageNow() - 1 + by]; if (p) p.div.scrollIntoView({ block: "start" }); };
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

// ---------- JATS XML as a text to read ----------
// Everything in the file that has text, in its order, but what is about the
// journal and the file. Only text is taken over, never markup.
const INLINE = { italic: "i", bold: "b", sup: "sup", sub: "sub" };
const CELLS = { table: "table", thead: "thead", tbody: "tbody", tfoot: "tfoot", tr: "tr", th: "th", td: "td" };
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

source.load().then((data) => {
  state.data = data;
  document.title = data.name + " – MethodTrace annotation";
  const open = data.papers.findIndex((p) => answered(p.id) < data.items.length);
  showPaper(Math.max(0, open));
  tell(`Every answer is saved in ${data.name} at once`);
}).catch((err) => tell("The records cannot be read: " + err.message, el("button", { type: "button", onclick: () => location.reload() }, "Try again")));
