"""Descriptive cross-study direction checks, with no pooled effects or new P values."""
from collections import Counter

from .query import issue_note, analyze as analyze_single, validate_query

SUPPORTED_ASSAYS = {"bulk_rna_seq", "bulk_microarray"}


def summarize_target(target, rows):
    ids = {r["gene_id"] for r in rows if r.get("gene_id")}
    effects = [r for r in rows if r.get("log2fc") is not None and r["log2fc"] != 0]
    up = [r for r in effects if r["log2fc"] > 0]
    down = [r for r in effects if r["log2fc"] < 0]
    significant = [r for r in effects if r["status"] == "significant"]
    if len(ids) > 1:
        classification = "mapping_conflict"
    elif len(effects) < 2:
        classification = "single_study" if effects else "insufficient"
    elif up and down:
        classification = "discordant"
    else:
        classification = "concordant_up" if up else "concordant_down"
    replicated = classification in {"concordant_up", "concordant_down"} and len(significant) >= 2
    significant_conflict = classification == "discordant" and any(r["log2fc"] > 0 for r in significant) and any(r["log2fc"] < 0 for r in significant)
    return {
        "input_target": target,
        "gene_id": next(iter(ids)) if len(ids) == 1 else None,
        "gene_symbol": next((r["gene_symbol"] for r in rows if r.get("gene_symbol")), None),
        "classification": classification,
        "replicated_significance": replicated,
        "significant_direction_conflict": significant_conflict,
        "studies_requested": len(rows),
        "studies_with_gene": sum(r.get("gene_id") is not None for r in rows),
        "studies_with_statistics": sum(r.get("log2fc") is not None and r.get("adjusted_p") is not None for r in rows),
        "studies_with_direction": len(effects),
        "up_studies": len(up), "down_studies": len(down),
        "zero_reported_studies": sum(r.get("log2fc") == 0 for r in rows),
        "significant_studies": len(significant),
        "direction_agreement": max(len(up), len(down)) / len(effects) if len(effects) >= 2 and len(ids) <= 1 else None,
        "study_evidence": [{key: r.get(key) for key in (
            "comparison_id", "independent_study_id", "assay", "gene_id", "design_element",
            "log2fc", "adjusted_p", "direction", "status", "source_row", "source_url")} for r in rows],
    }


def analyze(query, catalog_path):
    base_query = dict(query)
    base_query.pop("mode", None)
    selected_ids = base_query.pop("comparison_ids", None)
    if selected_ids is not None:
        if not isinstance(selected_ids, list) or not selected_ids or any(not isinstance(s, str) or not s.strip() for s in selected_ids):
            raise ValueError("comparison_ids 必须是非空字符串列表")
        selected_ids = [s.strip() for s in selected_ids]
        if len(set(selected_ids)) != len(selected_ids):
            raise ValueError("comparison_ids 不允许重复比较")
    if "comparison_id" in base_query:
        raise ValueError("一致性模式使用 comparison_ids；单个比较请使用 baseline 模式")
    validate_query(base_query)
    seed = analyze_single(base_query, catalog_path, allowed_assays=SUPPORTED_ASSAYS)
    data = seed["data"]
    data.update(mode="consistency", consistency=[])
    seed["query"] = dict(query, mode="consistency")
    candidates = data["candidates"]
    if not candidates:
        return seed
    if selected_ids is not None:
        by_id = {c["id"]: c for c in candidates}
        if any(i not in by_id for i in selected_ids):
            raise ValueError("指定的一致性比较不满足疾病、组织、物种或比较条件")
        candidates = [by_id[i] for i in selected_ids]
    if any(not c.get("replication_eligible") or not c.get("independent_study_id") or not c.get("comparability_group") for c in candidates):
        raise ValueError("比较尚未登记独立研究及可比条件，不能自动进行跨研究复核")
    studies = [c["independent_study_id"] for c in candidates]
    if len(set(studies)) != len(studies):
        raise ValueError("同一来源研究的多个比较不能计为独立重复，请选择每个研究的一个适用比较")
    if len({c["comparability_group"] for c in candidates}) != 1:
        data.update(candidates=candidates, validation=[], selected=None)
        seed.update(status="partial", summary="存在不同可比条件的研究；请指定组织和同一条件下的 comparison_ids。")
        return seed
    batches = []
    evidence = []
    warnings = list(seed["warnings"])
    for comparison in candidates:
        current = analyze_single(dict(base_query, comparison_id=comparison["id"]), catalog_path,
                                 allowed_assays=SUPPORTED_ASSAYS)
        for index, row in enumerate(current["data"]["validation"]):
            row.update(input_index=index, independent_study_id=comparison["independent_study_id"],
                       assay=comparison["assay"])
        batches.append(current)
        evidence.extend(current["evidence"])
        warnings.extend(current["warnings"])
    validation, summaries = [], []
    for index, target in enumerate(base_query["targets"]):
        rows = [r["data"]["validation"][index] for r in batches]
        validation.extend(rows)
        summary = summarize_target(target, rows)
        summary["input_index"] = index
        summaries.append(summary)
    unique = {}
    for row in summaries:
        if row["gene_id"]:
            unique.setdefault(row["gene_id"], row)
    classes = dict(Counter(r["classification"] for r in unique.values()))
    data.update(candidates=candidates, selected=None, validation=validation, consistency=summaries,
                independent_studies=studies,
                counts={"input_targets": len(base_query["targets"]), "unique_mapped_genes": len(unique),
                        "studies": len(studies), "unique_genes_with_two_directions": sum(r["studies_with_direction"] >= 2 for r in unique.values()),
                        "replicated_significant_unique_genes": sum(r["replicated_significance"] for r in unique.values()),
                        "significant_direction_conflict_unique_genes": sum(r["significant_direction_conflict"] for r in unique.values()),
                        "classification_counts": classes})
    warnings.extend([
        "跨平台方向复核分别保留 RNA-seq 与微阵列的来源效应量和校正 P；不平均 log2FC、不合并 P 值。",
        "方向一致按有非零效应量的独立研究判断；来源报告零不参与方向判断。校正 P 缺失不提供显著性支持。",
        "重复显著支持要求至少两个独立研究各自显著且方向一致，并且没有其他已观察到的相反方向；不是新的统计检验。",
        "独立性依据公开研究、论文、样本标识及登记资料；无法用脱敏公开资料证明不存在任何受试者重叠。",
        "微阵列多测量歧义保留为 ambiguous_measurement，不按最大效应量或最小 P 值挑选。",
    ])
    seed["warnings"] = list(dict.fromkeys(warnings))
    seed["evidence"] = evidence
    partial = len(studies) < 2 or any(r["status"] == "partial" for r in batches) or any(r["classification"] == "mapping_conflict" for r in summaries)
    seed["status"] = "partial" if partial else "success"
    seed["summary"] = (f"在 {len(studies)} 个登记的独立研究中查询 {len(base_query['targets'])} 个输入；"
                       f"{data['counts']['replicated_significant_unique_genes']} 个不同基因获得同方向重复显著支持，"
                       f"{classes.get('discordant', 0)} 个不同基因出现方向冲突"
                       + issue_note(validation) + "。")
    if len(studies) < 2:
        seed["warnings"].insert(0, "只选定了 1 项研究，不构成跨研究复核；结果等同于单研究查询。")
    return seed
