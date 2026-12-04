"""Portable provenance and non-destructive original-baseline preflight."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from omics_baseline.provenance import PROJECT_ROOT, portable_argv, portable_path
from omics_baseline.storage import ROOT

spec = importlib.util.spec_from_file_location("baseline_evaluation", PROJECT_ROOT / "tools/evaluate_original_baseline.py")
baseline_evaluation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline_evaluation)


class PortableOutputTests(unittest.TestCase):
    def test_real_query_keeps_question_and_portable_metadata(self):
        question = "在银屑病皮肤中查 IL6，问题中的 D:/reference 是用户原话。"
        with tempfile.TemporaryDirectory(prefix="表达 evidence ") as temporary:
            output = Path(temporary) / "result"
            completed = subprocess.run([
                sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/run.py"), "ask", "query",
                "--question", question, "--disease", "银屑病", "--tissue", "皮肤",
                "--targets", "IL6", "--output-dir", str(output),
            ], cwd=temporary, capture_output=True, encoding="utf-8")
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads((output / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(result["request_context"]["question"], question)
            execution = result["execution"]
            self.assertEqual(execution["entrypoint"], ".agents/skills/omics-validation/scripts/run.py")
            self.assertEqual(execution["working_directory"], "<working-directory>")
            self.assertEqual(execution["argv"][0], "python")
            self.assertEqual(execution["argv"][-1], "<output-dir>")
            self.assertEqual(execution["path_base"], "project_root")
            self.assertNotIn(str(PROJECT_ROOT), json.dumps(execution))
            self.assertEqual(len(execution["entrypoint_sha256"]), 64)

    def test_named_external_input_and_relative_project_files(self):
        self.assertEqual(portable_path(PROJECT_ROOT), ".")
        self.assertEqual(portable_path(ROOT / "SKILL.md"), ".agents/skills/omics-validation/SKILL.md")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "input.json"
            argv = portable_argv([sys.executable, ROOT / "scripts/run.py", "--input=" + str(path)])
            self.assertEqual(argv[-1], "--input=<input>/input.json")

    def test_missing_original_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            completed = subprocess.run([
                sys.executable, "-B", "-X", "utf8", str(PROJECT_ROOT / "tools/evaluate_original_baseline.py"),
                str(folder / "missing"), "--output-dir", str(folder / "new"),
            ], capture_output=True, encoding="utf-8")
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("原版目录不完整", completed.stderr)
            self.assertFalse((folder / "new").exists())

    def test_existing_evidence_is_protected_and_all_data_is_hashed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, output = root / "original", root / "evidence"
            (original / "omics_baseline").mkdir(parents=True)
            (original / "data").mkdir()
            (original / "run.py").write_text("# fixture", encoding="utf-8")
            (original / "omics_baseline/cli.py").write_text("# fixture", encoding="utf-8")
            (original / "data/catalog.json").write_text("{}", encoding="utf-8")
            (original / "data/expression.tsv").write_text("initial", encoding="utf-8")
            output.mkdir()
            evidence = output / "result.json"
            evidence.write_text('{"original":true}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "已经存在"):
                baseline_evaluation.preflight(original, output)
            self.assertEqual(evidence.read_text(encoding="utf-8"), '{"original":true}')
            before = baseline_evaluation.source_hashes(original)
            (original / "data/expression.tsv").write_text("changed", encoding="utf-8")
            after = baseline_evaluation.source_hashes(original)
            self.assertNotEqual(before, after)
            self.assertIn("data/expression.tsv", before)
            self.assertTrue(all("\\" not in path for path in before))


if __name__ == "__main__":
    unittest.main()
