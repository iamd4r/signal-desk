"""Turn classified postings into account-level hiring signals, with the postings behind each one."""
from .classify import classify

SIGNAL_SQL = """
SELECT c.token, c.name, c.industry, c.retrieved_note, c.split,
       COUNT(DISTINCT p.id) AS open_roles,
       COUNT(DISTINCT s.state) AS us_states,
       SUM(p.non_us) AS non_us_roles
FROM companies c
JOIN postings p ON p.token = c.token
LEFT JOIN posting_states s ON s.posting_id = p.id
GROUP BY c.token
ORDER BY c.token
"""


def postings_for(con, token):
    rows = con.execute(
        "SELECT p.id, p.title, p.locations, p.updated_at, p.url, p.non_us, "
        "GROUP_CONCAT(s.state) FROM postings p LEFT JOIN posting_states s ON s.posting_id = p.id "
        "WHERE p.token = ? GROUP BY p.id ORDER BY p.title", (token,)).fetchall()
    out = []
    for pid, title, loc, updated, url, non_us, states in rows:
        out.append({"id": pid, "title": title, "locations": loc, "updated_at": updated, "url": url,
                    "non_us": bool(non_us), "states": sorted((states or "").split(",")) if states else [],
                    **classify(title)})
    return out


def account_signals(con):
    accounts = []
    for token, name, industry, note, split, open_roles, us_states, non_us in con.execute(SIGNAL_SQL):
        posts = postings_for(con, token)
        real = [p for p in posts if p["role_family"] != "not_a_role"]
        frontline = [p for p in real if p["role_family"] == "frontline"]
        people = [p for p in real if p["role_family"] == "people_ops"]
        finance_leaders = [p for p in real if p["role_family"] == "finance"
                           and p["seniority"] in ("director", "executive")]
        hr_sys = [p for p in real if p["hr_systems"]]
        fl_managers = [p for p in frontline if p["seniority"] != "individual"]
        flexible = [p for p in real if p["part_time"] or p["shift_language"]]
        n = len(real) or 1
        accounts.append({
            "token": token, "name": name, "industry": industry, "snapshot": note, "split": split,
            "open_roles": len(real),
            "placeholder_postings": len(posts) - len(real),
            "frontline_roles": len(frontline),
            "frontline_share": round(len(frontline) / n, 3),
            "flexible_schedule_roles": len(flexible),
            "us_states": us_states,
            "us_share": round(1 - (sum(p["non_us"] for p in real) / n), 3),
            "people_ops_openings": len(people),
            "hr_systems_hire": bool(hr_sys),
            "finance_leader_hire": bool(finance_leaders),
            "frontline_manager_openings": len(fl_managers),
            "default_rule_rate": round(sum(p["why"]["role_family"] == "default" for p in real) / n, 3),
            "evidence": {
                "frontline": [_ev(p) for p in frontline[:5]],
                "people_ops": [_ev(p) for p in people],
                "hr_systems": [_ev(p) for p in hr_sys],
                "finance_leader": [_ev(p) for p in finance_leaders],
                "frontline_managers": [_ev(p) for p in fl_managers[:5]],
            },
            "postings": posts,
        })
    return accounts


def _ev(p):
    return {"title": p["title"], "url": p["url"]}
