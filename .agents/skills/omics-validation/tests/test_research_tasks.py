import copy
import unittest
from research_workflow import retrieve, analyze

class ResearchTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=retrieve(dict(disease='银屑病',tissue='皮肤',targets=['IL17A','IL6','FLG'],include_cross_platform=True,select_all_comparable=True))
    def test_analysis_denominator_and_conflict_strength(self):
        metrics=analyze(self.source)['data']['analysis_metrics']
        self.assertEqual(metrics['direction_concordance_fraction'],'1/3')
        self.assertEqual(metrics['replicated_significant_genes'],1)
        self.assertEqual(metrics['significant_direction_conflict_genes'],1)
    def test_multiple_candidates_require_selection(self):
        result=retrieve(dict(disease='银屑病',targets=['IL6'],include_cross_platform=True))
        self.assertEqual(result['status'],'partial')
        self.assertEqual(len(result['data']['candidates']),2)
        self.assertEqual(analyze(result)['status'],'skipped')
    def test_metadata_search_does_not_require_placeholder_gene(self):
        result=retrieve(dict(disease='银屑病',tissue='皮肤',include_cross_platform=True))
        self.assertEqual(result['status'],'partial')
        self.assertEqual(result['data']['mode'],'metadata_only')
        self.assertEqual(len(result['data']['candidates']),2)
        self.assertEqual(result['data']['selected_comparisons'],[])
    def test_unsupported_tissue_stays_unsupported(self):
        result=retrieve(dict(disease='银屑病',tissue='gingiva',targets=['IL6']))
        self.assertEqual(result['status'],'skipped')
        self.assertEqual(result['data']['validation'],[])
    def test_analysis_rejects_modified_source_value(self):
        source=copy.deepcopy(self.source);source['data']['validation'][0]['log2fc']=999
        with self.assertRaisesRegex(ValueError,'审计'):analyze(source)
