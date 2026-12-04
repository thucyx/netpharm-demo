"""每次运行导出同一组四个文件，包括 skipped/partial/error。"""
from pathlib import Path

from .storage import write_json, write_tsv

COMPARISON_FIELDS = ["id", "dataset_id", "disease_id", "species", "tissue", "assay", "contrast",
                     "test_group", "reference_group", "disease_n", "control_n", "disease_runs", "control_runs",
                     "source", "source_url", "results_url", "source_version", "retrieved_at", "log2fc_definition",
                     "adjustment_method", "results_file", "raw_sha256"]
COMPARISON_FIELDS += ["independent_study_id", "comparability_group", "disease_assays", "control_assays", "excluded_file"]
COMPARISON_FIELDS += ["producer_skill"]
EXPRESSION_FIELDS = ["input_target", "normalized_target", "gene_id", "gene_symbol", "mapping_status", "candidate_gene_ids",
                     "comparison_id", "dataset_id", "species", "tissue", "test_group", "reference_group",
                     "log2fc", "adjusted_p", "direction", "status", "duplicate_of", "source_row", "source_url"]
EXPRESSION_FIELDS += ["input_index", "independent_study_id", "assay", "design_element", "measurement_reason", "candidate_probe_ids", "source_rows"]
EXPRESSION_FIELDS += ["producer_skill"]
CONSISTENCY_FIELDS = ["input_target", "gene_id", "gene_symbol", "classification", "replicated_significance",
                      "significant_direction_conflict",
                      "studies_requested", "studies_with_gene", "studies_with_statistics", "studies_with_direction",
                      "up_studies", "down_studies", "zero_reported_studies", "significant_studies", "direction_agreement"]
CONSISTENCY_FIELDS += ["producer_skill"]


def cell(value):
    return "NA" if value is None else str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def write_outputs(result, output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    result["artifacts"] = {"comparisons": "comparisons.tsv", "expression_evidence": "expression_evidence.tsv",
                           "report": "report.md", "result": "result.json"}
    data = result["data"]
    consistency = data.get("mode") == "consistency"
    if consistency:
        result["artifacts"]["consistency"] = "consistency.tsv"
        write_tsv(out / "consistency.tsv", [dict(row, producer_skill=result["skill"]) for row in data.get("consistency", [])], CONSISTENCY_FIELDS)
    write_tsv(out / "comparisons.tsv", [dict(row, producer_skill=result["skill"]) for row in data["candidates"]], COMPARISON_FIELDS)
    write_tsv(out / "expression_evidence.tsv", [dict(row, producer_skill=result["skill"]) for row in data["validation"]], EXPRESSION_FIELDS)
    title = "疾病表达证据：跨平台方向复核" if consistency else "疾病表达证据 baseline 报告"
    if data.get("mode") == "metadata_only":
        title = "候选研究与对照条件（仅元数据）"
    lines = ["# " + title, "", "生成 Skill：`omics-validation` · 入口：`scripts/run.py`", "",
             f"运行状态：{result['status']}", "", result["summary"], "",
             "所有输出路径相对于本报告所在目录。结果按输入顺序展示，不是基因重要性排序。", "",
             "## 候选比较", "", "| 比较 ID | 测量技术 | 组织 | 疾病组 | 对照组 | 样本数 疾病/对照 | 测量记录数 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for c in data["candidates"]:
        disease_assays = c.get("disease_assays", c.get("disease_runs"))
        control_assays = c.get("control_assays", c.get("control_runs"))
        lines.append("| " + " | ".join(cell(v) for v in [c["id"], c["assay"], c["tissue"], c["test_group"], c["reference_group"],
                     f"{c['disease_n']}/{c['control_n']}", f"{disease_assays}/{control_assays}"]) + " |")
    if consistency:
        lines += ["", "## 跨研究汇总", "", "方向一致不等于两项研究均显著；相反方向即使其中一项不显著，也记录为方向冲突。",
                  "", "| 输入 | 基因 | 方向分类 | 有方向研究数 / 所选研究数 | 重复显著支持 | 显著反向证据 |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for r in data.get("consistency", []):
            lines.append("| " + " | ".join(cell(v) for v in [r["input_target"], r["gene_symbol"], r["classification"],
                         f"{r['studies_with_direction']}/{r['studies_requested']}", r["replicated_significance"], r["significant_direction_conflict"]]) + " |")
    lines += ["", "## 靶点证据", "", f"显著性规则：已有校正 P < {data.get('alpha', 0.05)}；方向与显著性分别记录。",
              "", "| 输入 | 比较 | Ensembl ID | 符号 | log2FC 疾病/对照 | 已有校正 P | 方向 | 状态 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in data["validation"]:
        lines.append("| " + " | ".join(cell(r[k]) for k in
                     ["input_target", "comparison_id", "gene_id", "gene_symbol", "log2fc", "adjusted_p", "direction", "status"]) + " |")
    lines += ["", "状态：significant=显著；not_significant=不显著；not_in_result=结果表无匹配记录；",
              "missing_statistics=缺少效应量或校正 P；ambiguous_id=一个符号对应多个 ID，需要指定 Ensembl ID。",
              "ambiguous_measurement=来源同一基因存在多个测量记录，保留歧义而不任意挑选。",
              "zero_reported=来源报告为零，可能受舍入影响。NA 表示缺失。重复输入保留，独立基因计数去重。", "",
              "## 数据来源与版本", ""]
    for c in data["candidates"]:
        lines += [f"- [{c['dataset_id']}]({c['source_url']})；[原始统计表]({c['results_url']})",
                  f"- 上游 Last-Modified：{c['source_version']}；下载时间：{c['retrieved_at']}",
                  f"- 原始表 SHA256：{c['raw_sha256']}",
                  f"- 对比定义：{c['log2fc_definition']}；校正：{c['adjustment_method']}"]
        if c.get("excluded_file"):
            lines.append(f"- 多测量歧义记录：{c['excluded_file']}（位于技能的数据目录，原始测量值仍保留在来源表）")
    lines += ["", "## 局限", "", *["- " + w for w in result["warnings"]]]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(out / "result.json", result)
