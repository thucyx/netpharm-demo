"""Evaluate the unchanged first baseline on its own catalog and the added GEO studies."""
import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".agents/skills/omics-validation/data/trend"
OUT = ROOT / "outputs/original_baseline"
TARGETS = ["IL17A", "IL6", "CACNG3", "GeneX"]
TASKS = [
    ("ra", "类风湿关节炎", "滑膜", "GSE24742", "followup"),
    ("cd_colon", "克罗恩病", "结肠", "GSE16879", "followup"),
    ("cd_ileum", "克罗恩病", "回肠", "GSE16879", "followup"),
    ("uc", "溃疡性结肠炎", "结肠", "GSE16879", "followup"),
    ("ps_severity", "银屑病", "皮肤", "GSE78097", "severity"),
    ("ps_followup", "银屑病", "皮肤", "GSE11903", "followup"),
]


def source_hashes(original):
    """Hash baseline Python sources and all supplied data before and after use."""
    files = {p for p in original.rglob("*.py") if "__pycache__" not in p.parts}
    files.update(p for p in (original / "data").rglob("*") if p.is_file())
    return {p.relative_to(original).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)}


def preflight(original, output):
    required = [original / "run.py", original / "data/catalog.json"]
    if not original.is_dir() or not all(p.is_file() for p in required) or not list((original / "omics_baseline").glob("*.py")):
        raise ValueError("原版目录不完整：须包含 run.py、omics_baseline/*.py 和 data/catalog.json；本交付包不含最初原版源码。")
    if output.exists():
        raise ValueError("输出目录已经存在；为保护归档证据，请通过 --output-dir 指定一个尚不存在的新目录。")
    if output == original or original in output.parents:
        raise ValueError("输出目录不能位于原版源码目录内。")
    for protected in (ROOT / ".agents", ROOT / "report", ROOT / "tools"):
        if output == protected or protected in output.parents:
            raise ValueError("输出目录不能位于项目代码、数据或报告目录内。")
    for study in {task[3] for task in TASKS}:
        if not (DATA / (study + ".gz")).is_file():
            raise ValueError("缺少随包矩阵：" + study + ".gz")


def comparison_catalog():
    diseases = {name: {"id": name, "name": name} for _, name, *_ in TASKS}
    comparisons = []
    for key, disease, tissue, study, mode in TASKS:
        matrix = DATA / (study + ".gz")
        with gzip.open(matrix, "rt", encoding="latin1") as handle:
            platform_line = next(line for line in handle if line.startswith("!Sample_platform_id"))
        platforms = set(next(csv.reader([platform_line], delimiter="\t"))[1:])
        if platforms not in ({"GPL570"}, {"GPL571"}):
            raise ValueError("不支持的矩阵平台：" + study)
        base = dict(dataset_id=study, disease_id=disease, species="Homo sapiens",
                    tissue="skin" if tissue == "皮肤" else tissue, assay="bulk_microarray",
                    matrix_file=matrix.relative_to(ROOT).as_posix(), platform=sorted(platforms),
                    matrix_sha256=hashlib.sha256(matrix.read_bytes()).hexdigest())
        comparisons.append(dict(base, id=key, contrast=mode))
        if study in {"GSE16879", "GSE78097"}:
            comparisons.append(dict(base, id=key + "_normal", contrast="disease_vs_control"))
    return dict(version="evaluation", path_base="project_root", diseases=list(diseases.values()), comparisons=comparisons)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="最初原版源码目录（外部输入，包含 run.py）")
    parser.add_argument("--output-dir", type=Path, default=OUT,
                        help="尚不存在的新输出目录；默认归档目录存在时会拒绝覆盖")
    args = parser.parse_args(argv)
    original, output = args.original.resolve(), args.output_dir.resolve()
    try:
        preflight(original, output)
        catalog_value = comparison_catalog()
        before = source_hashes(original)
    except (OSError, ValueError, StopIteration) as exc:
        parser.error(str(exc))
    output.mkdir(parents=True, exist_ok=False)
    catalog = output / "B_catalog.json"
    catalog.write_text(json.dumps(catalog_value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    records, error, completed = [], None, False
    try:
        for key, disease, tissue, study, mode in TASKS:
            for arm in ("A", "B"):
                dest = output / arm / key
                command = [sys.executable, "-B", "-X", "utf8", str(original / "run.py"), "query",
                           "--disease", disease, "--tissue", tissue, "--targets", *TARGETS,
                           "--output-dir", str(dest)]
                if arm == "B":
                    command.extend(["--catalog", str(catalog)])
                subprocess.run(command, cwd=original, check=True, stdout=subprocess.DEVNULL)
                result = json.loads((dest / "result.json").read_text(encoding="utf-8"))
                rows = result["data"]["validation"]
                records.append(dict(arm=arm, task=key, status=result["status"], summary=result["summary"], rows=len(rows)))
                if arm == "B" or not key.startswith("ps_"):
                    if result["status"] != "skipped" or rows:
                        raise ValueError("原版返回与归档协议不符：" + arm + "/" + key)
                elif len(rows) != 4 or next(r for r in rows if r["input_target"] == "IL6")["log2fc"] != 2.6:
                    raise ValueError("原版银屑病阳性对照与归档协议不符：" + key)
            dest = output / "new" / (key + ".json")
            subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "run.py"), "trend", "--mode", mode,
                            "--disease", disease, "--tissue", tissue, "--targets", *TARGETS, "--output", str(dest)],
                           cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            result = json.loads(dest.read_text(encoding="utf-8"))
            cohort = result["cohorts"][0] if "cohorts" in result else result
            if cohort["study"] != study or not cohort["results"]["IL6"]:
                raise ValueError("新版未返回预期研究与 IL6 证据：" + key)
        completed = True
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError) as exc:
        error = type(exc).__name__ + (": " + str(exc) if isinstance(exc, (ValueError, KeyError)) else ": 本轮未完成，详见终端输出。")
    finally:
        if not completed and not error:
            error = "评测被中断或未完成，不能作为完整重跑结果。"
        after = source_hashes(original)
        unchanged = before == after
        if not unchanged:
            error = "原版源码或数据的运行前后哈希不一致；本轮不能标为未修改原版。"
        audit = dict(protocol="original-baseline-ab.v2", original_source="<original>",
                     original_sha256=before, original_sha256_after=after, original_unchanged=unchanged,
                     status="error" if error else "success", error=error, results=records)
        (output / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if error:
        print(error, file=sys.stderr)
        return 1
    print([(r["arm"], r["task"], r["status"], r["rows"]) for r in records])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
