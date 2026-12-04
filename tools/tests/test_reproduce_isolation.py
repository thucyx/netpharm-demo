"""Protect original evidence both on successful rebuilds and failed A/B reruns."""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("reproduction", ROOT / "reproduce.py")
reproduction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduction)


class ReproductionIsolationTests(unittest.TestCase):
    def test_internal_mode_is_rejected_in_the_original_project(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "reproduce.py"), "--in-place"],
                             cwd=ROOT, capture_output=True,
                             env={k: v for k, v in os.environ.items() if k != "NETPHARM_REPRO_TOKEN"})
        self.assertNotEqual(run.returncode, 0)

    def test_failed_external_rerun_keeps_audit_and_preserves_archive(self):
        with tempfile.TemporaryDirectory(prefix="复现保护 ") as tmp:
            root = Path(tmp)
            old = root / "outputs/original_baseline/audit.json"
            old.parent.mkdir(parents=True)
            old.write_text("unchanged evidence", encoding="utf-8")
            (root / "reproduce.py").write_text("# fixture", encoding="utf-8")

            def fail(command, cwd, env):
                clone = Path(cwd)
                self.assertEqual((clone / ".reproduction-workspace").read_text(), env["NETPHARM_REPRO_TOKEN"])
                failed = clone / "outputs/original_baseline_rechecks/new/audit.json"
                failed.parent.mkdir(parents=True)
                failed.write_text('{"status":"error"}', encoding="utf-8")
                logs = clone / "outputs/verification/latest"
                logs.mkdir(parents=True)
                (logs / "reproduction.json").write_text('{"status":"error"}', encoding="utf-8")
                (clone / "outputs/original_baseline/audit.json").write_text("scratch-only change", encoding="utf-8")
                return SimpleNamespace(returncode=1)

            args = SimpleNamespace(report=False, original_baseline=root / "external")
            with patch.multiple(reproduction, ROOT=root, OUT=root / "outputs", VERIFY=root / "outputs/verification/latest"), patch.object(reproduction.subprocess, "run", fail):
                self.assertEqual(reproduction.isolated(args), 1)
            self.assertEqual(old.read_text(encoding="utf-8"), "unchanged evidence")
            self.assertEqual((root / "outputs/original_baseline_rechecks/new/audit.json").read_text(), '{"status":"error"}')
            self.assertEqual(list((root / "work").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
