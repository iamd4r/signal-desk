"""Command line: python -m signaldesk [build|eval|brief TOKEN|export]."""
import argparse
import json

from . import DATA, REPORTS, ROOT
from .brief import brief
from .evaluate import coverage_report, evaluate, load_gold, metrics, summary
from .classify import FAMILIES, SENIORITIES, classify
from .ingest import build_db
from .score import load_config, rank
from .signals import account_signals


def ranked():
    return rank(account_signals(build_db()), load_config())


def blind(engine):
    gold = load_gold(DATA / "blind" / "labels.csv")
    preds = [(g, engine(g["title"])) for g in gold]
    return {"role_family": metrics([(g["role_family"], p["role_family"]) for g, p in preds], FAMILIES),
            "seniority": metrics([(g["seniority"], p["seniority"]) for g, p in preds], SENIORITIES)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="signaldesk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="rank accounts and print the table")
    ev = sub.add_parser("eval", help="score the title classifier")
    ev.add_argument("--engine", choices=["rules", "claude"], default="rules")
    b = sub.add_parser("brief", help="print one account's call brief")
    b.add_argument("token")
    sub.add_parser("export", help="write docs/data.json for the static demo")
    args = ap.parse_args(argv)

    if args.cmd == "build":
        for a in ranked():
            print(f"{a['tier']:<11}{a['score']:>6}  {a['name']:<36}{a['open_roles']:>4} roles  "
                  f"{a['frontline_share']:.0%} frontline  {a['us_states']} states")
    elif args.cmd == "eval":
        if args.engine == "claude":
            from .llm import available, classify_with_claude
            if not available():
                print("Claude engine: not run (ANTHROPIC_API_KEY and ANTHROPIC_MODEL must both be set). No numbers reported.")
                return
            r = blind(classify_with_claude)
            (REPORTS / "classifier-blind-claude.json").write_text(json.dumps(r, indent=2))
            print(json.dumps({k: {"accuracy": v["accuracy"], "macro_f1": v["macro_f1"]} for k, v in r.items()}))
        else:
            r = evaluate()
            print(summary(r, "dev"))
            print(summary(r, "test") + "  (titles were read while writing rules: not blind)")
            b = blind(classify)
            print(f"blind: n={b['role_family']['n']} family acc={b['role_family']['accuracy']:.3f} "
                  f"macroF1={b['role_family']['macro_f1']:.3f} | seniority acc={b['seniority']['accuracy']:.3f}")
            cov = coverage_report()
            (REPORTS / "coverage.json").write_text(json.dumps(cov, indent=2), encoding="utf8")
            for k, v in cov.items():
                print(f"{k}: default-rule rate {v['default_rule_rate']:.0%}; accuracy when a rule fired "
                      f"{v['accuracy_when_rule_fired']:.0%} ({v['rule_fired']}), when defaulted "
                      f"{v['accuracy_when_default']:.0%} ({v['defaulted']})")
    elif args.cmd == "brief":
        acct = next(a for a in ranked() if a["token"] == args.token)
        print(json.dumps(brief(acct), indent=2))
    elif args.cmd == "export":
        export()


def export():
    cfg = load_config()
    accounts = ranked()
    for a in accounts:
        a["brief"] = brief(a)
    reports = {name: json.loads((REPORTS / name).read_text(encoding="utf8"))
               for name in ("classifier-dev-first-run.json", "classifier-dev-and-seen-test.json",
                            "classifier-blind.json", "coverage.json")}
    out = {"config": cfg, "accounts": accounts, "reports": reports,
           "manifest": json.loads((DATA / "raw" / "manifest.json").read_text(encoding="utf8"))}
    path = ROOT / "docs" / "data.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf8")
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
