"""Probe ambiguity, contrast orientation and independent checks against source data."""
from pathlib import Path
import shutil
import tempfile
import unittest

from omics_baseline.replication_atlas import (
    ANALYTICS, _groups, _normalize_measurements, build_replication_catalog,
)
from omics_baseline.storage import ROOT, digest, read_json, read_tsv


def measurement(gene, probe, fc="1.3", p="0.002"):
    return {"Gene ID": gene, "Gene Name": gene, "Design Element": probe,
            "g3_g1.log2foldchange": fc, "g3_g1.p-value": p}


class ReplicationAdapterBoundaryTests(unittest.TestCase):
    def test_does_not_choose_largest_effect_or_smallest_p_probe(self):
        normalized, excluded = _normalize_measurements([
            measurement("A", "probe1", "1", "0.8"),
            measurement("A", "probe2", "9", "1e-40"),
            measurement("B", "probe3", "-0.7", "NA"),
        ])
        self.assertEqual([r["gene_id"] for r in normalized], ["B"])
        self.assertEqual(normalized[0]["adjusted_p"], "NA")
        self.assertEqual(excluded[0]["probe_ids"], ["probe1", "probe2"])
        self.assertEqual(excluded[0]["source_rows"], [2, 3])

    def test_shared_probe_excludes_all_affected_genes(self):
        normalized, excluded = _normalize_measurements([
            measurement("A", "same_probe"), measurement("B", "same_probe"),
            measurement("C", "unique_probe"),
        ])
        self.assertEqual([r["gene_id"] for r in normalized], ["C"])
        self.assertEqual({r["gene_id"] for r in excluded}, {"A", "B"})
        self.assertTrue(all("probe_maps_to_multiple_genes" in r["reason"] for r in excluded))

    def test_case_control_orientation_cannot_be_silently_reversed(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in ["E-GEOD-14905-configuration.xml", "E-GEOD-14905.sdrf.txt"]:
                shutil.copy2(ROOT / "data" / "raw" / name, target / name)
            path = target / "E-GEOD-14905-configuration.xml"
            text = path.read_text(encoding="utf-8")
            text = text.replace("<reference_assay_group>g3</reference_assay_group>",
                                "<reference_assay_group>g1</reference_assay_group>")
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "orientation"):
                _groups(target)

    def test_rebuild_preserves_baseline_and_rejects_corrupt_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "data"
            shutil.copytree(ROOT / "data", data)
            old_catalog = digest(data / "catalog.json")
            old_manifest = digest(data / "raw" / "manifest.json")
            result = build_replication_catalog(data)
            self.assertEqual(len(result["comparisons"]), 2)
            self.assertEqual(digest(data / "catalog.json"), old_catalog)
            self.assertEqual(digest(data / "raw" / "manifest.json"), old_manifest)
            with (data / "raw" / ANALYTICS).open("ab") as handle:
                handle.write(b"corrupt")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                build_replication_catalog(data)


class ReplicationSourceAuditTests(unittest.TestCase):
    def test_every_retained_value_and_probe_match_its_original_source_line(self):
        original = read_tsv(ROOT / "data" / "raw" / ANALYTICS)
        retained = read_tsv(ROOT / "data" / "E-GEOD-14905_g3_g1.tsv")
        self.assertEqual(len(retained), 21014)
        self.assertEqual(len({r["gene_id"] for r in retained}), len(retained))
        for row in retained:
            source = original[int(row["source_row"]) - 2]
            self.assertEqual(row["gene_id"], source["Gene ID"])
            self.assertEqual(row["gene_symbol"], source["Gene Name"])
            self.assertEqual(row["design_element"], source["Design Element"])
            self.assertEqual(row["log2fc"], source["g3_g1.log2foldchange"])
            self.assertEqual(row["adjusted_p"], source["g3_g1.p-value"])

    def test_excluded_genes_remain_auditable_and_are_not_in_retained_results(self):
        data = ROOT / "data"
        retained = {r["gene_id"] for r in read_tsv(data / "E-GEOD-14905_g3_g1.tsv")}
        excluded = read_json(data / "E-GEOD-14905_g3_g1_excluded_measurements.json")
        self.assertEqual(len(excluded), 20)
        self.assertEqual(sum(len(r["source_rows"]) for r in excluded), 41)
        self.assertFalse(retained & {r["gene_id"] for r in excluded})
        self.assertIn("ITGB1", {r["gene_symbol"] for r in excluded})

    def test_disease_and_healthy_samples_and_known_direction_conflict(self):
        catalog = read_json(ROOT / "data" / "catalog_replication.json")
        study = catalog["comparisons"][1]
        self.assertEqual((study["disease_n"], study["control_n"]), (33, 21))
        self.assertEqual(study["assay"], "bulk_microarray")
        self.assertIsNone(study["disease_runs"])
        rows = {r["gene_symbol"]: r for r in read_tsv(ROOT / "data" / study["results_file"])}
        self.assertEqual(rows["KRT16"]["log2fc"], "3.9")
        self.assertEqual(rows["IL6"]["log2fc"], "-1.3")
        self.assertLess(float(rows["IL6"]["adjusted_p"]), 0.05)
        self.assertEqual(rows["FLG"]["log2fc"], "0.4")
        self.assertGreater(float(rows["FLG"]["adjusted_p"]), 0.05)


if __name__ == "__main__":
    unittest.main()
