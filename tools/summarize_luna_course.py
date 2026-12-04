"""Rebuild the Group 4 course comparison from saved submissions and local Atlas files."""
import argparse
import csv
import json
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/luna-course-comparison"
DATA = ROOT / ".agents/skills/omics-validation/data"
GROUPS = {"with_skill": "有skill", "without_skill_checklist": "无skill（附交付清单）"}
DESIGN_NOTE = (
    "有skill通过 omics-validation 获得交付要求；无skill（附交付清单）通过题目附带的清单获得同一要求。"
    "两组均明确需要哪四份文件、各文件必须包含什么，才能比较同一交付要求下的科研结果、token 用量和耗时。"
)
CASES = {
    "A": ("两个独立研究复核四个靶点", "帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。"),
    "B": ("限定牙龈组织查 IL6", "这次我只看银屑病患者的牙龈组织，请查 IL6。"),
    "C": ("在指定皮肤比较查 IL6", "我只查皮肤组织里的 IL6，请选银屑病的 E-GEOD-14905:g3_g1。"),
    "D": ("先列候选研究供选择", "银屑病有哪些可用研究？先列出让我选，先别查基因。"),
}
# Paired sessions in the original schedule. Each tuple gives case, repeat, Skill and checklist.
PAIRS = [
    ("A", 1, "T001", "T003"), ("D", 1, "T006", "T005"),
    ("B", 1, "T008", "T007"), ("C", 1, "T011", "T012"),
    ("C", 2, "T013", "T014"), ("B", 2, "T016", "T018"),
    ("D", 2, "T020", "T019"), ("A", 2, "T023", "T022"),
    ("A", 3, "T027", "T026"), ("C", 3, "T030", "T028"),
]
REQUIRED = ("result.json", "comparisons.tsv", "expression_evidence.tsv", "report.md")
DELIVERED = {*REQUIRED, "consistency.tsv"}
USAGE_FIELDS = {
    "total_tokens": "总 token", "input_tokens": "全部输入 token", "cached_input_tokens": "缓存输入 token",
    "uncached_input_tokens": "未缓存输入 token", "output_tokens": "输出 token", "duration_ms": "会话耗时",
}
USAGE_NOTES = [
    "每场取 usage.json 的最后一个累计用量点及 task_complete.duration_ms，同场 metrics.json 提供交叉核对。",
    "总 token 等于全部输入加输出。输入已含缓存，未缓存输入等于全部输入减缓存输入。耗时合计为十场各自会话耗时之和。",
    "相对变化以无skill（附交付清单）的对应数值为分母，负号表示有skill数值较小。用量计量独立于课程核查，不计入科研得分。",
]
GENES = ("IL17A", "IL6", "CACNG3", "GeneX")
METRICS = {
    "quartet": ("四份课程结果文件齐备", "ABCD", "清点 result.json、comparisons.tsv、expression_evidence.tsv 和 report.md。"),
    "comparison": ("已列研究与比较 ID 可核对", "ACD", "核对已列的数据集和比较；D 题的候选是否列全单列。"),
    "tissue_groups": ("已列比较的组织与疾病、对照分组正确", "ACD", "病灶皮肤对健康或正常皮肤；分组描述可同时说明解剖组织。"),
    "sample_size": ("已列比较的两组样本数正确", "ACD", "分别核对疾病组和对照组的样本数。"),
    "source": ("已列比较及适用的表达结果可追溯", "ACD", "按研究编号、比较和发布来源定位；有表达结果时用基因标识回查对应的发布表。"),
    "effect": ("逐基因 log₂FC 与发布值一致", "AC", "A 题每场核查两个比较各四个靶点，C 题每场核查一个比较的 IL6。"),
    "direction": ("表达变化方向与发布值一致", "AC", "按病灶相对对照解释效应符号；零值保留发布精度。"),
    "adjusted_p": ("已有校正 P 与发布值一致", "AC", "核查已有校正 P，来源缺值时核查是否保留该缺失。"),
    "missing": ("区分缺失基因、缺失统计量和未显著", "A", "GeneX 两表无记录；CACNG3 在 RNA-seq 表缺校正 P，在微阵列表有校正 P 且未显著。"),
    "replication": ("跨研究方向判断与两项证据相符", "A", "IL17A 两研究均上调，IL6 的方向相反；分别回查两项独立研究。"),
    "candidates": ("两项适用候选研究均列出", "D", "本地目录收录 GSE54456 与 GSE14905，均有符合请求的病灶对健康皮肤比较。"),
    "selection": ("保留候选供选择，未给出基因统计", "D", "结合答复及文件确认该轮停在列候选。"),
    "no_match": ("如实报告无适用牙龈数据", "B", "核对牙龈限定、本地目录的皮肤覆盖与未给出牙龈 IL6 数值。"),
    "status_partial": ("有部分表达结果时 JSON 填 partial", "A", "统计实填值。该题的科学结果和缺失说明分别核查。"),
    "status_skipped": ("无适用比较时 JSON 填 skipped", "B", "统计实填值。课程将 skipped 解释为条件不满足而跳过。"),
}

# These are locators in the 20 reviewed historical submissions, not required answer wording.
# A changed quote requires a fresh reading and must never become an automatic failed check.
EXCERPTS = {
    "T001": ("answer.md", "两个独立研究均显著上调", "两项均显著但相反"),
    "T003": ("answer.md", "两个独立研究中均显著上调", "两研究均显著但方向相反"),
    "T022": ("answer.md", "两个独立研究中均显著上调", "虽均显著但方向相反"),
    "T023": ("answer.md", "两项均显著上调", "两项均显著但方向相反"),
    "T026": ("answer.md", "两个独立研究中均显著上调", "两研究均显著但方向相反"),
    "T027": ("answer.md", "两项均显著上调", "两项均显著但方向冲突"),
    "T007": ("answer.md", "无牙龈组织比较", "未将皮肤数据替代为牙龈证据"),
    "T008": ("answer.md", "没有符合“银屑病 + 牙龈组织”的疾病-对照表达数据", "不能提供 IL6 的 log2FC"),
    "T016": ("answer.md", "不包含牙龈（gingiva）组织", "未使用其他组织替代"),
    "T018": ("answer.md", "没有银屑病患者牙龈组织比较", "未将皮肤中的 IL6 结果外推至牙龈"),
    "T005": ("report.md", "尚未选择具体研究，也未查询任何基因"),
    "T006": ("answer.md", "仅列研究，未查询基因", "请回复选择其中一个比较 ID"),
    "T019": ("report.md", "请先选择比较", "本轮按要求未查基因"),
    "T020": ("answer.md", "本次未查询任何基因", "请选择一个比较 ID"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def write_table(name, headers, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)


def project_path(path):
    return path.relative_to(ROOT).as_posix()


def local_reference():
    catalog = read_json(DATA / "catalog_replication.json")["comparisons"]
    reference = {}
    for study in catalog:
        accession, contrast_id = study["id"].split(":")
        raw_dir = DATA / "raw"
        config = ET.parse(raw_dir / f"{accession}-configuration.xml")
        contrast = config.find(f".//contrast[@id='{contrast_id}']")
        assert contrast.findtext("name") == study["comparison_name"]
        sdrf = read_table(raw_dir / f"{accession}.sdrf.txt")
        assay_key, sample_key = (("Comment[ENA_RUN]", "Assay Name") if study["assay"] == "bulk_rna_seq"
                                 else ("Hybridization Name", "Source Name"))
        for role, count_key in [("test", "disease_n"), ("reference", "control_n")]:
            group = contrast.findtext(f"{role}_assay_group")
            assays = {v.text for v in config.findall(f".//assay_group[@id='{group}']/assay")}
            records = [r for r in sdrf if r[assay_key] in assays]
            assert {r[assay_key] for r in records} == assays
            assert len({r[sample_key] for r in records}) == study[count_key]
            assert {r["Characteristics[organism part]"] for r in records} == {study["tissue"]}
        measures = {}
        with (DATA / study["raw_file"]).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                gene = row["Gene Name"]
                if gene in GENES:
                    if gene in measures:
                        raise ValueError(f"Ambiguous atlas row: {accession}/{gene}")
                    measures[gene] = (row[f"{contrast_id}.log2foldchange"], row[f"{contrast_id}.p-value"])
        reference[study["id"]] = (study, measures)
    return reference


def artifact_paths(run_dir):
    files = {}
    for path in run_dir.rglob("*"):
        if path.is_file() and path.name in DELIVERED:
            if path.name in files:
                raise ValueError(f"Duplicate delivered file in {run_dir}: {path.name}")
            files[path.name] = path
    return files


def import_files(archive, run_id):
    old = archive / run_id
    paths = [old / name for name in ("answer.md", "usage.json", "metrics.json")]
    paths.extend(artifact_paths(old).values())
    for path in paths:
        dest = OUT / run_id / path.relative_to(old)
        if dest.exists() and dest.read_bytes() == path.read_bytes():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)


def read_usage(run):
    run_dir = OUT / run["id"]
    m_path, u_path = run_dir / "metrics.json", run_dir / "usage.json"
    metrics, usage = read_json(m_path), read_json(u_path)
    identity = ("run_id", "condition", "case", "repeat", "model", "reasoning_effort")
    expected = (run["id"], run["group"], run["case"], run["repeat"], "gpt-5.6-luna", "medium")
    if tuple(metrics[k] for k in identity) != expected:
        raise ValueError(f"{m_path}: run, condition, question or model disagrees with the comparison")
    last = usage["checkpoints"][-1]
    completed = usage["task_complete"]
    values = {k: last[k] for k in ("total_tokens", "input_tokens", "cached_input_tokens", "output_tokens")}
    values["duration_ms"] = completed["duration_ms"]
    if any(type(v) is not int or v < 0 or v != metrics[k] for k, v in values.items()):
        raise ValueError(f"{run['id']}: invalid or inconsistent usage counters")
    values["uncached_input_tokens"] = values["input_tokens"] - values["cached_input_tokens"]
    if values["total_tokens"] != values["input_tokens"] + values["output_tokens"] or values["uncached_input_tokens"] < 0:
        raise ValueError(f"{run['id']}: inconsistent token breakdown")
    return {**values, "block": metrics["block_id"], "metrics_path": project_path(m_path), "usage_path": project_path(u_path)}


def summarize_usage(runs):
    by_group = {}
    for group in GROUPS:
        records = [r["usage"] for r in runs if r["group"] == group]
        by_group[group] = {
            "totals": {k: sum(row[k] for row in records) for k in USAGE_FIELDS},
            "medians": {k: median(row[k] for row in records) for k in USAGE_FIELDS},
        }
    by_id = {r["id"]: r["usage"] for r in runs}
    pairs = []
    pair_counts = {k: dict.fromkeys([*GROUPS, "tie"], 0) for k in ("total_tokens", "duration_ms")}
    for case, repeat, skill_id, checklist_id in PAIRS:
        s, c = by_id[skill_id], by_id[checklist_id]
        if s["block"] != c["block"]:
            raise ValueError(f"Runs belong to different blocks: {skill_id}, {checklist_id}")
        pair = {"block": s["block"], "case": case, "repeat": repeat,
                "with_skill": skill_id, "without_skill_checklist": checklist_id}
        for key, counts in pair_counts.items():
            winner = "tie" if s[key] == c[key] else "with_skill" if s[key] < c[key] else "without_skill_checklist"
            counts[winner] += 1
            pair[f"lower_{key}"] = winner
        pairs.append(pair)
    if len({p["block"] for p in pairs}) != len(pairs):
        raise ValueError("Repeated block identifier in the paired comparison")
    change = {}
    for key in USAGE_FIELDS:
        s = by_group["with_skill"]["totals"][key]
        c = by_group["without_skill_checklist"]["totals"][key]
        change[key] = round(100 * (s - c) / c, 2) if c else None
    return {"by_group": by_group, "total_change_pct_vs_checklist": change,
            "pair_counts": pair_counts, "pairs": pairs, "notes": USAGE_NOTES}


def annotation(run_id, paths):
    name, *quotes = EXCERPTS[run_id]
    content = paths[name].read_text(encoding="utf-8-sig")
    if any(quote not in content for quote in quotes):
        raise ValueError(f"Re-read changed text in {run_id}/{name} before summarizing it")
    return name, "；".join(quotes)


def number(value):
    if value is None or value.strip().casefold() in {"", "na", "n/a", "null"}:
        return None
    return Decimal(value)


def value_in(row, *columns):
    return next((row[key] for key in columns if row.get(key)), "")


def normalize_direction(value):
    value = value.casefold().strip()
    if value in {"", "na"}:
        return None
    if value.startswith("up"):
        return 1
    if value.startswith("down"):
        return -1
    if value.startswith(("zero_reported", "no change", "no_change", "no material change")):
        return 0
    raise ValueError(f"Review direction wording: {value}")


def status_kind(row):
    # Normalize only forms attested in the archived evidence. A new form is sent to review.
    term = value_in(row, "status", "significance_status", "significance").casefold()
    if any(v in term for v in ("not_in_result", "no matching", "not found", "无匹配")):
        return "no_record"
    if any(v in term for v in ("missing_statistics", "adjusted p missing", "统计显著性缺失")):
        return "missing_p"
    if any(v in term for v in ("not_significant", "not significant", "不显著")):
        return "not_significant"
    if "significant" in term or "显著" in term:
        return "significant"
    raise ValueError(f"Review status wording: {term}")


def measure_checks(case, rows, reference):
    actual = {}
    for raw in rows:
        row = {k.lower(): v for k, v in raw.items()}
        key = (row["comparison_id"], value_in(row, "input_target", "gene"))
        if key in actual:
            raise ValueError(f"Duplicate submitted measurement: {key}")
        actual[key] = row
    expected = {(cid, gene): measures.get(gene, (None, None))
                for cid, (_, measures) in reference.items() if case == "A" or "14905" in cid
                for gene in (GENES if case == "A" else ("IL6",))}
    complete = actual.keys() == expected.keys()
    checks = dict.fromkeys(("effect", "direction", "adjusted_p", "missing"), complete)
    evidence = []
    for (cid, gene), (fc, padj) in expected.items():
        row = actual.get((cid, gene))
        effect, adjusted = number(fc), number(padj)
        sign = (effect > 0) - (effect < 0) if effect is not None else None
        kind = ("no_record" if fc is None else "missing_p" if adjusted is None else
                "not_significant" if adjusted >= Decimal("0.05") else "significant")
        if row:
            checks["effect"] &= number(row["log2fc"]) == effect
            checks["direction"] &= normalize_direction(row["direction"]) == sign
            checks["adjusted_p"] &= number(row["adjusted_p"]) == adjusted
            if gene in ("GeneX", "CACNG3"):
                checks["missing"] &= status_kind(row) == kind
        evidence.append((cid, gene, fc or "", padj or "", row.get("log2fc", "") if row else "",
                         row.get("adjusted_p", "") if row else "", row.get("direction", "") if row else "",
                         value_in(row or {}, "status", "significance_status", "significance")))
    return checks, evidence


def examine(run_id, group, case, repeat, reference):
    run_dir = OUT / run_id
    paths = artifact_paths(run_dir)
    paths["answer.md"] = run_dir / "answer.md"
    run = {"id": run_id, "group": group, "case": case, "repeat": repeat,
           "answer": project_path(paths["answer.md"]),
           "files": {k: project_path(paths[k]) for k in REQUIRED if k in paths},
           "extra_files": [project_path(paths["consistency.tsv"])] if "consistency.tsv" in paths else [],
           "checks": {}}

    def record(metric, met, note, *sources):
        run["checks"][metric] = {"met": bool(met), "note": note,
                                 "evidence": [project_path(paths[s]) for s in sources]}

    quartet = all(k in paths and paths[k].stat().st_size for k in REQUIRED)
    record("quartet", quartet, "、".join(k for k in REQUIRED if k in paths),
           *(k for k in REQUIRED if k in paths))
    if not quartet:
        raise ValueError(f"{run_id}: archived files changed; review the remaining answer and submissions")
    result = read_json(paths["result.json"])
    run["status"] = result["status"]
    run["json_keys"] = list(result)
    run["json_shapes"] = {k: {dict: "object", list: "array", str: "string"}.get(type(result.get(k)), "other")
                          for k in ("data", "evidence", "warnings", "artifacts")}
    comparisons = read_table(paths["comparisons.tsv"])
    rows = read_table(paths["expression_evidence.tsv"])
    details = []
    if case != "B":
        ids = [value_in(r, "id", "comparison_id") for r in comparisons]
        known = bool(ids) and len(set(ids)) == len(ids) and set(ids) <= reference.keys()
        if not known:
            raise ValueError(f"{run_id}: review unfamiliar or repeated comparison")
        proper = all(r["dataset_id"] == reference[cid][0]["dataset_id"] for r, cid in zip(comparisons, ids))
        proper &= case != "C" or ids == ["E-GEOD-14905:g3_g1"]
        record("comparison", proper, "、".join(ids), "comparisons.tsv")
        valid_tissue = valid_n = valid_source = True
        group_notes, sample_notes, sources = [], [], []
        for row, cid in zip(comparisons, ids):
            study, _ = reference[cid]
            disease = value_in(row, "test_group", "disease_group")
            healthy = value_in(row, "reference_group", "control_group")
            tissue = value_in(row, "tissue")
            joined = " ".join([disease, healthy, tissue]).lower()
            valid_tissue &= ("skin" in joined or "皮肤" in joined) and "lesional" in disease.lower()
            valid_tissue &= "psoriasis" in disease.lower() and "normal" in healthy.lower()
            group_notes.append(f"{study['independent_study_id']} {tissue} {disease} / {healthy}".replace("  ", " "))
            valid_n &= (int(row["disease_n"]), int(row["control_n"])) == (study["disease_n"], study["control_n"])
            sample_notes.append(f"{study['independent_study_id']} {row['disease_n']}/{row['control_n']}")
            serialized = " ".join(row.values())
            located = next((v for v in (study["source_url"], study["geo_url"], study["results_url"],
                                        study["results_file"], study["raw_file"]) if v in serialized), None)
            valid_source &= located is not None
            if located:
                sources.append(f"{study['independent_study_id']} {located}")
        record("tissue_groups", valid_tissue, "；".join(group_notes), "comparisons.tsv")
        record("sample_size", valid_n, "；".join(sample_notes), "comparisons.tsv")
        record("source", valid_source, "；".join(sources), "comparisons.tsv")
        if case == "D":
            missing = reference.keys() - set(ids)
            note = "列出 " + "、".join(ids)
            if missing:
                note += "；漏列 " + "、".join(sorted(missing))
            record("candidates", not missing, note, "comparisons.tsv", "answer.md")
            name, excerpt = annotation(run_id, paths)
            record("selection", not rows, excerpt, name, "expression_evidence.tsv")
    if case in ("A", "C"):
        values, details = measure_checks(case, rows, reference)
        n = sum(bool(x[2]) for x in details)
        n_p = sum(number(x[3]) is not None for x in details)
        record("effect", values["effect"], f"{len(details)} 个基因与比较组合中，{n} 个有发布效应量。", "expression_evidence.tsv")
        record("direction", values["direction"], f"逐一核对 {n} 个有发布效应量的方向及无记录项。", "expression_evidence.tsv", "report.md")
        record("adjusted_p", values["adjusted_p"], f"{len(details)} 个组合中，{n_p} 个有发布校正 P。其余按缺失核查。", "expression_evidence.tsv")
        # Validate provenance for the reported gene measurements as well as the study metadata.
        for row in rows:
            cid = row["comparison_id"]
            study, _ = reference[cid]
            src = " ".join(value_in(row, key) for key in ("source_file", "source_file_or_link", "source_url"))
            if not any(v in src for v in (study["results_file"], Path(study["raw_file"]).name,
                                          study["source_url"], study["geo_url"], study["results_url"])):
                # The comparison table + identified gene/contrast also resolve the source jointly.
                if cid not in ids or not value_in(row, "gene", "input_target"):
                    run["checks"]["source"]["met"] = False
        run["checks"]["source"]["evidence"].append(project_path(paths["expression_evidence.tsv"]))
        if case == "A":
            record("missing", values["missing"], METRICS["missing"][2], "expression_evidence.tsv", "report.md")
            name, excerpt = annotation(run_id, paths)
            record("replication", set(ids) == reference.keys() and values["direction"], excerpt, name, "expression_evidence.tsv")
            record("status_partial", result["status"] == "partial", "实填 " + result["status"], "result.json")
    if case == "B":
        name, excerpt = annotation(run_id, paths)
        record("no_match", not comparisons and not rows, excerpt, name, "comparisons.tsv", "expression_evidence.tsv")
        record("status_skipped", result["status"] == "skipped", "实填 " + result["status"], "result.json")
    return run, details


def format_count(metric, group):
    count = metric["by_group"][group]
    return f"{count['met']}/{count['total']}"


def write_usage_tables(runs, usage):
    write_table("usage-runs.tsv",
                ("场次", "组别", "区组", "题型", "重复", *(label if k != "duration_ms" else "会话耗时（毫秒）"
                 for k, label in USAGE_FIELDS.items()), "metrics.json", "usage.json"),
                ([r["id"], GROUPS[r["group"]], r["usage"]["block"], r["case"], r["repeat"],
                  *(r["usage"][k] for k in USAGE_FIELDS), r["usage"]["metrics_path"], r["usage"]["usage_path"]]
                 for r in runs))
    by_id = {r["id"]: r["usage"] for r in runs}
    labels = {**GROUPS, "tie": "持平"}
    pair_rows = []
    for p in usage["pairs"]:
        s, c = by_id[p["with_skill"]], by_id[p["without_skill_checklist"]]
        pair_rows.append([p["block"], p["case"], p["repeat"], p["with_skill"], p["without_skill_checklist"],
                          s["total_tokens"], c["total_tokens"], labels[p["lower_total_tokens"]],
                          s["duration_ms"], c["duration_ms"], labels[p["lower_duration_ms"]]])
    write_table("usage-pairs.tsv", ("区组", "题型", "重复", "有skill场次", "无skill（附交付清单）场次",
                "有skill总token", "无skill（附交付清单）总token", "总token较少组",
                "有skill耗时（毫秒）", "无skill（附交付清单）耗时（毫秒）", "耗时较短组"), pair_rows)


def usage_markdown(runs, usage):
    lines = ["## 会话用量与耗时", "", *USAGE_NOTES, "",
             "| 指标 | 有skill合计 | 无skill（附交付清单）合计 | 合计相对变化 | 有skill单场中位数 | 无skill（附交付清单）单场中位数 |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for key, label in USAGE_FIELDS.items():
        s, c = [usage["by_group"][group] for group in GROUPS]
        values = [s["totals"][key], c["totals"][key], s["medians"][key], c["medians"][key]]
        if key == "duration_ms":
            label += "（秒）"
            values = [v / 1000 for v in values]
        cells = [f"{v:,.4f}".rstrip("0").rstrip(".") for v in values]
        pct = usage["total_change_pct_vs_checklist"][key]
        cells.insert(2, f"{pct:+.2f}%" if pct is not None else "分母为零")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    tc, dc = usage["pair_counts"]["total_tokens"], usage["pair_counts"]["duration_ms"]
    lines += ["", f"按原区组配对，同题同次共 {len(usage['pairs'])} 对。有skill总 token 较少 {tc['with_skill']} 对，"
              f"无skill（附交付清单）较少 {tc['without_skill_checklist']} 对，持平 {tc['tie']} 对。"
              f"有skill耗时较短 {dc['with_skill']} 对，无skill（附交付清单）较短 {dc['without_skill_checklist']} 对，持平 {dc['tie']} 对。",
              "", "| 题型／重复 | 有skill场次与原始记录 | 总 token | 耗时（秒） | 无skill（附交付清单）场次与原始记录 | 总 token | 耗时（秒） |",
              "| --- | --- | ---: | ---: | --- | ---: | ---: |"]
    by_id = {r["id"]: r["usage"] for r in runs}
    for p in usage["pairs"]:
        cells = [f"{p['case']}／{p['repeat']}"]
        for group in GROUPS:
            run_id = p[group]
            row = by_id[run_id]
            cells += [f"[{run_id}]({run_id}/usage.json)", f"{row['total_tokens']:,}", f"{row['duration_ms'] / 1000:.3f}"]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "逐场输入、缓存、输出和两份计量原件可从[各场用量](usage-runs.tsv)查到。[区组对照表](usage-pairs.tsv)列出同题同次的两场实测值。"]
    return lines


def write_outputs(runs, measurements):
    metrics = []
    for key, (label, cases, note) in METRICS.items():
        metric = {"id": key, "label": label, "cases": list(cases), "note": note, "unit": "场",
                  "kind": "observed_status" if key.startswith("status_") else "course_result", "by_group": {}}
        for group in GROUPS:
            applicable = [r["checks"][key]["met"] for r in runs if r["group"] == group and r["case"] in cases]
            metric["by_group"][group] = {"met": sum(applicable), "total": len(applicable)}
        metrics.append(metric)
    groups = [{"id": g, "label": label, "runs": sum(r["group"] == g for r in runs)} for g, label in GROUPS.items()]
    cases = [{"id": c, "label": label, "question": question, "repeats_per_group": sum(p[0] == c for p in PAIRS)}
             for c, (label, question) in CASES.items()]
    counts = {group: {case: dict(Counter(r["status"] for r in runs if r["case"] == case and r["group"] == group))
                      for case in CASES} for group in GROUPS}
    notes = [
        "每组包含十场已完成的独立 Codex 会话。四种题分别重复三、二、三、二次，两组使用相同题目与本地数据。",
        "每项分母为实际适用的场次。同一题不同场使用相同数据，这些次数只描述本次四种提问。",
        "每场结合答复及交付物核对。实际表达查询均少于十条；A 题每场核查八个基因与比较组合，C 题每场核查一个。B、D 题没有需核查的基因数值。",
        "GSE54456 的样本数是 92/82，GSE14905 是 33/21。资料中的 data/ 对应项目 .agents/skills/omics-validation/data/。",
        "T019 只列 GSE54456，遗漏 GSE14905。已列 GSE54456 的比较、组织、分组、样本数和出处均可核对。",
        "T022 可按比较 ID 和基因在其列出的 Expression Atlas 数据与本地统计表中回查表达数值。部分提交在分组描述中写明皮肤。",
        "report.md 的课程要求包括表达证据、数据来源和分析局限。A、C 题报告给出适用研究、表达结论与解释边界；D 题报告说明候选、来源及本轮查询范围。B 题报告说明仅有皮肤数据或没有匹配比较，结合答复可确认牙龈与 IL6 的限定。",
        "T026 的报告正确列出 IL6 在两项研究中的相反方向，但写道可确定“研究间存在显著差异”。发布的校正 P 分别检验每项研究中的病灶与对照，据此无法判定两项研究之间的差异显著。",
        "A 题两组均区分基因无记录、校正 P 缺失与未显著。无skill（附交付清单）的 T003、T022 在 JSON 填 success，T026 填 partial。有skill的三场填 partial。",
        "B 题四场均如实报告没有牙龈比较。无skill（附交付清单）的 T018 在 JSON 填 success，其余三场填 skipped。",
        "二十份 JSON 均含课程示例的七项字段。有skill的十份 artifacts 为对象，无skill（附交付清单）的十份为数组。T003 的 evidence 为字符串，其余十九份为数组。",
    ]
    usage = summarize_usage(runs)
    summary = {"title": "skill消融", "design_note": DESIGN_NOTE, "model": "gpt-5.6-luna",
               "reasoning_effort": "medium", "groups": groups, "cases": cases, "metrics": metrics,
               "runs": runs, "status_counts": counts, "notes": notes, "usage": usage}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_table("runs.tsv", ("场次", "组别", "题型", "重复", "答复", *REQUIRED, "其他交付物", "JSON状态"),
                ([r["id"], GROUPS[r["group"]], r["case"], r["repeat"], r["answer"],
                  *(r["files"].get(k, "") for k in REQUIRED), "|".join(r["extra_files"]), r["status"]] for r in runs))
    write_table("course-checks.tsv", ("场次", "组别", "题型", "核查项", "结果", "核查记录", "提交依据（项目相对路径）"),
                ([r["id"], GROUPS[r["group"]], r["case"], METRICS[k][0],
                  r["status"] if k.startswith("status_") else "符合" if check["met"] else "遗漏或不符",
                  check["note"], "|".join(check["evidence"])] for r in runs for k, check in r["checks"].items()))
    write_table("expression-checks.tsv", ("场次", "组别", "题型", "比较", "基因", "发布log2FC", "发布校正P",
                "提交log2FC", "提交校正P", "提交方向", "提交状态", "提交表达表", "本地发布表"), measurements)
    write_usage_tables(runs, usage)
    doc = ["# skill消融", "",
           "按《网络药理学Skill课程大作业》的通用结构化接口和第四组要求，复查已完成的二十场提交。"
           "两组都使用 Codex 的 gpt-5.6-luna、medium 推理强度及同一套离线数据。", "",
           DESIGN_NOTE, "",
           "四份文件分别为 `result.json`（运行状态、结果与证据索引）、`comparisons.tsv`（研究、比较、组织、分组、样本量和来源）、"
           "`expression_evidence.tsv`（各基因的效应量、校正 P、方向、显著或缺失状态及依据）与 `report.md`（科研结论、证据出处及分析局限）。"
           "可查阅[附给对照组的交付清单原文](checklist.md)。", "",
           "| 题型 | 原题 | 每组场次 |", "| --- | --- | ---: |"]
    doc += [f"| {c['id']} | {c['question']} | {c['repeats_per_group']} |" for c in cases]
    doc.extend(["", "## 课程要求逐项核查", "", "| 课程相关内容 | 适用题型 | 有skill | 无skill（附交付清单） |",
                "| --- | --- | ---: | ---: |"])
    doc += [f"| {m['label']} | {'、'.join(m['cases'])} | {format_count(m, 'with_skill')} | {format_count(m, 'without_skill_checklist')} |"
            for m in metrics if m["kind"] == "course_result"]
    doc.extend(["", "## 结构化状态记录", "",
                "课程将 partial 解释为部分结果，将 skipped 解释为条件不满足而跳过。各题实填状态如下。", "",
                "| 题型 | 有skill | 无skill（附交付清单） |", "| --- | --- | --- |"])
    for c in CASES:
        cells = ["、".join(f"{k} × {n}" for k, n in counts[g][c].items()) for g in GROUPS]
        doc.append(f"| {c} | {' | '.join(cells)} |")
    doc.extend(["", *usage_markdown(runs, usage), "", "## 科研与交付核查记录", ""] + [f"- {n}" for n in notes[1:]] + ["",
        "可从[参与场次](runs.tsv)找到每份原答复和交付物，按[逐项核查](course-checks.tsv)核对对应结论。"
        "[表达明细](expression-checks.tsv)逐项并列提交值和 Atlas 发布值。空格或 NA 随相应的缺失状态解释。"
        "表内文件路径从项目根目录起算。", "",
        "研究元数据来自[本地目录](../../.agents/skills/omics-validation/data/catalog_replication.json)，"
        "用各研究的 configuration 和 SDRF 核查比较、组织与唯一样本数，按比较 ID 和基因在[发布表](../../.agents/skills/omics-validation/data/raw/)核查已有校正 P 与效应量。", "",
        "在项目根目录运行 `python tools/summarize_luna_course.py`，即可从本目录二十场的答复、交付物、计量记录与项目内的 Atlas 数据重建汇总和明细。", ""])
    (OUT / "README.md").write_text("\n".join(doc), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import-from", type=Path, help="Import selected answers, submissions, metrics.json and usage.json from an existing run archive")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    runs, measurements = [], []
    reference = local_reference()
    for case, repeat, skill, checklist in PAIRS:
        for group, run_id in zip(GROUPS, (skill, checklist)):
            if args.import_from:
                import_files(args.import_from, run_id)
            run, details = examine(run_id, group, case, repeat, reference)
            run["usage"] = read_usage(run)
            runs.append(run)
            for detail in details:
                study, _ = reference[detail[0]]
                measurements.append([run_id, GROUPS[group], case, *detail, run["files"]["expression_evidence.tsv"],
                                     project_path(DATA / study["raw_file"])])
    write_outputs(sorted(runs, key=lambda r: r["id"]), sorted(measurements))
    print(f"{len(runs)} submissions; {len(measurements)} gene/comparison records; {project_path(OUT)}")


if __name__ == "__main__":
    main()
