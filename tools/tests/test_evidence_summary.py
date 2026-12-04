import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from evidence_summary import load_extension, normalize_display


class SharedEvidenceTests(unittest.TestCase):
    def test_archive_and_audit_agree_for_all_six_tasks(self):
        evidence = load_extension(ROOT)
        self.assertEqual(len(evidence["tasks"]), 6)
        for task in evidence["tasks"]:
            self.assertEqual(task["arms"]["B"]["status"], "skipped")
            self.assertEqual(task["arms"]["B"]["rows"], 0)
            if task["id"].startswith("ps_"):
                self.assertEqual(task["arms"]["A"]["il6_log2fc"], 2.6)
            else:
                self.assertEqual(task["arms"]["A"]["rows"], 0)
        self.assertEqual(len(evidence["source_hashes"]), 56)

    def test_modified_audit_is_rejected(self):
        original = Path.read_bytes
        def changed(path):
            data = original(path)
            if path == ROOT / "outputs/original_baseline/audit.json":
                obj = json.loads(data)
                obj["results"][0]["rows"] = 1
                return json.dumps(obj).encode()
            return data
        with patch.object(Path, "read_bytes", changed):
            with self.assertRaisesRegex(ValueError, "audit and actual result disagree"):
                load_extension(ROOT)

    def test_display_path_conversion_preserves_urls_and_numbers(self):
        source = {'command': 'cd "E:/old/netpharm-demo" && python run.py',
                  'path': r'E:\old\netpharm-demo\outputs\a.json',
                  'python': r'D:\miniconda\python.exe',
                  'url': 'https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE24742',
                  'value': -35.329}
        result = normalize_display(source)
        self.assertEqual(result['url'], source['url'])
        self.assertEqual(result['value'], source['value'])
        self.assertEqual(result['python'], 'python')
        self.assertEqual(result['command'], 'cd "." && python run.py')
        self.assertNotIn('E:', json.dumps(result))
        self.assertEqual(source['path'], r'E:\old\netpharm-demo\outputs\a.json')
        self.assertEqual(result['path'], './outputs/a.json')
        self.assertEqual(normalize_display(r'"C:\Program Files\Python\python.exe" run.py'), '"python" run.py')


if __name__ == '__main__':
    unittest.main()
