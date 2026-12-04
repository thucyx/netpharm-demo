"""小型合成夹具只测试边界；真实数据测试直接读取已交付缓存。"""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from omics_baseline.query import analyze
from omics_baseline.storage import ROOT, digest, read_json, write_json, write_tsv


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalog = {"version": "synthetic-test-only", "diseases": [
            {"id": "TEST:1", "name": "test", "aliases": ["测试病"]}], "comparisons": [{
                "id": "TEST:C1", "dataset_id": "SYNTHETIC", "disease_id": "TEST:1", "species": "Homo sapiens",
                "tissue": "skin", "assay": "bulk_rna_seq", "contrast": "disease_vs_control",
                "test_group": "disease", "reference_group": "control", "p_value_type": "adjusted",
                "disease_n": 3, "control_n": 3, "disease_runs": 3, "control_runs": 3,
                "source": "Synthetic fixture", "source_url": "https://example.invalid/test",
                "results_file": "test.tsv", "raw_file": "test.tsv", "results_url": "https://example.invalid/test",
                "source_version": "synthetic", "retrieved_at": "synthetic", "log2fc_definition": "disease/control",
                "adjustment_method": "synthetic", "statistics_documentation": "synthetic"}]}
        self.rows = [
            {"gene_id": "ENSG00000000001", "gene_symbol": "A", "log2fc": "2", "adjusted_p": "0.01", "source_row": 2},
            {"gene_id": "ENSG00000000002", "gene_symbol": "B", "log2fc": "-1", "adjusted_p": "0.05", "source_row": 3},
            {"gene_id": "ENSG00000000003", "gene_symbol": "C", "log2fc": "0", "adjusted_p": "NA", "source_row": 4},
            {"gene_id": "ENSG00000000004", "gene_symbol": "D", "log2fc": "NA", "adjusted_p": "0.001", "source_row": 5},
            {"gene_id": "ENSG00000000005", "gene_symbol": "DUP", "log2fc": "1", "adjusted_p": "0", "source_row": 6},
            {"gene_id": "ENSG00000000006", "gene_symbol": "DUP", "log2fc": "-1", "adjusted_p": "1", "source_row": 7}]
        self.save()

    def save(self):
        write_tsv(self.root / "test.tsv", self.rows, ["gene_id", "gene_symbol", "log2fc", "adjusted_p", "source_row"])
        for c in self.catalog["comparisons"]:
            c["results_sha256"] = c["raw_sha256"] = digest(self.root / "test.tsv")
        write_json(self.root / "catalog.json", self.catalog)

    def query(self, **updates):
        return analyze({"disease": "test", "targets": ["A"], **updates}, self.root / "catalog.json")

    def test_significance_boundary_and_direction(self):
        r = self.query(targets=["A", "B"])["data"]["validation"]
        self.assertEqual([x["status"] for x in r], ["significant", "not_significant"])
        self.assertEqual([x["direction"] for x in r], ["up", "down"])
        self.assertEqual(r[0]["adjusted_p"], 0.01)

    def test_missing_is_not_nonsignificance(self):
        r = self.query(targets=["C", "D", "UNKNOWN"])
        self.assertEqual(r["status"], "partial")
        self.assertEqual([v["status"] for v in r["data"]["validation"]],
                         ["missing_statistics", "missing_statistics", "not_in_result"])
        self.assertIsNone(r["data"]["validation"][1]["direction"])
        self.assertEqual(r["data"]["validation"][0]["direction"], "zero_reported")

    def test_normalization_preserves_order_and_marks_duplicates(self):
        r = self.query(targets=[" a ", "ENSG00000000001.7", "A"])["data"]
        self.assertEqual(r["counts"]["unique_mapped_genes"], 1)
        self.assertEqual(r["validation"][1]["duplicate_of"], " a ")

    def test_ambiguous_symbol_not_arbitrarily_selected(self):
        r = self.query(targets=["DUP"])["data"]["validation"][0]
        self.assertEqual(r["status"], "ambiguous_id")
        self.assertIsNone(r["log2fc"])

    def test_explicit_id_resolves_ambiguous_symbol(self):
        self.assertEqual(self.query(targets=["ENSG00000000005"])["status"], "success")

    def test_multiple_comparisons_require_selection(self):
        other = copy.deepcopy(self.catalog["comparisons"][0])
        other["id"] = "TEST:C2"
        self.catalog["comparisons"].append(other)
        self.save()
        r = self.query()
        self.assertEqual(r["status"], "partial")
        self.assertEqual(len(r["data"]["candidates"]), 2)
        self.assertEqual(r["data"]["validation"], [])
        self.assertEqual(self.query(comparison_id="TEST:C2")["data"]["selected"]["id"], "TEST:C2")

    def test_disease_ambiguity(self):
        self.catalog["diseases"].append({"id": "TEST:2", "name": "other", "aliases": ["test"]})
        self.save()
        self.assertEqual(self.query()["status"], "partial")
        self.assertEqual(self.query(disease="TEST:1")["status"], "success")

    def test_no_matching_data(self):
        for kwargs in [{"disease": "unknown"}, {"tissue": "blood"}, {"species": "mouse"},
                       {"comparison_id": "missing"}, {"contrast": "treated_vs_untreated"}]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.query(**kwargs)["status"], "skipped")

    def test_species_and_tissue_aliases(self):
        self.assertEqual(self.query(species="9606", tissue="皮肤", disease="测试病")["status"], "success")

    def test_invalid_query(self):
        for changes in [{"alpha": 0}, {"alpha": 1}, {"alpha": float("nan")}, {"alpha": True},
                        {"targets": []}, {"targets": "A"}, {"targets": [""]}, {"disease": ""},
                        {"species": []}, {"typo": "x"}]:
            with self.subTest(changes=changes), self.assertRaises((ValueError, TypeError)):
                self.query(**changes)

    def test_invalid_statistics_rejected(self):
        for key, value in [("adjusted_p", "1.2"), ("log2fc", "inf"), ("adjusted_p", "bad")]:
            with self.subTest(key=key, value=value):
                previous = self.rows[0][key]
                self.rows[0][key] = value
                self.save()
                with self.assertRaises(ValueError):
                    self.query()
                self.rows[0][key] = previous

    def test_duplicate_gene_id_rejected(self):
        self.rows.append(self.rows[0].copy())
        self.save()
        with self.assertRaises(ValueError):
            self.query()

    def test_corrupt_cache_rejected(self):
        with (self.root / "test.tsv").open("a") as handle:
            handle.write("corruption")
        with self.assertRaises(ValueError):
            self.query()

    def test_missing_cache_rejected(self):
        (self.root / "test.tsv").unlink()
        with self.assertRaises(FileNotFoundError):
            self.query()

    def test_raw_p_not_mislabelled_adjusted(self):
        self.catalog["comparisons"][0]["p_value_type"] = "raw"
        self.save()
        with self.assertRaises(ValueError):
            self.query()

    def test_p_value_not_recomputed_for_target_subset(self):
        one = self.query(targets=["A"])["data"]["validation"][0]["adjusted_p"]
        many = self.query(targets=["A", "B", "C"])["data"]["validation"][0]["adjusted_p"]
        self.assertEqual(one, many)
        self.assertEqual(one, 0.01)

    def test_path_escape_rejected(self):
        self.catalog["comparisons"][0]["results_file"] = "../outside.tsv"
        self.save()
        with self.assertRaises(ValueError):
            self.query()


class RealDataTests(unittest.TestCase):
    def test_verified_real_values_and_metadata_offline(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("离线查询不得联网")):
            r = analyze({"disease": "银屑病", "targets": ["IL17A", "FLG", "GCLC", "GeneX"]}, ROOT / "data/catalog.json")
        c = r["data"]["selected"]
        self.assertEqual((c["disease_n"], c["control_n"], c["disease_runs"], c["control_runs"]), (92, 82, 95, 84))
        rows = r["data"]["validation"]
        self.assertEqual(rows[0]["log2fc"], 6.7)
        self.assertEqual(rows[0]["adjusted_p"], 7.62148851589926e-131)
        self.assertEqual(rows[1]["direction"], "down")
        self.assertEqual(rows[2]["status"], "not_significant")
        self.assertEqual(rows[3]["status"], "not_in_result")

    def test_cli_errors_produce_four_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "output"
            process = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "query", "--disease", "psoriasis",
                                      "--targets", "IL17A", "--alpha", "nan", "--output-dir", str(out)], capture_output=True)
            self.assertEqual(process.returncode, 1)
            self.assertEqual(read_json(out / "result.json")["status"], "error")
            self.assertEqual({p.name for p in out.iterdir()}, {"result.json", "report.md", "comparisons.tsv", "expression_evidence.tsv"})

    def test_cli_utf8_target_file_and_paths_with_spaces(self):
        with tempfile.TemporaryDirectory(prefix="omics test ") as temp:
            targets = Path(temp) / "targets.txt"
            targets.write_text("IL17A\nGCLC\n", encoding="utf-8-sig")
            out = Path(temp) / "output"
            p = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "query", "--disease", "psoriasis",
                                "--targets-file", str(targets), "--output-dir", str(out)], capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(len(read_json(out / "result.json")["data"]["validation"]), 2)


if __name__ == "__main__":
    unittest.main()
