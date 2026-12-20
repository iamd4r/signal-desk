// Smoke test of the static demo in jsdom: every view renders and the main controls work.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const root = path.join(__dirname, "../../docs");
const data = fs.readFileSync(path.join(root, "data.json"), "utf8");

async function open(hash = "") {
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8").replace('<script src="app.js"></script>', "");
  const dom = new JSDOM(html, { runScripts: "outside-only", url: `https://example.test/${hash}` });
  const errors = [];
  dom.window.addEventListener("error", (e) => errors.push(e.message));
  dom.window.fetch = async () => ({ json: async () => JSON.parse(data) });
  dom.window.structuredClone = structuredClone;
  dom.window.eval(fs.readFileSync(path.join(root, "app.js"), "utf8"));
  await new Promise((r) => setTimeout(r, 20));
  return { dom, doc: dom.window.document, errors };
}

test("accounts view lists every account and opens a brief", async () => {
  const { doc, dom, errors } = await open();
  const rows = doc.querySelectorAll("tr[data-token]");
  assert.strictEqual(rows.length, JSON.parse(data).accounts.length);
  rows[1].dispatchEvent(new dom.window.Event("click"));
  assert.ok(doc.querySelector("#opener").textContent.length > 20);
  assert.deepStrictEqual(errors, []);
});

test("role family filter narrows the postings table", async () => {
  const { doc, dom } = await open();
  const sel = doc.querySelector("#fam");
  const before = doc.querySelectorAll(".detail .table-wrap tbody tr").length;
  sel.value = sel.options[1].value;
  sel.dispatchEvent(new dom.window.Event("change"));
  const after = doc.querySelectorAll(".detail .table-wrap tbody tr").length;
  assert.ok(after > 0 && after <= before);
});

test("changing a weight re-ranks and reset restores", async () => {
  const { doc, dom } = await open("#scoring");
  const first = () => doc.querySelector("tbody tr td:nth-child(4)").textContent;
  const original = first();
  const s = doc.querySelector('input[data-key="frontline_share"]');
  s.value = "0";
  s.dispatchEvent(new dom.window.Event("input"));
  assert.notStrictEqual(first(), original);
  doc.querySelector("#reset").dispatchEvent(new dom.window.Event("click"));
  assert.strictEqual(first(), original);
});

test("evaluation view shows the blind result and says Claude was not run", async () => {
  const { doc } = await open("#evaluation");
  const text = doc.querySelector("main").textContent;
  assert.match(text, /Blind hold-out/);
  assert.match(text, /Not run/);
});
