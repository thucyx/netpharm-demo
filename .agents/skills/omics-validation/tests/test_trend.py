"""Scientific regression checks for the published GEO treatment matrices."""
import contextlib
import io
import json
from pathlib import Path
import unittest

from trend import analyze, COHORTS, main


class TreatmentEvidenceTests(unittest.TestCase):
    def test_four_cohorts_keep_tissue_pairing_and_published_estimates(self):
        cases = [
            (COHORTS["rheumatoid arthritis"][0], 12, -35.329),
            (COHORTS["crohn's disease"][0], 18, 61.128),
            (COHORTS["crohn's disease"][1], 18, -115.461),
            (COHORTS["ulcerative colitis"][0], 24, -225.575),
        ]
        for cohort, n, expected in cases:
            with self.subTest(cohort=cohort):
                result = analyze("followup", ["IL6", "IL17A", "GeneX"], cohort)
                il6 = result["results"]["IL6"][0]
                self.assertEqual(il6["probe"], "205207_at")
                point = il6["values"][cohort[5]]
                self.assertEqual(point["pairs"], n)
                self.assertAlmostEqual(point["mean_change"], expected, places=3)
                pairs = result["paired_samples"]
                self.assertEqual(len(pairs), n)
                self.assertEqual(len({p[0] for p in pairs}), n)
                self.assertEqual(len({p[1] for p in pairs}), n)
                for before, after in pairs:
                    self.assertTrue(before.startswith(cohort[1]))
                    self.assertEqual(before[:-len(cohort[3])], after[:-len(cohort[4])])
                self.assertEqual(len(result["results"]["IL17A"]), 2)
                self.assertEqual(result["missing"], ["GENEX"])
                self.assertEqual(result["results"]["GENEX"], [])

    def test_psoriasis_visits_have_different_available_pairs(self):
        result = analyze("followup", ["IL6"])
        points = result["results"]["IL6"][0]["values"]
        self.assertEqual([points[str(w)]["pairs"] for w in (1, 2, 4, 12)], [15, 15, 14, 15])
        for week, expected in zip((1, 2, 4, 12), (-.07314448466666666, -.07297329313333334, -.09418358249999995, -.034)):
            self.assertAlmostEqual(points[str(week)]["mean_change"], expected, places=3)

    def test_severity_zero_is_distinct_from_missing_and_probe_disagreement(self):
        result = analyze("severity", ["IL6", "IL17A", "CACNG3", "GeneX"])
        il6 = result["results"]["IL6"][0]["values"]
        self.assertEqual((il6["mild_n"], il6["severe_n"]), (14, 13))
        self.assertAlmostEqual(il6["severe_minus_mild"], -1.317, places=3)
        self.assertEqual(result["results"]["CACNG3"][0]["values"]["severe_minus_mild"], 0)
        self.assertNotIn("CACNG3", result["missing"])
        il17 = result["results"]["IL17A"]
        self.assertEqual(len(il17), 2)
        self.assertEqual(il17[0]["values"]["severe_minus_mild"], 0)
        self.assertLess(il17[1]["values"]["severe_minus_mild"], -1)
        self.assertIn("GENEX", result["missing"])

    def test_unsupported_tissue_is_not_silently_widened(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            main(["--mode", "followup", "--disease", "克罗恩病", "--tissue", "皮肤", "--targets", "IL6"])
        self.assertEqual(json.loads(stream.getvalue())["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
