var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);
var score_exports = {};
__export(score_exports, {
  rank: () => rank,
  scoreAccount: () => scoreAccount
});
module.exports = __toCommonJS(score_exports);
const round1 = (x) => Math.floor(x * 10 + 0.5 + 1e-9) / 10;
function scoreAccount(acct, cfg) {
  const parts = [];
  for (const group of ["fit", "timing"]) {
    for (const [key, rule] of Object.entries(cfg[group])) {
      const value = acct[key];
      let frac;
      if (typeof value === "boolean") frac = value ? 1 : 0;
      else frac = rule.full_at ? Math.max(0, Math.min(1, value / rule.full_at)) : 0;
      parts.push({ group, signal: key, value, points: round1(rule.weight * frac), max: rule.weight });
    }
  }
  const score = round1(parts.reduce((s, p) => s + p.points, 0));
  const tier = cfg.suppress[acct.token] ? "Suppressed" : score >= cfg.tiers.A ? "A" : score >= cfg.tiers.B ? "B" : "C";
  return { score, tier, parts };
}
const ORDER = { A: 0, B: 1, C: 2, Suppressed: 3 };
function rank(accounts, cfg) {
  return accounts.map((a) => ({ ...a, ...scoreAccount(a, cfg) })).sort((x, y) => ORDER[x.tier] - ORDER[y.tier] || y.score - x.score || x.name.localeCompare(y.name));
}
