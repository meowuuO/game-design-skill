import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-design/scripts"
sys.path.insert(0, str(SCRIPTS))
from tables import check, load, diff, write
from coverage_map import matrix


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / "tests/fixtures/签到"
        self.data = load(self.folder / "数据.json")
        self.schema = load(self.folder / "规则.json")

    def test_book(self):
        self.assertEqual(load(self.folder / "配置与验收.xlsx"), self.data)
        self.assertFalse(check(self.schema, self.data)[0])

    def test_missing_rule(self):
        self.data["验收"] = self.data["验收"][:2]
        self.assertEqual(matrix(self.data)["missing"], ["R2", "R3"])

    def test_invalid_link(self):
        self.data["验收"][0]["规则"] = "R1|R1|R2|R9"
        m = matrix(self.data)
        self.assertEqual(m["invalid"], [{"case":"T01", "rule":"R9"}])
        self.assertEqual(m["cases_by_rule"]["R1"].count("T01"), 1)

    def test_duplicate(self):
        self.data["验收"][0]["用例"] = "T02"
        with self.assertRaises(ValueError):
            matrix(self.data)

    def test_ref(self):
        self.data["签到"][0]["奖励编号"] = "UNKNOWN"
        self.assertTrue(check(self.schema, self.data)[0])

    def test_bounds(self):
        for val in (0, 8, 1.5, True, None):
            self.data["签到"][0]["天数"] = val
            self.assertTrue(check(self.schema, self.data)[0])

    def test_diff(self):
        a = check(self.schema, self.data)[1]
        self.data["签到"].reverse()
        self.assertFalse(diff(self.schema, a, check(self.schema, self.data)[1]))
        self.data["签到"][0]["数量"] = 2
        self.assertEqual(diff(self.schema, a, check(self.schema, self.data)[1])[0]["key"], 7)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"items.csv"
            d = {"items":[{"id":"001"}]}
            write(d, f)
            self.assertEqual(load(f), d)
            with self.assertRaises(ValueError):
                write(d, f)
            d["items"][0]["id"] = "=1+1"
            with self.assertRaises(ValueError):
                write(d, f.with_name("other.csv"))

    def test_synthetic_log(self):
        from playtest import summarize
        mapping = {"fields":{"session":"id","time":"t","event":"action"},
                   "unit":"s","start":"begin","end":{"finish":"win"}}
        r = summarize([{"id":"x","t":0,"action":"begin"}],mapping)
        self.assertEqual(r["runs"][0]["status"],"incomplete")
