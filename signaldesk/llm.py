"""Optional Claude engine for title classification, with a strict schema. Not run without a key.

The engine returns the same fields as the rules engine so both can be scored by the same evaluator.
"""
import json
import os
import time
import urllib.request

from .classify import FAMILIES, SENIORITIES

API = "https://api.anthropic.com/v1/messages"
GUIDE = (
    "Classify one job title for a seller of payroll, HR and scheduling software.\n"
    "role_family: people_ops (HR, people, recruiting, compensation, L&D, HR systems); finance "
    "(internal finance and accounting); frontline (hourly or shift-based staff and their on-site "
    "supervisors: nursing, technicians, assistants, aides, retail, restaurant, warehouse, drivers, "
    "trades, teachers, front desk); clinical_professional (physicians, dentists, veterinarians, "
    "therapists, dietitians, social workers); corporate (everything else); not_a_role (talent "
    "communities, general applications, pipeline postings).\n"
    "seniority: executive (C-level, VP, Head of); director; manager (manages people: Manager of a "
    "team, Supervisor, store/site/general manager, chefs who run a kitchen); individual (including "
    "Product, Program, Account and Partner Managers, and Lead titles that are not team leads).\n"
    "Product or engineering titles that mention payroll or benefits are corporate."
)
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["role_family", "seniority"],
    "properties": {"role_family": {"type": "string", "enum": list(FAMILIES)},
                   "seniority": {"type": "string", "enum": list(SENIORITIES)}},
}


def available():
    return bool(os.environ.get("ANTHROPIC_API_KEY")) and bool(os.environ.get("ANTHROPIC_MODEL"))


def classify_with_claude(title, model=None):
    if not available():
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    body = {
        "model": model or os.environ["ANTHROPIC_MODEL"],
        "max_tokens": 200,
        "system": GUIDE,
        "tools": [{"name": "label_title", "description": "Record the labels.", "input_schema": SCHEMA}],
        "tool_choice": {"type": "tool", "name": "label_title"},
        "messages": [{"role": "user", "content": json.dumps({"title": title})}],
    }
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
        "content-type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    elapsed = (time.perf_counter() - start) * 1000
    block = next(b for b in data["content"] if b["type"] == "tool_use")
    out = block["input"]
    if out.get("role_family") not in FAMILIES or out.get("seniority") not in SENIORITIES:
        raise ValueError(f"Schema violation: {out}")
    return {**out, "part_time": False, "shift_language": False, "hr_systems": False,
            "why": {"role_family": "claude", "seniority": "claude"},
            "usage": data.get("usage", {}), "elapsed_ms": elapsed}
