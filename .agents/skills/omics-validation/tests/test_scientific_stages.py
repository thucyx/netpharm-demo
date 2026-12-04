"""Scientific stage contracts with real cached data and deliberate tampering."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import science_tools as science

class ScientificStageContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.query = {'disease':'银屑病','tissue':'皮肤','include_cross_platform':True,'select_all_comparable':True}
        cls.selected = science.study_selection(cls.query, science.ROOT/'data/catalog_replication.json')
        cls.mapped = science.gene_normalization({'targets':['IL6','FLG','ITGB1','CACNG3','GeneX']}, cls.selected)
        cls.expression = science.expression_query(cls.selected, cls.mapped)

    def test_multiple_studies_require_explicit_selection(self):
        result = science.study_selection(dict(self.query, select_all_comparable=False), science.ROOT/'data/catalog_replication.json')
        self.assertEqual(result['status'],'partial')
        self.assertEqual(len(result['data']['candidates']),2)
        self.assertEqual(result['data']['selected_comparisons'],[])

    def test_unsupported_tissue_never_relaxes_selection(self):
        result = science.study_selection(dict(self.query,tissue='牙龈'),science.ROOT/'data/catalog_replication.json')
        self.assertEqual(result['status'],'skipped')
        self.assertEqual(result['data']['candidates'],[])

    def test_normalization_preserves_duplicates_version_and_missing(self):
        result = science.gene_normalization({'targets':['IL17A','il17a','ENSG00000112115.1','GeneX']},self.selected)
        rows=result['data']['mapping']
        self.assertEqual([r['input_target'] for r in rows],['IL17A','il17a','ENSG00000112115.1','GeneX'])
        self.assertEqual([r['gene_id'] for r in rows[:3]],['ENSG00000112115']*3)
        self.assertEqual([r['duplicate_of'] for r in rows[:3]],[None,0,0])
        self.assertEqual(rows[3]['mapping_status'],'unmapped')

    def test_replication_separates_significant_conflict_from_nonsignificant_opposite(self):
        result=science.replication_check(self.expression)
        rows={r['input_target']:r for r in result['data']['consistency']}
        self.assertTrue(rows['IL6']['significant_direction_conflict'])
        self.assertFalse(rows['FLG']['significant_direction_conflict'])
        self.assertFalse(rows['FLG']['replicated_significance'])

    def test_duplicate_study_cannot_inflate_replication(self):
        altered=copy.deepcopy(self.expression)
        altered['data']['candidates'][1]['independent_study_id']=altered['data']['candidates'][0]['independent_study_id']
        with self.assertRaisesRegex(ValueError,'同一研究'):
            science.replication_check(altered)

    def test_raw_source_audit_detects_changed_effect(self):
        original=science.evidence_audit(self.expression)
        self.assertTrue(original['data']['all_passed'])
        altered=copy.deepcopy(self.expression)
        altered['data']['validation'][0]['log2fc']=999
        result=science.evidence_audit(altered)
        self.assertEqual(result['status'],'error')
        self.assertFalse(result['data']['all_passed'])

if __name__=='__main__': unittest.main()
