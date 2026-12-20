import csv
import hashlib
import json
import unittest
from pathlib import Path

from signaldesk import DATA, REPORTS, ROOT
from signaldesk.brief import brief
from signaldesk.classify import classify
from signaldesk.evaluate import load_gold, metrics
from signaldesk.ingest import build_db, parse_states, split_of
from signaldesk.score import load_config, rank, score_account
from signaldesk.signals import account_signals


class Locations(unittest.TestCase):
    def test_common_formats(self):
        cases = {
            "Denver, CO - Hybrid": {"CO"},
            "8750 Van Nuys Blvd, Panorama City, CA 91402": {"CA"},
            "Nashville-TN": {"TN"},
            "South Carolina, Columbia": {"SC"},
            "Seattle, Washington, United States": {"WA"},
            "Washington, DC": {"DC"},
            "Denver, CO;San Francisco, CA;New York, NY": {"CO", "CA", "NY"},
            "Remote - USA": set(),
            "Cash Ops - OAK": set(),
            "Woodbury Common": set(),
        }
        for text, expected in cases.items():
            self.assertEqual(parse_states(text)[0], expected, text)

    def test_non_us(self):
        self.assertTrue(parse_states("Melbourne; Sydney")[1])
        self.assertTrue(parse_states("Mexico city, Mexico")[1])
        self.assertFalse(parse_states("Austin, TX - Remote")[1])


class Classifier(unittest.TestCase):
    def test_product_titles_are_not_payroll_teams(self):
        self.assertEqual(classify("Principal Product Manager, Payroll Platform")["role_family"], "corporate")
        self.assertEqual(classify("Staff Software Engineer, HR Experience")["role_family"], "corporate")

    def test_hr_systems(self):
        r = classify("Workday System Developer")
        self.assertEqual((r["role_family"], r["hr_systems"]), ("people_ops", True))

    def test_manager_is_not_always_a_people_manager(self):
        self.assertEqual(classify("Senior Product Manager - Commerce")["seniority"], "individual")
        self.assertEqual(classify("Call Center Manager (Enrollment)")["seniority"], "manager")
        self.assertEqual(classify("Executive Assistant to the CEO")["seniority"], "individual")

    def test_every_decision_is_explained(self):
        r = classify("Hospice Aide")
        self.assertTrue(r["why"]["role_family"] and r["why"]["seniority"])

    def test_frozen_classifier_matches_recorded_hash(self):
        recorded = (REPORTS / "classifier-frozen.sha256").read_text().split()[0]
        actual = hashlib.sha256((ROOT / "signaldesk" / "classify.py").read_bytes()).hexdigest()
        self.assertEqual(actual, recorded, "classify.py changed after the blind evaluation; "
                         "collect a new blind set before reporting new numbers")


class Data(unittest.TestCase):
    def test_gold_covers_every_posting_once(self):
        con = build_db()
        ids = {r[0] for r in con.execute("SELECT id FROM postings")}
        gold = load_gold()
        self.assertEqual(len(gold), len({g["id"] for g in gold}))
        self.assertEqual(ids, {g["id"] for g in gold})

    def test_split_is_by_company_and_fixed(self):
        tests = sorted({g["company"] for g in load_gold() if split_of(g["company"]) == "test"})
        self.assertEqual(tests, ["day1academies", "habitathealth", "tpreducationllc", "veritasvetpartners"])

    def test_blind_set_is_frozen_and_disjoint(self):
        path = DATA / "blind" / "labels.csv"
        recorded = (DATA / "blind" / "labels.sha256").read_text().split()[0]
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), recorded)
        blind = {g["company"] for g in load_gold(path)}
        self.assertFalse(blind & {g["company"] for g in load_gold()})


class Metrics(unittest.TestCase):
    def test_hand_computed(self):
        pairs = [("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]
        m = metrics(pairs, ("a", "b"))
        self.assertAlmostEqual(m["accuracy"], 0.75)
        self.assertAlmostEqual(m["per_class"]["a"]["recall"], 0.5)
        self.assertAlmostEqual(m["per_class"]["b"]["precision"], 2 / 3)


class Scoring(unittest.TestCase):
    def setUp(self):
        self.accounts = account_signals(build_db())
        self.cfg = load_config()

    def test_points_never_exceed_weights(self):
        for a in self.accounts:
            s = score_account(a, self.cfg)
            for p in s["parts"]:
                self.assertLessEqual(p["points"], p["max"])
            self.assertAlmostEqual(s["score"], sum(p["points"] for p in s["parts"]), places=6)

    def test_competitor_is_suppressed(self):
        tiers = {a["token"]: a["tier"] for a in rank(self.accounts, self.cfg)}
        self.assertEqual(tiers["gusto"], "Suppressed")

    def test_brief_cites_real_postings(self):
        urls = {p["url"] for a in self.accounts for p in a["postings"]}
        for a in rank(self.accounts, self.cfg):
            for line in brief(a)["why_now"]:
                for ev in line["evidence"]:
                    self.assertIn(ev["url"], urls)


class Export(unittest.TestCase):
    def test_demo_data_is_current(self):
        data = json.loads((ROOT / "docs" / "data.json").read_text(encoding="utf8"))
        fresh = rank(account_signals(build_db()), load_config())
        self.assertEqual([(a["token"], a["score"]) for a in data["accounts"]],
                         [(a["token"], a["score"]) for a in fresh])


if __name__ == "__main__":
    unittest.main()
