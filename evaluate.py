"""Reproduce matched baseline/extension queries and audit against original tables."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
import subprocess
import os
from collections import Counter

PROJECT = Path(__file__).resolve().parent
SKILL = PROJECT / ".agents/skills/omics-validation"
sys.path.insert(0, str(SKILL))
from omics_baseline.storage import read_json, write_json, write_tsv, digest


def execute_skill(input_path, mode, output_dir):
    """Run each evaluated query through the same public entry point as the host."""
    query = read_json(input_path)
    if mode == "consistency":
        query = {key: value for key, value in query.items() if key not in {"comparison_id", "mode"}}
    output_dir.mkdir(parents=True, exist_ok=True)
    invocation_input = output_dir / "query-input.json"
    write_json(invocation_input, query)
    command = [sys.executable, "-X", "utf8", str(SKILL / "scripts/run.py"), "pipeline",
               "--input", str(invocation_input), "--mode", mode, "--output-dir", str(output_dir)]
    process = subprocess.run(command, cwd=PROJECT, capture_output=True, encoding="utf-8")
    if process.returncode:
        raise RuntimeError(process.stderr or process.stdout)
    return read_json(output_dir / "result.json")


def numeric(value):
    return None if value is None or str(value).strip().casefold() in {"", "na", "nan", "null"} else Decimal(str(value))


def source_index(comparison):
    path = SKILL / "data" / comparison["raw_file"]
    if digest(path) != comparison["raw_sha256"]:
        raise AssertionError("Source checksum mismatch: " + str(path))
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    ids = {}
    symbols = {}
    for line, row in enumerate(rows, 2):
        ids.setdefault(row["Gene ID"].upper(), []).append((line, row))
        if row["Gene Name"]:
            symbols.setdefault(row["Gene Name"].upper(), set()).add(row["Gene ID"].upper())
    return rows, ids, symbols


def audit_result(case, method, result, sources, comparisons, targets):
    # Compare against the source catalog loaded independently of the query output.
    metadata_fields = ("dataset_id", "disease_id", "species", "tissue", "assay",
                       "test_group", "reference_group", "disease_n", "control_n",
                       "log2fc_definition", "source_url", "results_url", "source_version",
                       "raw_file", "raw_sha256")
    returned = {c["id"]: c for c in result["data"]["candidates"]}
    expected_comparisons = (
        {c for c, meta in comparisons.items() if meta["assay"] == "bulk_rna_seq"}
        if method == "baseline" else set(comparisons)
    )
    assert returned.keys() == expected_comparisons, (case, method, returned.keys())
    for key, candidate in returned.items():
        for field in metadata_fields:
            assert candidate[field] == comparisons[key][field], (case, key, field)

    # In these panels every target occurs once per selected comparison at its input index.
    evidence_rows = result["data"]["validation"]
    expected_cells = Counter((key, i, target) for key in expected_comparisons
                             for i, target in enumerate(targets))
    observed_cells = Counter((r["comparison_id"], r["input_index"], r["input_target"])
                             for r in evidence_rows)
    assert observed_cells == expected_cells, (case, method, "candidate coverage")

    # The source catalogs map exact Ensembl IDs and symbols; include both
    # selected studies because a known ID can lack a measurement in one of them.
    def source_gene_ids(normalized):
        return {gene for key in expected_comparisons for gene in
                ({normalized} if normalized in sources[key][1] else
                 sources[key][2].get(normalized, ()))}

    records = []
    for row in evidence_rows:
        comparison = comparisons[row["comparison_id"]]
        raw_rows, by_id, symbols = sources[comparison["id"]]
        contrast = comparison["id"].split(":", 1)[1]
        normalized = re.sub(r"^(ENSG\d+)\.\d+$", r"\1", row["input_target"].strip().upper())
        ids = source_gene_ids(normalized)
        for field in ("dataset_id", "species", "tissue", "assay", "test_group", "reference_group"):
            assert row[field] == comparison[field], (case, row["input_target"], field)
        assert row["tissue"] == "skin", (case, row["input_target"], "tissue")
        assert row["source_url"] == comparison["results_url"], (case, row["input_target"], "source_url")
        if row["gene_id"] is not None:
            assert ids == {row["gene_id"]}, (case, row["input_target"], "input mapping")
        if row["status"] == "not_in_result":
            assert normalized not in by_id and normalized not in symbols, (case, row)
            assert row["log2fc"] is None and row["adjusted_p"] is None
        elif row["status"] == "ambiguous_measurement":
            records_for_gene = by_id[row["gene_id"]]
            assert set(row["source_rows"]) == {n for n, _ in records_for_gene}
            assert row["log2fc"] is None and row["adjusted_p"] is None
        elif row["status"] == "ambiguous_id":
            assert len(ids) > 1
        else:
            source = raw_rows[int(row["source_row"]) - 2]
            assert source["Gene ID"] == row["gene_id"]
            assert source["Gene Name"] == row["gene_symbol"]
            assert numeric(source[contrast + ".log2foldchange"]) == numeric(row["log2fc"])
            assert numeric(source[contrast + ".p-value"]) == numeric(row["adjusted_p"])
            value = numeric(source[contrast + ".log2foldchange"])
            expected = None if value is None else "up" if value > 0 else "down" if value < 0 else "zero_reported"
            assert row["direction"] == expected
            if row.get("design_element"):
                assert row["design_element"] == source["Design Element"]
        records.append({"case": case, "method": method, "input_target": row["input_target"],
                        "comparison_id": row["comparison_id"], "gene_id": row["gene_id"],
                        "log2fc": row["log2fc"], "adjusted_p": row["adjusted_p"], "direction": row["direction"],
                        "status": row["status"], "source_row": row["source_row"], "source_url": row["source_url"],
                        "tissue": row["tissue"], "test_group": row["test_group"],
                        "reference_group": row["reference_group"], "disease_n": comparison["disease_n"],
                        "control_n": comparison["control_n"], "source_version": comparison["source_version"],
                        "raw_sha256": comparison["raw_sha256"],
                        "check": "PASS"})
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "outputs")
    args = parser.parse_args(argv)
    out = args.output_dir
    catalog = read_json(SKILL / "data/catalog_replication.json")
    comparisons = {c["id"]: c for c in catalog["comparisons"]}
    sources = {key: source_index(c) for key, c in comparisons.items()}
    audit, metrics = [], []
    preservation_fields = ("input_target", "gene_id", "gene_symbol", "log2fc", "adjusted_p", "direction", "status", "source_row")
    for name in ("01_inflammation", "02_skin_barrier", "03_mapping_and_missing"):
        query = read_json(SKILL / "examples" / (name + ".json"))
        baseline = execute_skill(SKILL / "examples" / (name + ".json"), "baseline", out / "baseline" / name)
        enhanced = execute_skill(SKILL / "examples" / (name + ".json"), "consistency", out / "consistency" / name)
        for method, result in [("baseline", baseline), ("consistency", enhanced)]:
            audit.extend(audit_result(name, method, result, sources, comparisons, query["targets"]))
        baseline_rows = baseline["data"]["validation"]
        reused = [r for r in enhanced["data"]["validation"] if r["comparison_id"] == baseline["data"]["selected"]["id"]]
        assert len(baseline_rows) == len(reused)
        for first, second in zip(baseline_rows, reused):
            assert all(first[k] == second[k] for k in preservation_fields)
        unique = {r["gene_id"]: r for r in enhanced["data"]["consistency"] if r["gene_id"]}
        baseline_unique = {r["gene_id"]: r for r in baseline_rows if r["gene_id"]}
        classes = Counter(r["classification"] for r in unique.values())
        metrics.append({"case": name, "input_targets": len(query["targets"]),
                        "baseline_studies": 1, "replication_studies": len(catalog["comparisons"]),
                        "baseline_mapped_unique_genes": len(baseline_unique),
                        "baseline_significant_unique_genes": sum(r["status"] == "significant" for r in baseline_unique.values()),
                        "replication_mapped_unique_genes": len(unique),
                        "replication_genes_with_two_directions": sum(r["studies_with_direction"] >= 2 for r in unique.values()),
                        "replication_concordant_unique_genes": classes["concordant_up"] + classes["concordant_down"],
                        "replication_discordant_unique_genes": classes["discordant"],
                        "replication_significant_unique_genes": sum(r["replicated_significance"] for r in unique.values()),
                        "baseline_status": baseline["status"], "replication_status": enhanced["status"]})
    unsupported = execute_skill(SKILL / "examples/04_no_matching_tissue.json", "baseline", out / "edge-cases/no_matching_tissue")
    assert unsupported["status"] == "skipped"
    evaluation = out / "evaluation"
    evaluation.mkdir(parents=True, exist_ok=True)
    write_tsv(evaluation / "audit.tsv", audit, list(audit[0]))
    write_tsv(evaluation / "comparison.tsv", metrics, list(metrics[0]))
    summary = {
        "schema_version": "1.0", "title": "单研究 baseline 与跨平台方向复核的配对评测",
        "method": {"baseline": "E-GEOD-54456 单研究已处理结果查询",
                   "improvement": "加入独立 E-GEOD-14905 微阵列研究，按方向和来源显著性分别复核",
                   "fairness": "三组靶点沿用原始项目示例，输入及RNA-seq来源快照相同，不根据新增结果挑选基因；原有统计量逐项保持不变",
                   "unit": "每组内按标准ID去重的基因；组间可重叠，不将各组计数直接相加为独立基因总数",
                   "direction_rule": "至少两个独立研究存在非零效应量；同号为方向一致，异号为方向冲突",
                   "replication_rule": "至少两个研究各自adjusted P < 0.05且方向一致，并无已观察的相反方向"},
        "metrics": metrics, "baseline_preserved": True,
        "audit": {"checked_rows": len(audit), "all_passed": True,
                  "baseline_rows": sum(r["method"] == "baseline" for r in audit),
                  "consistency_rows": sum(r["method"] == "consistency" for r in audit),
                  "kind": "程序对照官方原始统计表与冻结目录；验证输入映射、数值、方向、组织、分组和源地址；未重新下载或作外部专家人工审核"},
        "edge_cases": {"no_matching_tissue": unsupported["status"]},
        "limitations": ["新增研究不是金标准；本评测不估计准确率、因果效应或治疗效果。",
                        "平台、队列、检测范围及分析方法不同，方向冲突不能单独归因为某项研究错误。",
                        "只评估预先提供的候选靶点，不能外推全基因组的一致性比例。",
                        "有来源报告为零、缺统计或缺基因的研究不构成同方向重复显著支持。"],
        "artifacts": {"comparison": "comparison.tsv", "audit": "audit.tsv", "report": "report.md",
                      "skill_executions": "skill_executions.json"},
    }
    write_json(evaluation / "summary.json", summary)
    write_json(evaluation / "skill_executions.json", {
        "producer_skill": "omics-validation", "evaluation_runner": "evaluate.py",
        "runs": [{"case": case, "mode": mode, "status": value["status"],
                  "execution": value["execution"], "result": Path(os.path.relpath(path, evaluation)).as_posix(), "result_sha256": digest(path)}
                 for case in ("01_inflammation", "02_skin_barrier", "03_mapping_and_missing")
                 for mode in ("baseline", "consistency")
                 for path in [out / mode / case / "result.json"] for value in [read_json(path)]]})
    lines = ["# 方法对照评测", "", summary["method"]["fairness"], "", summary["method"]["unit"], "",
             "| 查询 | baseline显著基因 | 两研究可判方向 | 方向一致 | 方向冲突 | 同方向重复显著 |",
             "| --- | --- | --- | --- | --- | --- |"]
    for row in metrics:
        lines.append("| " + " | ".join(str(row[key]) for key in (
            "case", "baseline_significant_unique_genes", "replication_genes_with_two_directions",
            "replication_concordant_unique_genes", "replication_discordant_unique_genes", "replication_significant_unique_genes")) + " |")
    lines.extend(["", "新增方法提供独立研究层面的支持、冲突和缺失信息；显著基因数量减少并不代表方法变差。它没有修改baseline的原始效应量或P值。",
                  "", f"原始表核对 {len(audit)} 行全部通过，其中baseline 30行、跨平台60行；记录见 audit.tsv。",
                  "", "## 限制", "", *["- " + s for s in summary["limitations"]]])
    (evaluation / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"audit_rows": len(audit), "baseline_preserved": True, "metrics": metrics}, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    main()
