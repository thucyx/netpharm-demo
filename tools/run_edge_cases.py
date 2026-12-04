"""Run the Skill on the course's required edge cases and record what it returned.

Every case is a real command-line call of `.agents/skills/omics-validation/scripts/run.py` into
`outputs/edge-cases/<case>/`; `outputs/edge-cases/summary.json` lists command, exit code, status and summary.

    python -X utf8 tools/run_edge_cases.py
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / ".agents/skills/omics-validation/scripts/run.py"
OUT = ROOT / "outputs/edge-cases"
EXAMPLES = ROOT / ".agents/skills/omics-validation/examples"

# (case id, 课程要求中的情形, 说明, 参数)
CASES = [
    ("01_course_example", "无适用数据", "课程示例：演示病 / gingiva / GeneA GeneB GeneX",
     ["query", "--input", EXAMPLES / "00_course_example.json"]),
    ("02_tissue_not_covered", "无适用数据", "疾病已覆盖，但组织（牙龈）没有数据；不能改查皮肤",
     ["query", "--disease", "银屑病", "--tissue", "gingiva", "--targets", "IL6", "FLG"]),
    ("03_multiple_candidates", "多候选比较", "只列研究不查基因：两项研究都符合条件，交给用户选择",
     ["studies", "--disease", "银屑病", "--tissue", "皮肤"]),
    ("04_user_selected", "多候选比较", "用户选定其中一项（微阵列研究）后再查询",
     ["query", "--mode", "consistency", "--disease", "银屑病", "--comparison-ids", "E-GEOD-14905:g3_g1",
      "--targets", "IL17A", "IL6"]),
    ("05_missing_genes", "缺失基因 / 缺统计", "别名、Ensembl 版本后缀、重复输入、未知基因、缺校正 P",
     ["query", "--input", EXAMPLES / "03_mapping_and_missing.json"]),
    ("06_ambiguous_probe", "缺统计（多测量歧义）", "ITGB1 在微阵列中对应多个探针，不挑选",
     ["query", "--mode", "consistency", "--disease", "psoriasis", "--tissue", "skin", "--targets", "ITGB1", "IL17A"]),
    ("07_disease_by_id", "疾病标准 ID", "用 EFO ID 而不是名称查询",
     ["query", "--disease", "EFO:0000676", "--targets", "IL17A", "TNF"]),
    ("08_invalid_input", "错误输入", "空的靶点列表：返回 error 而不是猜测",
     ["query", "--input", "{tmp}/empty_targets.json"]),
    ("09_wrong_option", "错误输入", "baseline 模式误用 --comparison-ids：给出明确错误",
     ["query", "--disease", "银屑病", "--comparison-ids", "E-GEOD-54456:g2_g1", "--targets", "IL17A"]),
]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    tmp = OUT / "_inputs"
    tmp.mkdir()
    (tmp / "empty_targets.json").write_text(json.dumps({"disease": "银屑病", "targets": []}, ensure_ascii=False), encoding="utf-8")
    records = []
    for case, category, note, args in CASES:
        args = [str(a).replace("{tmp}", tmp.as_posix()) for a in args]
        out = OUT / case
        command = [sys.executable, "-X", "utf8", str(ENTRY), *args, "--output-dir", str(out)]
        process = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8",
                                 env=dict(os.environ, PYTHONUTF8="1"))
        result = json.loads((out / "result.json").read_text(encoding="utf-8")) if (out / "result.json").is_file() else {}
        data = result.get("data", {})
        records.append({
            "case": case, "category": category, "note": note,
            "command": "python -X utf8 .agents/skills/omics-validation/scripts/run.py " + " ".join(
                a.replace(ROOT.as_posix() + "/", "").replace(str(ROOT) + os.sep, "") for a in args),
            "exit_code": process.returncode, "status": result.get("status"), "summary": result.get("summary"),
            "candidates": len(data.get("candidates", []) or []),
            "rows": len(data.get("validation", []) or []),
            "row_status": [{"input": r["input_target"], "comparison": r["comparison_id"], "status": r["status"]}
                           for r in data.get("validation", [])],
            "first_warning": (result.get("warnings") or [None])[0],
        })
        print(f"{case}: exit={process.returncode} status={result.get('status')}")
    (OUT / "summary.json").write_text(json.dumps({"cases": records}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
