"""纯本地 baseline：疾病解析 → 比较筛选 → ID 解析 → 逐靶点证据查询。"""
import math
import re

from .storage import digest, local_file, read_json, read_tsv

WARNINGS = [
    "沿用来源对完整分析基因集计算的校正 P 值，不对候选靶点子集重新校正。",
    "方向由来源 log2FC 符号决定，显著性单独按 adjusted_p < alpha 判断；不额外设置效应量门槛。",
    "结果表无记录不等于零表达或无疾病关联；不显著也不能证明没有作用。",
    "疾病组织表达关联不能证明药物作用方向、靶点因果性或疗效；bulk 结果可能受细胞组成影响。",
    "ID 映射仅使用当前研究发布的 Ensembl ID 与基因符号；不猜测旧别名或进行全库 HGNC 标准化。",
]


def empty_result(query=None):
    def safe(value):
        if isinstance(value, float) and not math.isfinite(value):
            return str(value)
        if isinstance(value, dict):
            return {key: safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [safe(item) for item in value]
        return value
    return {"skill": "omics-validation", "status": "success", "summary": "", "query": safe(query or {}),
            "data": {"candidates": [], "selected": None, "validation": []},
            "evidence": [], "warnings": WARNINGS.copy(), "artifacts": {}}


ISSUE_LABELS = (("not_in_result", "结果表无记录"), ("missing_statistics", "缺效应量或校正P"),
                ("ambiguous_id", "ID 歧义"), ("ambiguous_measurement", "多测量歧义"))


def issue_note(validation):
    """List inputs that need attention so partial results are self-explanatory in the summary."""
    parts = []
    for status, label in ISSUE_LABELS:
        names = list(dict.fromkeys(r["input_target"] for r in validation if r["status"] == status))
        if names:
            parts.append(f"{label}：{'、'.join(names)}")
    return ("；" + "；".join(parts)) if parts else ""


def coverage_note(catalog):
    """Describe what the frozen catalog does cover, for skipped results."""
    diseases = {d["id"]: d["name"] for d in catalog.get("diseases", [])}
    pairs = sorted({f"{diseases.get(c['disease_id'], c['disease_id'])}（{c['disease_id']}）/ {c['tissue']}"
                    for c in catalog.get("comparisons", [])})
    return "当前本地目录仅覆盖：" + "；".join(pairs) + "。" if pairs else ""


def normalize_id(value):
    value = value.strip().upper()
    # 只移除 Ensembl ID 的版本后缀，不修改带点的基因符号。
    return re.sub(r"^(ENSG\d+)\.\d+$", r"\1", value)


def number(value, p_value=False):
    if value is None or str(value).strip().casefold() in {"", "na", "nan", "null", "none", "n/a"}:
        return None
    result = float(value)
    if not math.isfinite(result) or (p_value and not 0 <= result <= 1):
        raise ValueError(f"非法统计数值：{value}")
    return result


def validate_query(query):
    if not isinstance(query, dict):
        raise ValueError("输入 JSON 必须是对象")
    allowed = {"disease", "targets", "tissue", "species", "comparison_id", "contrast", "alpha"}
    if set(query) - allowed:
        raise ValueError("未知输入字段：" + ", ".join(sorted(set(query) - allowed)))
    if not isinstance(query.get("disease"), str) or not query["disease"].strip():
        raise ValueError("必须提供疾病名称或 ID")
    targets = query.get("targets")
    if not isinstance(targets, list) or not targets or any(not isinstance(t, str) or not t.strip() for t in targets):
        raise ValueError("targets 必须是非空字符串列表")
    for key in ("tissue", "species", "comparison_id", "contrast"):
        if key in query and (not isinstance(query[key], str) or not query[key].strip()):
            raise ValueError(f"{key} 必须是非空字符串")
    if isinstance(query.get("alpha"), bool):
        raise ValueError("alpha 必须是 0 到 1 之间的数字")
    alpha = float(query.get("alpha", 0.05))
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha 必须在 0 与 1 之间")
    return alpha


def validate_comparison(comparison):
    """Reject incomplete metadata before a successful query can reach report export."""
    required = ("id", "dataset_id", "disease_id", "species", "tissue", "assay", "contrast",
                "test_group", "reference_group", "source", "source_url", "results_url",
                "results_file", "raw_file", "results_sha256", "raw_sha256",
                "log2fc_definition", "adjustment_method", "statistics_documentation")
    missing = [key for key in required if not isinstance(comparison.get(key), str) or not comparison[key].strip()]
    if missing:
        raise ValueError("比较元数据缺失或非法：" + ", ".join(missing))
    for key in ("disease_n", "control_n"):
        value = comparison.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("比较元数据缺失或非法：" + key)
    for key in ("source_version", "retrieved_at"):
        if key not in comparison:
            raise ValueError("比较元数据缺失：" + key)
    if "gene_count" in comparison:
        count = comparison["gene_count"]
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("比较 gene_count 必须为正整数")


def analyze(query, catalog_path, *, allowed_assays=None):
    alpha = validate_query(query)
    catalog = read_json(catalog_path)
    result = empty_result(query)
    data = result["data"]
    data.update(alpha=alpha, catalog_version=catalog["version"], scope=catalog.get("scope", ""))
    key = query["disease"].strip().casefold()
    diseases = [d for d in catalog["diseases"] if key in
                {x.casefold() for x in [d["id"], d["name"], *d.get("aliases", [])]}]
    if len(diseases) != 1:
        data["disease_candidates"] = diseases
        result.update(status="partial" if diseases else "skipped",
                      summary="疾病名称有歧义，请指定疾病 ID。" if diseases else "本地限定目录没有覆盖此疾病。" + coverage_note(catalog))
        return result
    data["disease"] = diseases[0]
    species = query.get("species", "human").strip().casefold()
    species = {"human": "homo sapiens", "人": "homo sapiens", "人类": "homo sapiens", "9606": "homo sapiens",
               "ncbitaxon:9606": "homo sapiens"}.get(species, species)
    tissue = query.get("tissue", "").strip().casefold()
    tissue = {"皮肤": "skin", "uberon:0000014": "skin"}.get(tissue, tissue)
    assays = {"bulk_rna_seq"} if allowed_assays is None else set(allowed_assays)
    candidates = [c for c in catalog["comparisons"] if c["disease_id"] == diseases[0]["id"]
                  and c["species"].casefold() == species and c["species"].casefold() == "homo sapiens"
                  and c["assay"] in assays and c["contrast"] == "disease_vs_control"
                  and c["contrast"] == query.get("contrast", "disease_vs_control")
                  and (not tissue or c["tissue"].casefold() == tissue)
                  and (not query.get("comparison_id") or c["id"] == query["comparison_id"].strip())]
    data["candidates"] = candidates
    for candidate in candidates:
        validate_comparison(candidate)
    if len(candidates) != 1:
        result.update(status="partial" if candidates else "skipped",
                      summary="有多个适用比较，请从 comparisons.tsv 选择 comparison_id。" if candidates else
                      "没有满足疾病、组织、物种和比较条件的数据；未自动放宽条件。" + coverage_note(catalog))
        return result
    comparison = candidates[0]
    data["selected"] = comparison
    if comparison.get("p_value_type") != "adjusted":
        raise ValueError("目录没有确认该列为已有校正 P 值")
    result["warnings"].extend(comparison.get("limitations", []))
    from pathlib import Path
    data_dir = Path(catalog_path).parent
    path = local_file(data_dir, comparison["results_file"])
    if digest(path) != comparison["results_sha256"]:
        raise ValueError("标准化结果缓存校验失败，请重新构建目录")
    raw_path = local_file(data_dir, comparison["raw_file"])
    if digest(raw_path) != comparison["raw_sha256"]:
        raise ValueError("原始结果缓存校验失败，请重新获取数据")
    index, symbols, excluded = {}, {}, {}
    source_rows = read_tsv(path)
    if not source_rows:
        raise ValueError("标准化结果缓存为空，不能解释为候选基因无记录")
    if comparison.get("gene_count", len(source_rows)) != len(source_rows):
        raise ValueError("标准化结果缓存行数与 gene_count 不一致")
    for row in source_rows:
        gene_id = normalize_id(row["gene_id"])
        if gene_id in index:
            raise ValueError("结果中存在重复基因 ID：" + gene_id)
        # 验证完整结果文件，而不是只检查恰好命中的行。
        row["log2fc"] = number(row["log2fc"])
        row["adjusted_p"] = number(row["adjusted_p"], p_value=True)
        index[gene_id] = row
        symbol = normalize_id(row["gene_symbol"])
        if symbol:
            symbols.setdefault(symbol, set()).add(gene_id)
    if comparison.get("excluded_file"):
        excluded_path = local_file(data_dir, comparison["excluded_file"])
        if digest(excluded_path) != comparison.get("excluded_sha256"):
            raise ValueError("多测量歧义记录校验失败")
        for row in read_json(excluded_path):
            gene_id = normalize_id(row["gene_id"])
            if gene_id in index or gene_id in excluded:
                raise ValueError("排除记录与结果中的基因 ID 重复：" + gene_id)
            excluded[gene_id] = row
            symbol = normalize_id(row["gene_symbol"])
            if symbol:
                symbols.setdefault(symbol, set()).add(gene_id)
    seen = {}
    for target in query["targets"]:
        normalized = normalize_id(target)
        ids = {normalized} if normalized in index or normalized in excluded else symbols.get(normalized, set())
        row = {"input_target": target, "normalized_target": normalized, "gene_id": None, "gene_symbol": None,
               "comparison_id": comparison["id"], "dataset_id": comparison["dataset_id"],
               "tissue": comparison["tissue"], "species": comparison["species"],
               "test_group": comparison["test_group"], "reference_group": comparison["reference_group"],
               "log2fc": None, "adjusted_p": None, "direction": None, "status": "not_in_result",
               "mapping_status": "unmapped", "candidate_gene_ids": ";".join(sorted(ids)),
               "duplicate_of": None, "source_row": None, "source_url": comparison["results_url"]}
        if len(ids) > 1:
            row.update(status="ambiguous_id", mapping_status="ambiguous")
        elif ids and next(iter(ids)) in excluded:
            gene_id = next(iter(ids))
            src = excluded[gene_id]
            row.update(gene_id=gene_id, gene_symbol=src["gene_symbol"], status="ambiguous_measurement",
                       mapping_status="ambiguous_measurement", measurement_reason=src["reason"],
                       candidate_probe_ids=src["probe_ids"], source_rows=src["source_rows"])
            if gene_id in seen:
                row["duplicate_of"] = seen[gene_id]
            else:
                seen[gene_id] = target
        elif ids:
            gene_id = next(iter(ids))
            src = index[gene_id]
            fc, p = src["log2fc"], src["adjusted_p"]
            missing = fc is None or p is None
            row.update(gene_id=gene_id, gene_symbol=src["gene_symbol"], log2fc=fc, adjusted_p=p,
                       source_row=src["source_row"], mapping_status="ensembl" if normalized == gene_id else "symbol",
                       direction=None if fc is None else "up" if fc > 0 else "down" if fc < 0 else "zero_reported",
                       status="missing_statistics" if missing else "significant" if p < alpha else "not_significant")
            if src.get("design_element"):
                row["design_element"] = src["design_element"]
            if gene_id in seen:
                row["duplicate_of"] = seen[gene_id]
            else:
                seen[gene_id] = target
        data["validation"].append(row)
    data["counts"] = {"input_targets": len(query["targets"]), "unique_mapped_genes": len(seen),
                      "significant_unique_genes": len({r["gene_id"] for r in data["validation"] if r["status"] == "significant"})}
    if any(r["status"] in {"not_in_result", "missing_statistics", "ambiguous_id", "ambiguous_measurement"} for r in data["validation"]):
        result["status"] = "partial"
    result["summary"] = (f"在 {comparison['id']} 查询 {len(query['targets'])} 个输入，映射到 {len(seen)} 个不同基因，"
                         f"其中 {data['counts']['significant_unique_genes']} 个达到校正 P < {alpha:g}"
                         + issue_note(data["validation"]) + "。")
    result["evidence"] = [{key: comparison[key] for key in
                           ("dataset_id", "results_url", "source_version", "retrieved_at", "raw_sha256",
                            "results_sha256", "log2fc_definition", "adjustment_method", "statistics_documentation")}]
    return result
