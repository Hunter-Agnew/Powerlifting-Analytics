import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import bandit, cohorts, frequency, ranks, split
from comparison import VALUES, compare, tails
from prepare import clean


class Pipeline(unittest.TestCase):
    def test_cleaning(self):
        row = {
            "Name": "Sample",
            "Sex": "F",
            "Event": "SBD",
            "Age": "26",
            "BodyweightKg": "70",
            "TotalKg": "400",
            "Dots": "405",
            "Place": "1",
            "Equipment": "Raw",
            "Tested": "Yes",
            "Federation": "USAPL",
            "Date": "2021-01-01",
        }
        cases = [
            {},
            {"Age": "17"},
            {"Place": "DQ"},
            {"TotalKg": "-1"},
            {"Event": "B"},
            {"Date": "2026-04-29"},
            {"Equipment": "Invalid"},
            {"Name": None},
        ]
        result = clean(pd.DataFrame([row | change for change in cases]))
        self.assertEqual(len(result), 1)
        self.assertNotIn("Name", result)
        self.assertEqual(result.tested.iloc[0], 1)

    def test_holdout(self):
        data = pd.DataFrame(
            {
                "id": [5, 6, 5, 6],
                "Date": pd.to_datetime(["2024-01-01"] * 2 + ["2025-01-01"] * 2),
            }
        )
        train, test = split(data)
        self.assertEqual(train.index.tolist(), [1])
        self.assertEqual(test.index.tolist(), [2])

    def test_midranks(self):
        np.testing.assert_allclose(ranks([1, 2, 2, 3], [0, 2, 4]), [0, 50, 100])

    def test_histogram(self):
        self.assertEqual(
            frequency(pd.DataFrame({"Dots": [201.2, 199.9, 200]})),
            [[200, 2], [201, 1]],
        )

    def test_latest_and_suppression(self):
        sample = pd.DataFrame(
            {
                "id": list(range(100)) + [0],
                "Sex": "F",
                "Equipment": "Raw",
                "age": "24–39",
                "weight": "60–75",
                "tested": 1,
                "Federation": "USAPL",
                "Dots": [300] * 100 + [400],
            }
        )
        key = "F|Raw|24–39|All|All"
        self.assertEqual(cohorts(sample)[key], [[300, 99], [400, 1]])
        self.assertEqual(cohorts(sample.iloc[:99]), {})

    def test_explore_then_choose(self):
        # Each arm is tried once. On round four the previously best arm loses.
        result = bandit(np.array([[0, 50, 70]] * 3 + [[100, 0, 0]]))
        self.assertEqual(result["counts"], [2, 1, 1])
        self.assertEqual(result["adaptive"], 55)


class Comparison(unittest.TestCase):
    def test_ties(self):
        x = np.tile(np.array([1.0, 2.0, 2.0, 4.0])[:, None], (1, 6))
        n, cut, mean = tails(x, np.array([50]))
        self.assertEqual(n[0], 3)
        self.assertEqual(cut[0], 2)
        self.assertAlmostEqual(mean[0, 0], 8 / 3)

    def test_sparse_tails_and_deduplication(self):
        df = pd.DataFrame(np.ones((200, 6)), columns=VALUES)
        df["id"] = range(200)
        df["tested"] = [1] * 100 + [0] * 100
        df["Dots"] = list(range(100)) * 2
        df.loc[df.tested == 0, VALUES[0]] = 1.1
        result = compare(pd.concat([df, df]))
        self.assertEqual(result["base"], [100, 100])
        self.assertEqual(list(result["rows"]), ["50"])
        self.assertEqual(result["rows"]["50"]["stats"][0][2], 10)
        self.assertIsNone(compare(df.iloc[:199]))

    def test_study_outputs(self):
        study = json.loads(Path("comparison.json").read_text())
        for g in study["grid"].values():
            self.assertGreaterEqual(min(g["base"]), 100)
            previous = g["base"]
            for r in g["rows"].values():
                self.assertGreaterEqual(min(r["n"]), 30)
                self.assertTrue(all(a <= b for a, b in zip(r["n"], previous)))
                previous = r["n"]
                for t, u, m, lo, hi in r["stats"]:
                    self.assertLessEqual(lo, m)
                    self.assertLessEqual(m, hi)
                    self.assertAlmostEqual(m, 100 * (u / t - 1), delta=0.02)
        for a in study["adjusted"].values():
            self.assertAlmostEqual(sum(x[0] for x in a[:3]), a[3][0], delta=0.1)


class MeetTests(unittest.TestCase):
    def test_leave_one_out(self):
        from meets import fields

        d = pd.DataFrame(
            {
                "meet": "m",
                "pool": "test",
                "Sex": "M",
                "Equipment": "Raw",
                "division": "Open",
                "WeightClassKg": ["90", "90", "90", "90", "100"],
                "score": [500, 400, 300, 200, 100],
                "kg": [700, 600, 500, 400, 300],
                "person": list("abcde"),
            }
        )
        r = fields(d).set_index("person")
        self.assertEqual(r.loc["a", "best"], 400)
        self.assertEqual(r.loc["a", "podium"], 400)
        self.assertEqual(r.loc["d", "podium"], 500)
        self.assertEqual(r.loc["e", "win"], 0)
        self.assertEqual(r.loc["e", "five"], 500)
        self.assertTrue((fields(d.iloc[:4].copy()).five == -1).all())

    def test_group_mass_and_validation(self):
        m = json.loads(Path("meets.json").read_text())
        for pool in ["classes", "division"]:
            for row in m[pool].values():
                self.assertGreaterEqual(row["meets"], 20)
                self.assertGreaterEqual(row["n"], 100)
                self.assertEqual(sum(v[1] for v in row["rows"]), row["n"])
                for _, n, solo, rivals, x, y in row["rows"]:
                    self.assertLessEqual(solo, n)
                    self.assertEqual(sum(x[1::2]), n)
                    self.assertEqual(sum(y[1::2]), n)
        for result in m["validation"].values():
            self.assertEqual(sum(b[0] for b in result["bins"]), result["overall"][0])
            self.assertLessEqual(result["overall"][0], m["eligible"])
            if "coverage" in result:
                self.assertEqual(result["coverage"], sorted(result["coverage"]))


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path("results.json").read_text())
        cls.data["study"] = json.loads(Path("comparison.json").read_text())
        cls.data["meets"] = json.loads(Path("meets.json").read_text())

    def test_groups(self):
        self.assertGreater(len(self.data["groups"]), 0)
        for key, hist in self.data["groups"].items():
            self.assertEqual(len(key.split("|")), 5)
            self.assertGreaterEqual(sum(n for v, n in hist), 100)
            self.assertTrue(all(1 <= v <= 900 and n > 0 for v, n in hist))

    def test_no_person_fields(self):
        def check(obj):
            if isinstance(obj, dict):
                self.assertFalse(
                    set(obj)
                    & {"Name", "id", "Date", "MeetName", "Country", "BirthYearClass"}
                )
                for child in obj.values():
                    check(child)
            elif isinstance(obj, list):
                for child in obj:
                    check(child)

        check(self.data)

    def test_bundle_current(self):
        content = Path("index.html").read_text()
        source = Path("dashboard.html").read_text()
        payload = json.dumps(
            self.data, ensure_ascii=False, separators=(",", ":")
        ).replace("<", r"\u003c")
        self.assertEqual(content, source.replace("__REPORT__", payload))


if __name__ == "__main__":
    unittest.main()
