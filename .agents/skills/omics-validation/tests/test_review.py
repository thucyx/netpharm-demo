"""Independent delivery review; altered caches below are fault fixtures, not research evidence."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from omics_baseline.query import analyze
from omics_baseline.storage import ROOT, digest, read_json, read_tsv, write_json


class DeliveryReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="omics review ")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def copied_data(self):
        target = self.work / "data"
        shutil.copytree(ROOT / "data", target)
        return target

    def run_cli(self, catalog, out):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "run.py"), "query",
             "--disease", "psoriasis", "--targets", "IL17A", "--catalog", str(catalog),
             "--output-dir", str(out)], cwd=self.work, capture_output=True, text=True,
            encoding="utf-8", timeout=30,
        )

    def test_incomplete_catalog_metadata_returns_structured_error(self):
        """A damaged custom catalog must not crash halfway through report generation."""
        data = self.copied_data()
        catalog = read_json(data / "catalog.json")
        del catalog["comparisons"][0]["disease_n"]
        write_json(data / "catalog.json", catalog)
        out = self.work / "result"
        process = self.run_cli(data / "catalog.json", out)
        self.assertEqual(process.returncode, 1)
        self.assertTrue((out / "result.json").exists(), process.stderr)
        self.assertEqual(read_json(out / "result.json")["status"], "error")
        self.assertEqual({p.name for p in out.iterdir()},
                         {"result.json", "report.md", "comparisons.tsv", "expression_evidence.tsv"})

    def test_empty_cache_is_not_reported_as_absent_target(self):
        """Header-only data cannot substantiate 'not_in_result', even if its hash matches."""
        data = self.copied_data()
        catalog = read_json(data / "catalog.json")
        comparison = catalog["comparisons"][0]
        normalized = data / comparison["results_file"]
        normalized.write_text("gene_id\tgene_symbol\tlog2fc\tadjusted_p\tsource_row\n", encoding="utf-8")
        comparison["results_sha256"] = digest(normalized)
        write_json(data / "catalog.json", catalog)
        with self.assertRaises(ValueError):
            analyze({"disease": "psoriasis", "targets": ["IL17A"]}, data / "catalog.json")

    def test_raw_and_normalized_files_are_checked_independently(self):
        data = self.copied_data()
        comparison = read_json(data / "catalog.json")["comparisons"][0]
        raw = data / comparison["raw_file"]
        raw.write_bytes(raw.read_bytes() + b"\ncorruption\n")
        with self.assertRaises(ValueError):
            analyze({"disease": "psoriasis", "targets": ["IL17A"]}, data / "catalog.json")

    def test_entire_normalized_table_preserves_published_values(self):
        """Full-table transform audit uses the bundled official source, no significance recomputation."""
        comparison = read_json(ROOT / "data/catalog.json")["comparisons"][0]
        original = read_tsv(ROOT / "data" / comparison["raw_file"])
        normalized = read_tsv(ROOT / "data" / comparison["results_file"])
        self.assertEqual(len(original), comparison["gene_count"])
        self.assertEqual(len(normalized), len(original))
        self.assertGreater(len(original), 0)
        for line, (raw, row) in enumerate(zip(original, normalized), start=2):
            self.assertEqual((row["gene_id"], row["gene_symbol"], row["log2fc"],
                              row["adjusted_p"], row["source_row"]),
                             (raw["Gene ID"], raw["Gene Name"], raw["g2_g1.log2foldchange"],
                              raw["g2_g1.p-value"], str(line)), f"source row {line}")

    def test_relocated_skill_runs_outside_project_cwd(self):
        """Data lookup must follow the script location, including non-ASCII and space paths."""
        relocated = self.work / "课程 作业" / "omics-validation"
        shutil.copytree(ROOT, relocated, ignore=shutil.ignore_patterns("outputs", "__pycache__"))
        out = self.work / "答辩 演示"
        process = subprocess.run(
            [sys.executable, "-X", "utf8", str(relocated / "scripts" / "run.py"), "query",
             "--disease", "银屑病", "--targets", "IL17A", "CACNG3", "GeneX",
             "--output-dir", str(out)], cwd=self.work, capture_output=True, text=True,
            encoding="utf-8", timeout=30,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        result = read_json(out / "result.json")
        self.assertEqual(result["status"], "partial")
        self.assertEqual([row["status"] for row in result["data"]["validation"]],
                         ["significant", "missing_statistics", "not_in_result"])
        self.assertEqual(result["data"]["validation"][0]["log2fc"], 6.7)


if __name__ == "__main__":
    unittest.main()
