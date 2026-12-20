"""Write a call brief from signals alone. Every claim points to a posting; nothing is invented."""
import json

from . import REPORTS


def blind_accuracy():
    try:
        r = json.loads((REPORTS / "classifier-blind.json").read_text(encoding="utf8"))
        return r["blind"]["role_family"]["accuracy"]
    except (OSError, KeyError, ValueError):
        return None

PERSONAS = [
    ("hr_systems_hire", "HRIS or People Systems owner",
     "They are hiring for HR systems work, which usually means a system is being built out or replaced."),
    ("finance_leader_hire", "the incoming finance leader",
     "A new finance leader tends to review payroll cost and vendor spend in their first quarter."),
    ("people_ops_openings", "Head of People or HR",
     "Open People-team roles suggest the HR function is growing."),
]


def why_now(a):
    lines = []
    if a["frontline_roles"]:
        states = f" across {a['us_states']} states" if a["us_states"] > 1 else ""
        lines.append({"text": f"{a['frontline_roles']} of {a['open_roles']} open roles are frontline or "
                              f"shift-based{states}.", "evidence": a["evidence"]["frontline"]})
    if a["flexible_schedule_roles"]:
        lines.append({"text": f"{a['flexible_schedule_roles']} postings mention part-time, per diem, "
                              f"seasonal, relief or shift work.", "evidence": []})
    if a["frontline_manager_openings"]:
        lines.append({"text": f"{a['frontline_manager_openings']} openings manage frontline teams "
                              f"(new or backfilled site leadership).",
                      "evidence": a["evidence"]["frontline_managers"]})
    if a["hr_systems_hire"]:
        lines.append({"text": "Hiring for HR systems work.", "evidence": a["evidence"]["hr_systems"]})
    if a["finance_leader_hire"]:
        lines.append({"text": "Hiring a finance leader.", "evidence": a["evidence"]["finance_leader"]})
    if a["people_ops_openings"]:
        lines.append({"text": f"{a['people_ops_openings']} People/HR opening(s).",
                      "evidence": a["evidence"]["people_ops"]})
    return lines


def who_to_call(a):
    picks = [(who, why) for key, who, why in PERSONAS if a[key]]
    if a["frontline_share"] >= 0.4:
        picks.insert(0, ("VP or Director of Operations",
                         "Most open roles are hourly or shift-based, so scheduling and time tracking "
                         "land on operations first."))
    return [{"persona": who, "reason": why} for who, why in picks] or [
        {"persona": "Head of People or HR", "reason": "Default owner for payroll and HR software."}]


def opener(a):
    if a["frontline_roles"] >= 3:
        where = f" across {a['us_states']} states" if a["us_states"] > 1 else ""
        return (f"I noticed {a['name']} has {a['frontline_roles']} frontline roles open{where}. "
                f"When teams hire at that pace, building schedules and getting hours into payroll "
                f"is usually where managers lose time. How are you handling that today?")
    if a["finance_leader_hire"]:
        return (f"I saw {a['name']} is hiring a finance leader. Payroll cost and HR vendor spend "
                f"often get a fresh look in that first quarter. Is that on the list?")
    return (f"I noticed {a['name']} is hiring. How are payroll and scheduling holding up as the "
            f"team grows?")


def brief(a):
    return {
        "account": a["name"], "tier": a["tier"], "score": a["score"],
        "why_now": why_now(a), "who_to_call": who_to_call(a), "opener": opener(a),
        "discovery_questions": [
            "Who builds schedules today, and in what tool?",
            "How do approved hours get into payroll, and who fixes the errors?",
            "Which states do you run payroll in, and who keeps up with each state's rules?",
        ],
        "caveats": [
            f"Postings snapshot: {a['snapshot']}. Roles may be filled or closed.",
            "Signals are inferred from job titles only; descriptions were not read.",
            _accuracy_caveat(),
        ],
    }


def _accuracy_caveat():
    acc = blind_accuracy()
    if acc is None:
        return "The title classifier has no blind evaluation on record. Check the evidence links."
    return (f"The title classifier was {acc:.0%} accurate on role family for industries it was not "
            f"written against (see Evaluation). Check the evidence links before relying on counts.")
