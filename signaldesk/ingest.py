"""Load the job board snapshots into SQLite and parse locations into US states."""
import csv
import hashlib
import json
import re
import sqlite3

from . import DATA

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
NAME_TO_CODE = {v.lower(): k for k, v in STATES.items()}
NON_US = re.compile(r"\b(sydney|melbourne|mexico|toronto|ontario|london|canada|australia)\b", re.I)
# Two-letter codes are only trusted after a comma, hyphen, semicolon or space at a token end,
# so "Remote - USA" or "OAK" never read as a state.
CODE = re.compile(r"(?:,|-|;|\s)\s*([A-Za-z]{2})(?:\s+\d{5})?\s*(?:-\s*(?:Hybrid|Remote|Onsite))?\s*(?:\(|$)")
SPLIT = re.compile(r";")


def parse_states(locations):
    """Return (set of US state codes, has_non_us) for one posting's location string."""
    found, non_us = set(), False
    for part in SPLIT.split(locations or ""):
        part = part.strip()
        if not part:
            continue
        if NON_US.search(part):
            non_us = True
            continue
        low = part.lower()
        if re.search(r"\bD\.?C\.?\b", part):
            found.add("DC")
            continue
        named = [code for name, code in NAME_TO_CODE.items() if re.search(rf"\b{name}\b", low)]
        # "Washington" can be a state or a street; only trust it when nothing else matched.
        if named:
            if "WA" in named and len(named) > 1:
                named.remove("WA")
            found.update(named)
            continue
        m = CODE.search(part)
        if m and m.group(1).upper() in STATES:
            found.add(m.group(1).upper())
    return found, non_us


def load_boards(raw_dir=None):
    raw_dir = raw_dir or DATA / "raw"
    manifest = json.loads((raw_dir / "manifest.json").read_text(encoding="utf8"))
    boards = []
    for entry in manifest:
        path = raw_dir / f"{entry['token']}.tsv"
        with path.open(encoding="utf8", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        if len(rows) != entry["jobs"]:
            raise ValueError(f"{entry['token']}: manifest says {entry['jobs']} jobs, file has {len(rows)}")
        boards.append((entry, rows))
    return boards


def split_of(token):
    """Company-level split fixed before any rule was written: 4 test companies by SHA-256 order."""
    order = sorted(TOKENS_AT_SPLIT, key=lambda t: hashlib.sha256(t.encode()).hexdigest())
    return "test" if token in order[:4] else "dev"


TOKENS_AT_SPLIT = (
    "amarok", "boulevard", "bythebayhealth", "day1academies", "gusto", "habitathealth",
    "intowngolfclub", "jennikayne", "nabis", "tpreducationllc", "veritasvetpartners", "zipcolimited",
)

SCHEMA = """
CREATE TABLE companies (token TEXT PRIMARY KEY, name TEXT, industry TEXT, jobs INTEGER,
                        retrieved_note TEXT, source_url TEXT, split TEXT);
CREATE TABLE postings (id TEXT PRIMARY KEY, token TEXT REFERENCES companies, title TEXT,
                       locations TEXT, updated_at TEXT, url TEXT, non_us INTEGER);
CREATE TABLE posting_states (posting_id TEXT REFERENCES postings, state TEXT);
"""


def build_db(path=":memory:", raw_dir=None):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    for entry, rows in load_boards(raw_dir):
        con.execute("INSERT INTO companies VALUES (?,?,?,?,?,?,?)",
                    (entry["token"], entry["company_name"], entry["industry"], entry["jobs"],
                     entry["retrieved_note"], entry["source_url"], split_of(entry["token"])))
        for r in rows:
            states, non_us = parse_states(r["locations"])
            con.execute("INSERT INTO postings VALUES (?,?,?,?,?,?,?)",
                        (r["id"], entry["token"], r["title"], r["locations"], r["updated_at"],
                         r["url"], int(non_us)))
            con.executemany("INSERT INTO posting_states VALUES (?,?)", [(r["id"], s) for s in sorted(states)])
    con.commit()
    return con
