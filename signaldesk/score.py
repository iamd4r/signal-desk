"""Transparent account scoring: every point comes from a named signal and a configured weight."""
import json
import math

from . import CONFIG


def load_config(path=None):
    return json.loads((path or CONFIG / "scoring.json").read_text(encoding="utf8"))


def _r1(x):
    """Round half up to one decimal, the same way the browser does (score.ts)."""
    return math.floor(x * 10 + 0.5 + 1e-9) / 10


def _ratio(value, full_at):
    return max(0.0, min(1.0, value / full_at)) if full_at else 0.0


def score_account(acct, cfg):
    parts = []
    for group in ("fit", "timing"):
        for key, rule in cfg[group].items():
            value = acct[key]
            if isinstance(value, bool):
                frac = 1.0 if value else 0.0
            else:
                frac = _ratio(value, rule["full_at"])
            parts.append({"group": group, "signal": key, "value": value,
                          "points": _r1(rule["weight"] * frac), "max": rule["weight"]})
    total = _r1(sum(p["points"] for p in parts))
    suppressed = cfg.get("suppress", {}).get(acct["token"])
    tier = "Suppressed" if suppressed else (
        "A" if total >= cfg["tiers"]["A"] else "B" if total >= cfg["tiers"]["B"] else "C")
    return {"score": total, "tier": tier, "suppressed_reason": suppressed, "parts": parts}


def rank(accounts, cfg=None):
    cfg = cfg or load_config()
    scored = [{**a, **score_account(a, cfg)} for a in accounts]
    order = {"A": 0, "B": 1, "C": 2, "Suppressed": 3}
    return sorted(scored, key=lambda a: (order[a["tier"]], -a["score"], a["name"]))
