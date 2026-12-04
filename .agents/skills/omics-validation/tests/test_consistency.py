"""Synthetic reference answers for cross-study rules; none of these rows are biological evidence."""
from pathlib import Path
import tempfile
import unittest

from omics_baseline.consistency import analyze as consistency
from omics_baseline.query import analyze as baseline
from omics_baseline.storage import digest, write_json, write_tsv


def gene(number):
    return f"ENSG{number:011d}"


def row(number, symbol, effect, adjusted_p):
    return {"gene_id": gene(number), "gene_symbol": symbol, "log2fc": effect,
            "adjusted_p": adjusted_p, "source_row": number + 1, "design_element": f"probe_{number}"}


class ConsistencyReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="synthetic consistency ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalog = {
            "version": "synthetic-review-only",
            "diseases": [{"id": "TEST:1", "name": "test", "aliases": []}],
            "comparisons": [self.comparison("C1", "STUDY_A", "bulk_rna_seq"),
                            self.comparison("C2", "STUDY_B", "bulk_microarray")],
        }
        self.rows = {
            "C1": [row(1, "SAME", "2", "0.01"), row(2, "OPPOSITE", "3", "0.02"),
                   row(3, "ZERO", "0", "0.001"), row(4, "NO_P", "2", "NA"),
                   row(5, "NO_EFFECT", "NA", "0.001"), row(6, "BOUNDARY", "1", "0.05"),
                   row(7, "CONFLICT_ID", "1", "0.01"), row(9, "ONE_ONLY", "1", "0.01")],
            "C2": [row(1, "SAME", "1", "0.02"), row(2, "OPPOSITE", "-1", "0.01"),
                   row(3, "ZERO", "2", "0.01"), row(4, "NO_P", "3", "0.01"),
                   row(5, "NO_EFFECT", "1", "0.02"), row(6, "BOUNDARY", "2", "0.01"),
                   row(8, "CONFLICT_ID", "2", "0.01")],
        }
        self.save()

    @staticmethod
    def comparison(identifier, study, assay):
        return {
            "id": identifier, "dataset_id": "SYNTHETIC_" + study, "disease_id": "TEST:1",
            "species": "Homo sapiens", "tissue": "skin", "assay": assay,
            "contrast": "disease_vs_control", "test_group": "disease", "reference_group": "control",
            "disease_n": 3, "control_n": 3, "disease_runs": 3, "control_runs": 3,
            "source": "Synthetic unit-test fixture", "source_url": "https://example.invalid/synthetic",
            "results_url": "https://example.invalid/synthetic/" + identifier,
            "source_version": "synthetic", "retrieved_at": "synthetic", "p_value_type": "adjusted",
            "log2fc_definition": "disease/control", "adjustment_method": "synthetic",
            "statistics_documentation": "https://example.invalid/methods",
            "results_file": identifier + ".tsv", "raw_file": identifier + ".tsv",
            "independent_study_id": study, "replication_eligible": True,
            "comparability_group": "human_skin_lesion_vs_healthy_synthetic",
        }

    def save(self):
        for comparison in self.catalog["comparisons"]:
            data = self.rows[comparison["id"]]
            path = self.root / comparison["results_file"]
            write_tsv(path, data, ["gene_id", "gene_symbol", "log2fc", "adjusted_p", "source_row", "design_element"])
            comparison.update(results_sha256=digest(path), raw_sha256=digest(path), gene_count=len(data))
        write_json(self.root / "catalog.json", self.catalog)

    def query(self, **changes):
        return consistency({"disease": "test", "targets": ["SAME"], **changes}, self.root / "catalog.json")

    def test_reference_matrix_keeps_direction_missingness_and_significance_distinct(self):
        # Predetermined answers: label, directional studies, significant nonzero studies, replication.
        expected = {
            "SAME": ("concordant_up", 2, 2, True),
            "OPPOSITE": ("discordant", 2, 2, False),
            "ZERO": ("single_study", 1, 1, False),
            "NO_P": ("concordant_up", 2, 1, False),
            "NO_EFFECT": ("single_study", 1, 1, False),
            "BOUNDARY": ("concordant_up", 2, 1, False),
            "ONE_ONLY": ("single_study", 1, 1, False),
            "ABSENT": ("insufficient", 0, 0, False),
        }
        result = self.query(targets=list(expected))
        self.assertEqual(result["status"], "partial")
        for actual in result["data"]["consistency"]:
            with self.subTest(target=actual["input_target"]):
                self.assertEqual((actual["classification"], actual["studies_with_direction"],
                                  actual["significant_studies"], actual["replicated_significance"]),
                                 expected[actual["input_target"]])
        summaries = {r["input_target"]: r for r in result["data"]["consistency"]}
        self.assertEqual(summaries["ZERO"]["zero_reported_studies"], 1)
        self.assertEqual(summaries["NO_P"]["studies_with_statistics"], 1)
        self.assertEqual(summaries["OPPOSITE"]["direction_agreement"], 0.5)
        self.assertIsNone(summaries["ONE_ONLY"]["direction_agreement"])

    def test_source_effects_and_p_values_remain_separate(self):
        summary = self.query()["data"]["consistency"][0]
        self.assertEqual([(r["log2fc"], r["adjusted_p"]) for r in summary["study_evidence"]],
                         [(2.0, 0.01), (1.0, 0.02)])
        self.assertEqual({r["assay"] for r in summary["study_evidence"]},
                         {"bulk_rna_seq", "bulk_microarray"})

    def test_repeated_input_does_not_inflate_gene_or_replication_counts(self):
        targets = ["SAME", gene(1) + ".7", "SAME"]
        data = self.query(targets=targets)["data"]
        self.assertEqual([r["input_target"] for r in data["consistency"]], targets)
        self.assertEqual(len(data["validation"]), 6)
        self.assertEqual(data["counts"]["unique_mapped_genes"], 1)
        self.assertEqual(data["counts"]["replicated_significant_unique_genes"], 1)
        self.assertEqual(data["counts"]["classification_counts"], {"concordant_up": 1})

    def test_same_study_cannot_be_counted_twice(self):
        self.catalog["comparisons"][1]["independent_study_id"] = "STUDY_A"
        self.save()
        with self.assertRaises(ValueError):
            self.query()

    def test_different_comparison_conditions_return_no_combined_evidence(self):
        self.catalog["comparisons"][1]["comparability_group"] = "lesion_vs_nonlesional_synthetic"
        self.save()
        result = self.query()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["data"]["consistency"], [])
        self.assertEqual(result["data"]["validation"], [])
        self.assertIsNone(result["data"]["selected"])

    def test_symbol_with_different_gene_ids_cannot_replicate(self):
        result = self.query(targets=["CONFLICT_ID"])
        summary = result["data"]["consistency"][0]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(summary["classification"], "mapping_conflict")
        self.assertIsNone(summary["gene_id"])
        self.assertIsNone(summary["direction_agreement"])
        self.assertFalse(summary["replicated_significance"])
        self.assertEqual({r["gene_id"] for r in summary["study_evidence"]}, {gene(7), gene(8)})

    def test_default_baseline_excludes_microarray(self):
        query = {"disease": "test", "targets": ["SAME"]}
        result = baseline(query, self.root / "catalog.json")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"]["selected"]["id"], "C1")
        requested = baseline(dict(query, comparison_id="C2"), self.root / "catalog.json")
        self.assertEqual(requested["status"], "skipped")
        self.assertEqual(requested["data"]["validation"], [])

    def test_single_selected_study_never_counts_as_replication(self):
        result = self.query(comparison_ids=["C2"])
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["data"]["counts"]["studies"], 1)
        summary = result["data"]["consistency"][0]
        self.assertEqual(summary["classification"], "single_study")
        self.assertFalse(summary["replicated_significance"])

    def test_third_observed_opposite_direction_blocks_replication(self):
        self.catalog["comparisons"].append(self.comparison("C3", "STUDY_C", "bulk_rna_seq"))
        self.rows["C3"] = [row(1, "SAME", "-0.5", "0.6")]
        self.save()
        summary = self.query()["data"]["consistency"][0]
        self.assertEqual(summary["significant_studies"], 2)
        self.assertEqual(summary["classification"], "discordant")
        self.assertEqual(summary["direction_agreement"], 2 / 3)
        self.assertFalse(summary["replicated_significance"])

    def test_ambiguous_microarray_measurements_are_not_cherry_picked(self):
        self.rows["C2"] = [r for r in self.rows["C2"] if r["gene_id"] != gene(1)]
        excluded_path = self.root / "excluded.json"
        write_json(excluded_path, [{"gene_id": gene(1), "gene_symbol": "SAME",
                                   "reason": "multiple_design_elements", "probe_ids": ["p1", "p2"],
                                   "source_rows": [10, 11]}])
        self.catalog["comparisons"][1].update(excluded_file=excluded_path.name,
                                               excluded_sha256=digest(excluded_path))
        self.save()
        result = self.query()
        summary = result["data"]["consistency"][0]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(summary["classification"], "single_study")
        self.assertFalse(summary["replicated_significance"])
        self.assertEqual(summary["study_evidence"][1]["status"], "ambiguous_measurement")
        self.assertIsNone(summary["study_evidence"][1]["log2fc"])

    def test_unregistered_independence_is_rejected(self):
        self.catalog["comparisons"][1].pop("independent_study_id")
        self.save()
        with self.assertRaises(ValueError):
            self.query()

    def test_invalid_selection_does_not_silently_expand_study_scope(self):
        for choices in [["C1", "C1"], ["UNKNOWN"], []]:
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                self.query(comparison_ids=choices)
        result = self.query(tissue="blood")
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["data"]["validation"], [])


if __name__ == "__main__":
    unittest.main()
