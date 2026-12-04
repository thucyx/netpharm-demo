"""Exercise the public commands in the order a host uses them."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from omics_baseline.storage import ROOT, read_json


class HostWorkflowTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.work = Path(workspace.name)

    def run_entry(self, command, *args, expected=0):
        out = self.work / command
        run = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/run.py"),
                              command, *args, "--output-dir", str(out)], cwd=self.work,
                             capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout)
        return read_json(out / "result.json")

    def test_choose_array_from_list(self):
        studies = self.run_entry("studies", "--disease", "psoriasis")
        self.assertEqual(studies["status"], "partial")
        self.assertEqual(studies["data"]["validation"], [])
        comparison = next(c["id"] for c in studies["data"]["candidates"] if c["assay"] == "bulk_microarray")
        for command in ("query", "pipeline"):
            result = self.run_entry(command, "--disease", "psoriasis", "--comparison-id", comparison,
                                    "--targets", "IL6")
            self.assertEqual(result["status"], "success")
            self.assertEqual([(r["comparison_id"], r["log2fc"]) for r in result["data"]["validation"]],
                             [(comparison, -1.3)])

    def test_studies_rejects_targets_in_json(self):
        source = self.work / "input.json"
        source.write_text(json.dumps({"disease": "psoriasis", "targets": ["IL6"]}), encoding="utf-8-sig")
        result = self.run_entry("studies", "--input", str(source), expected=1)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["data"]["validation"], [])

    def test_pipeline_cannot_widen_explicit_selection(self):
        source = self.work / "input.json"
        source.write_text(json.dumps({"disease": "psoriasis", "targets": ["IL6"],
                                      "comparison_id": "E-GEOD-54456:g2_g1"}), encoding="utf-8")
        result = self.run_entry("pipeline", "--input", str(source), "--mode", "consistency", expected=1)
        self.assertEqual(result["status"], "error")

    def test_ask_does_not_invent_skin_across_research(self):
        original = "用两项独立研究复核银屑病患者的 IL6。"
        result = self.run_entry("ask", "query", "--question", original, "--disease", "银屑病",
                                "--mode", "consistency", "--targets", "IL6")
        self.assertNotIn("tissue", result["query"])
        self.assertIsNone(result["request_context"]["tissue_quote"])
        self.assertEqual(len(result["data"]["validation"]), 2)

    def test_ask_rejects_ungrounded_filter_before_each_operation(self):
        for op in ("query", "studies", "pipeline"):
            with self.subTest(op=op):
                extra = [] if op == "studies" else ["--targets", "IL6"]
                result = self.run_entry("ask", op, "--question", "查银屑病的 IL6", "--disease", "银屑病",
                                        "--tissue", "skin", *extra, expected=1)
                self.assertEqual(result["status"], "error")
                self.assertFalse(result["data"].get("validation"))
                self.assertIn("组织", result["summary"])

    def test_ask_checks_json_tissue_after_merging_options(self):
        source = self.work / "input.json"
        source.write_text(json.dumps({"disease": "psoriasis", "targets": ["IL6"], "tissue": "skin"}))
        result = self.run_entry("ask", "--question", "Check IL6 in psoriasis", "--input", str(source), expected=1)
        self.assertEqual(result["status"], "error")

    def test_ask_keeps_explicit_tissue_and_verbatim_quote(self):
        cases = [("只查牙龈组织", "牙龈", "牙龈", "gingiva", "skipped"),
                 ("Use SKIN samples only", "皮肤", "SKIN", "skin", "success"),
                 ("只看血液", "血液", "血液", "血液", "skipped")]
        for original, requested, quote, normalized, status in cases:
            with self.subTest(original=original):
                result = self.run_entry("ask", "--question", original, "--disease", "银屑病",
                                        "--targets", "IL6", "--tissue", requested)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["request_context"], {"question": original, "tissue_quote": quote,
                                                            "effective_tissue": normalized})
                self.assertEqual(result["query"]["tissue"], normalized)

    def test_ask_rejects_unrestricted_negated_and_substring_matches(self):
        for original in ("不限制组织，皮肤也可以", "不要查皮肤，只查牙龈", "Check a skinny sample"):
            with self.subTest(original=original):
                result = self.run_entry("ask", "--question", original, "--disease", "银屑病",
                                        "--targets", "IL6", "--tissue", "skin", expected=1)
                self.assertEqual(result["status"], "error")

    def test_ask_requires_original_question(self):
        for op in ("query", "studies", "pipeline"):
            with self.subTest(op=op):
                run = subprocess.run([sys.executable, str(ROOT / "scripts/run.py"), "ask", op,
                                      "--disease", "银屑病", "--output-dir", str(self.work / "absent")],
                                     capture_output=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(b"--question", run.stderr)
                self.assertFalse((self.work / "absent/result.json").exists())
