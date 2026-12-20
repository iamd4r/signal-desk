"""Score the title classifier against the hand-labelled gold set, by company split."""
import csv
import json
from collections import Counter

from . import DATA, REPORTS
from .classify import FAMILIES, SENIORITIES, classify
from .ingest import split_of


def load_gold(path=None):
    path = path or DATA / "gold" / "labels.csv"
    with open(path, encoding="utf8", newline="") as fh:
        return list(csv.DictReader(fh))


def metrics(pairs, labels):
    """pairs: list of (expected, predicted). Per-class precision/recall/F1, accuracy, macro F1."""
    per = {}
    for lab in labels:
        tp = sum(e == lab and p == lab for e, p in pairs)
        fp = sum(e != lab and p == lab for e, p in pairs)
        fn = sum(e == lab and p != lab for e, p in pairs)
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / (tp + fn) if tp + fn else None
        f1 = (2 * prec * rec / (prec + rec)) if prec and rec else (0.0 if (tp + fn) else None)
        per[lab] = {"support": tp + fn, "precision": prec, "recall": rec, "f1": f1}
    present = [v["f1"] for v in per.values() if v["support"]]
    return {
        "n": len(pairs),
        "accuracy": sum(e == p for e, p in pairs) / len(pairs),
        "macro_f1": sum(present) / len(present),
        "per_class": per,
        "confusion": {f"{e} -> {p}": n for (e, p), n in sorted(Counter(pairs).items()) if e != p},
    }


def evaluate(engine=classify, gold=None):
    gold = gold or load_gold()
    out = {}
    for split in ("dev", "test"):
        rows = [g for g in gold if split_of(g["company"]) == split]
        preds = [(g, engine(g["title"])) for g in rows]
        out[split] = {
            "companies": sorted({g["company"] for g in rows}),
            "role_family": metrics([(g["role_family"], p["role_family"]) for g, p in preds], FAMILIES),
            "seniority": metrics([(g["seniority"], p["seniority"]) for g, p in preds], SENIORITIES),
            "errors": [{"company": g["company"], "title": g["title"],
                        "expected": [g["role_family"], g["seniority"]],
                        "predicted": [p["role_family"], p["seniority"]], "why": p["why"]}
                       for g, p in preds
                       if (g["role_family"], g["seniority"]) != (p["role_family"], p["seniority"])],
        }
    return out


def summary(result, split):
    r = result[split]
    return (f"{split}: n={r['role_family']['n']} family acc={r['role_family']['accuracy']:.3f} "
            f"macroF1={r['role_family']['macro_f1']:.3f} | seniority acc={r['seniority']['accuracy']:.3f} "
            f"macroF1={r['seniority']['macro_f1']:.3f} | errors={len(r['errors'])}")


def write(result, name):
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / name).write_text(json.dumps(result, indent=2), encoding="utf8")


def coverage(rows, engine=classify):
    """Split accuracy by whether a specific rule fired or the classifier fell back to its default.

    The default-rule rate needs no labels, so it can run on every new board as a drift alarm.
    """
    hit, miss = [], []
    for r in rows:
        p = engine(r["title"])
        (miss if p["why"]["role_family"] == "default" else hit).append(p["role_family"] == r["role_family"])
    n = len(rows)
    return {"n": n, "default_rule_rate": len(miss) / n,
            "accuracy_when_rule_fired": sum(hit) / len(hit) if hit else None, "rule_fired": len(hit),
            "accuracy_when_default": sum(miss) / len(miss) if miss else None, "defaulted": len(miss)}


def coverage_report():
    gold = load_gold()
    blind = load_gold(DATA / "blind" / "labels.csv")
    return {
        "dev": coverage([g for g in gold if split_of(g["company"]) == "dev"]),
        "seen_test": coverage([g for g in gold if split_of(g["company"]) == "test"]),
        "blind": coverage(blind),
    }
