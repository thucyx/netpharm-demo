"""Offline reproduction with archived evidence preserved.

python -X utf8 reproduce.py [--report] [--original-baseline PATH]

Tests and query reruns take place in a temporary project copy under work/. Only
derived analysis, showcase, figures, optional paper, and latest verification logs
are published back. Model conversations and original-program archives are not
overwritten. No model call, network download or package installation is performed.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
OMICS = ROOT / ".agents/skills/omics-validation"
VIS = ROOT / ".agents/skills/omics-visualization"
OUT = ROOT / "outputs"
VERIFY = OUT / "verification/latest"


def isolated(args):
    scratch = ROOT / "work"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="复现验证 ", dir=scratch) as tmp:
        clone = Path(tmp) / "netpharm-demo"
        shutil.copytree(ROOT, clone, ignore=shutil.ignore_patterns("work", "__pycache__", "*.pyc", ".git"))
        token = uuid.uuid4().hex
        (clone / ".reproduction-workspace").write_text(token, encoding="ascii")
        command = [sys.executable, "-B", "-X", "utf8", str(clone / "reproduce.py"), "--in-place"]
        if args.report:
            command.append("--report")
        if args.original_baseline:
            command += ["--original-baseline", str(args.original_baseline.resolve())]
        completed = subprocess.run(command, cwd=clone, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NETPHARM_REPRO_TOKEN=token))
        logs = clone / "outputs/verification/latest"
        if logs.is_dir():
            shutil.copytree(logs, VERIFY, dirs_exist_ok=True)
        # Preserve new A/B audit evidence even when that rerun reports a failure.
        rechecks = clone / "outputs/original_baseline_rechecks"
        if args.original_baseline and rechecks.exists():
            shutil.copytree(rechecks, OUT / "original_baseline_rechecks", dirs_exist_ok=True)
        if completed.returncode:
            print("复现失败；原始证据和正式派生产物未覆盖。诊断见 outputs/verification/latest/。")
            return completed.returncode
        for name in ("analysis", "showcase", "visualization-example"):
            shutil.copytree(clone / "outputs" / name, OUT / name, dirs_exist_ok=True)
        if args.report:
            shutil.copy2(clone / "report/report.pdf", ROOT / "report/report.pdf")
            shutil.copytree(clone / "report/generated", ROOT / "report/generated", dirs_exist_ok=True)
            shutil.copy2(clone / "report/figures/treatment-followup.pdf", ROOT / "report/figures/treatment-followup.pdf")
    print("已更新原项目的派生展示与验证记录，历史查询和模型归档保持不变。")
    return 0


def reproduce(args):
    sys.path.insert(0, str(ROOT / "tools"))
    from evidence_summary import normalize_display
    VERIFY.mkdir(parents=True, exist_ok=True)
    steps, started = [], datetime.now(timezone.utc).isoformat()

    def run(name, script_args, cwd=ROOT):
        start = time.monotonic()
        process = subprocess.run([sys.executable, "-B", "-X", "utf8", *map(str, script_args)], cwd=cwd,
                                 env=dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"),
                                 text=True, encoding="utf-8", errors="replace",
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = normalize_display("\n".join(line for line in process.stdout.splitlines()
                                 if "findfont" not in line and "MERG NOT subset" not in line))
        (VERIFY / f"{name}.log").write_text(log + "\n", encoding="utf-8")
        counts = re.findall(r"Ran (\d+) tests?", log)
        steps.append(dict(step=name, status="passed" if process.returncode == 0 else "failed",
                          seconds=round(time.monotonic()-start, 2),
                          test_count=int(counts[-1]) if counts else None, log=f"{name}.log"))
        print(f"{name}: {steps[-1]['status']} ({steps[-1]['seconds']} s)", flush=True)
        if process.returncode:
            print(log[-3000:])
            raise RuntimeError(f"{name} failed; see outputs/verification/latest/{name}.log")

    def record(status, error=None):
        result = dict(status=status, started_at=started, finished_at=datetime.now(timezone.utc).isoformat(),
                      python=platform.python_version(), network_required=False, archive_preserved=True,
                      model_calls=0, steps=list(steps),
                      tests_passed=sum(s["test_count"] or 0 for s in steps if s["status"] == "passed"), error=error)
        (VERIFY / "reproduction.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        return result

    try:
        run("build_baseline_catalog", [OMICS / "scripts/run.py", "build"])
        run("build_replication_catalog", [OMICS / "scripts/run.py", "build", "--study-set", "replication"])
        run("skill_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"], OMICS)
        run("evidence_tests", ["-m", "unittest", "discover", "-s", "tools/tests", "-v"])
        run("paired_evaluation", [ROOT / "evaluate.py", "--output-dir", OUT])
        run("edge_cases", [ROOT / "tools/run_edge_cases.py"])
        run("treatment_verification", [ROOT / "tools/verify_treatment.py", "--output", VERIFY / "treatment.json"])
        if args.original_baseline:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            run("original_baseline_recheck", [ROOT / "tools/evaluate_original_baseline.py", args.original_baseline,
                                             "--output-dir", OUT / "original_baseline_rechecks" / stamp])
        run("visualization_example", [VIS / "scripts/run.py", "--input", OUT / "consistency/01_inflammation",
                                      "--output-dir", OUT / "visualization-example"])
        record("running")
        run("analysis_and_figures", [ROOT / "tools/build_analysis.py"])
        run("treatment_summary", [ROOT / "tools/evidence_summary.py", "--output", OUT / "analysis/treatment_evidence.json"])
        run("showcase", [ROOT / "tools/build_showcase.py"])
        if args.report:
            run("report", [ROOT / "report/build_report.py"])
        result = record("success")
        run("showcase_refresh", [ROOT / "tools/build_showcase.py"])
    except (OSError, RuntimeError) as exc:
        record("error", normalize_display(str(exc)))
        return 1
    print(f"离线复现完成：{result['tests_passed']} 个测试通过；没有重新调用模型。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="同时重新编译 LaTeX 论文 PDF")
    parser.add_argument("--original-baseline", type=Path, help="可选：原始源码目录，重跑 A/B 到新记录目录")
    parser.add_argument("--in-place", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.in_place:
        marker = ROOT / ".reproduction-workspace"
        expected = os.environ.get("NETPHARM_REPRO_TOKEN")
        if not expected or not marker.is_file() or marker.read_text(encoding="ascii") != expected:
            parser.error("--in-place 仅限复现脚本创建的临时验证副本；请直接运行 reproduce.py。")
    if args.original_baseline and not (args.original_baseline / "run.py").is_file():
        parser.error("原始 baseline 目录须含 run.py；不提供此参数可核查随包归档。")
    return reproduce(args) if args.in_place else isolated(args)


if __name__ == "__main__":
    raise SystemExit(main())
