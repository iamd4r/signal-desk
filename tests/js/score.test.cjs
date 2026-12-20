// The browser re-scores accounts when weights change. Check it agrees with the Python scorer.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { rank, scoreAccount } = require("./score.cjs");

const data = JSON.parse(fs.readFileSync(path.join(__dirname, "../../docs/data.json"), "utf8"));

test("browser scores match Python for every account", () => {
  for (const a of data.accounts) {
    const s = scoreAccount(a, data.config);
    assert.strictEqual(s.score, a.score, a.token);
    assert.strictEqual(s.tier, a.tier, a.token);
  }
});

test("browser ranking matches Python ranking", () => {
  assert.deepStrictEqual(rank(data.accounts, data.config).map((a) => a.token), data.accounts.map((a) => a.token));
});

test("zero weights give zero scores", () => {
  const cfg = structuredClone(data.config);
  for (const g of ["fit", "timing"]) for (const k of Object.keys(cfg[g])) cfg[g][k].weight = 0;
  for (const a of data.accounts) assert.strictEqual(scoreAccount(a, cfg).score, 0);
});
