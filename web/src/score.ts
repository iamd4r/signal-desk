// Mirrors signaldesk/score.py. tests/js/score.test.cjs checks both give the same scores.
export interface Rule { weight: number; full_at?: number }
export interface Config {
  suppress: Record<string, string>;
  fit: Record<string, Rule>;
  timing: Record<string, Rule>;
  tiers: { A: number; B: number };
}
export interface Part { group: string; signal: string; value: number | boolean; points: number; max: number }
export type Tier = "A" | "B" | "C" | "Suppressed";

const round1 = (x: number) => Math.floor(x * 10 + 0.5 + 1e-9) / 10; // same as _r1 in score.py

export function scoreAccount(acct: Record<string, any>, cfg: Config): { score: number; tier: Tier; parts: Part[] } {
  const parts: Part[] = [];
  for (const group of ["fit", "timing"] as const) {
    for (const [key, rule] of Object.entries(cfg[group])) {
      const value = acct[key];
      let frac: number;
      if (typeof value === "boolean") frac = value ? 1 : 0;
      else frac = rule.full_at ? Math.max(0, Math.min(1, value / rule.full_at)) : 0;
      parts.push({ group, signal: key, value, points: round1(rule.weight * frac), max: rule.weight });
    }
  }
  const score = round1(parts.reduce((s, p) => s + p.points, 0));
  const tier: Tier = cfg.suppress[acct.token] ? "Suppressed"
    : score >= cfg.tiers.A ? "A" : score >= cfg.tiers.B ? "B" : "C";
  return { score, tier, parts };
}

const ORDER: Record<Tier, number> = { A: 0, B: 1, C: 2, Suppressed: 3 };

export function rank<T extends Record<string, any>>(accounts: T[], cfg: Config) {
  return accounts
    .map((a) => ({ ...a, ...scoreAccount(a, cfg) }))
    .sort((x, y) => ORDER[x.tier as Tier] - ORDER[y.tier as Tier] || y.score - x.score || x.name.localeCompare(y.name));
}
