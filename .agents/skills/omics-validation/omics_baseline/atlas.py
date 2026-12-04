"""经人工确认的 Atlas 数据集适配器；获取原文件并建立可离线查询的目录。"""
import csv
from datetime import datetime, timezone
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

from .storage import ROOT, digest, read_json, read_tsv, write_json, write_tsv

ACCESSION = "E-GEOD-54456"
BASE_URL = f"https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/{ACCESSION}/"
FILES = [f"{ACCESSION}-analytics.tsv", f"{ACCESSION}-configuration.xml",
         f"{ACCESSION}.condensed-sdrf.tsv", f"{ACCESSION}.sdrf.txt",
         f"{ACCESSION}-analysis-methods.tsv", f"{ACCESSION}.idf.txt"]
FAQ = "https://ebi-gene-expression-group.github.io/atlas-faqs/atlas-faqs.html"


def fetch(data_dir=ROOT / "data", refresh=False):
    """已有文件校验后复用；刷新先下载到临时文件，成功才替换。"""
    raw = Path(data_dir) / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    manifest_path = raw / "manifest.json"
    old = {r["file"]: r for r in read_json(manifest_path)} if manifest_path.exists() else {}
    records = []
    for name in FILES:
        dest = raw / name
        if dest.exists() and name in old and not refresh:
            if digest(dest) != old[name]["sha256"]:
                raise ValueError(f"缓存校验失败：{name}；请检查文件或显式 --refresh")
            records.append(old[name])
            continue
        request = urllib.request.Request(BASE_URL + name, headers={"User-Agent": "omics-baseline/1.0 (course project)"})
        with urllib.request.urlopen(request, timeout=60) as response:
            content = response.read()
            modified = response.headers.get("Last-Modified")
        if not content or content.lstrip().lower().startswith(b"<!doctype html"):
            raise ValueError(f"下载返回空文件或 HTML：{name}")
        temporary = dest.with_suffix(dest.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(dest)
        records.append({"file": name, "url": BASE_URL + name, "sha256": digest(dest),
                        "bytes": len(content), "last_modified": modified,
                        "retrieved_at": datetime.now(timezone.utc).isoformat()})
    write_json(manifest_path, records)
    return build_catalog(data_dir)


def build_catalog(data_dir=ROOT / "data"):
    """目录内容来自 XML/SDRF；对本适配器支持的研究条件做显式断言。"""
    data_dir = Path(data_dir)
    raw = data_dir / "raw"
    manifest = {r["file"]: r for r in read_json(raw / "manifest.json")}
    for name in FILES:
        if digest(raw / name) != manifest[name]["sha256"]:
            raise ValueError(f"原始缓存校验失败：{name}")
    config = ET.parse(raw / f"{ACCESSION}-configuration.xml").getroot()
    if config.get("experimentType") != "rnaseq_mrna_differential":
        raise ValueError("仅接入 bulk mRNA RNA-seq 差异比较")
    contrast = config.find("./analytics/contrasts/contrast")
    if contrast is None or contrast.get("id") != "g2_g1":
        raise ValueError("上游比较结构发生变化，需要重新核查")
    test_id = contrast.findtext("test_assay_group")
    ref_id = contrast.findtext("reference_assay_group")
    groups = {g.get("id"): g for g in config.findall("./analytics/assay_groups/assay_group")}
    sdrf = read_tsv(raw / f"{ACCESSION}.sdrf.txt")
    run_map = {}
    for row in sdrf:
        run = row["Comment[ENA_RUN]"]
        if run in run_map:
            raise ValueError(f"SDRF 测序记录重复：{run}")
        run_map[run] = row
    counts = {}
    for group_id, disease, phenotype in [(test_id, "psoriasis", "lesional skin"), (ref_id, "normal", "normal")]:
        runs = [a.text for a in groups[group_id].findall("assay")]
        if len(runs) != len(set(runs)):
            raise ValueError("比较组包含重复测序记录")
        rows = [run_map[run] for run in runs]
        for row in rows:
            expected = {"Characteristics[organism]": "Homo sapiens", "Characteristics[organism part]": "skin",
                        "Characteristics[disease]": disease, "Characteristics[phenotype]": phenotype}
            if any(row[k] != value for k, value in expected.items()):
                raise ValueError("研究条件与适配器登记不一致，需要重新核查")
        counts[group_id] = (len({r["Assay Name"] for r in rows}), len(runs))
    # 标准 analytics 是唯一统计来源。不得把另一发布文件的 FC 与这里的 P 值拼接。
    source_name = f"{ACCESSION}-analytics.tsv"
    rows = read_tsv(raw / source_name)
    seen, normalized = set(), []
    for line_number, row in enumerate(rows, 2):
        gene_id = row["Gene ID"]
        if gene_id in seen:
            raise ValueError(f"差异结果存在重复基因 ID：{gene_id}")
        seen.add(gene_id)
        normalized.append({"gene_id": gene_id, "gene_symbol": row["Gene Name"],
                           "log2fc": row["g2_g1.log2foldchange"], "adjusted_p": row["g2_g1.p-value"],
                           "source_row": line_number})
    result_file = f"{ACCESSION}_g2_g1.tsv"
    write_tsv(data_dir / result_file, normalized, ["gene_id", "gene_symbol", "log2fc", "adjusted_p", "source_row"])
    record = manifest[source_name]
    comparison = {
        "id": f"{ACCESSION}:g2_g1", "dataset_id": ACCESSION, "disease_id": "EFO:0000676",
        "species": "Homo sapiens", "tissue": "skin", "tissue_id": "UBERON:0000014", "assay": "bulk_rna_seq",
        "contrast": "disease_vs_control", "comparison_name": contrast.findtext("name"),
        "test_group": groups[test_id].get("label"), "reference_group": groups[ref_id].get("label"),
        "disease_n": counts[test_id][0], "control_n": counts[ref_id][0],
        "disease_runs": counts[test_id][1], "control_runs": counts[ref_id][1],
        "sample_count_basis": "unique SDRF Assay Name (GSM); not sequencing runs",
        "source": "Expression Atlas", "source_url": f"https://www.ebi.ac.uk/gxa/experiments/{ACCESSION}",
        "geo_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE54456",
        "results_url": record["url"], "source_version": record["last_modified"], "retrieved_at": record["retrieved_at"],
        "raw_file": "raw/" + source_name, "raw_sha256": record["sha256"],
        "results_file": result_file, "results_sha256": digest(data_dir / result_file), "gene_count": len(normalized),
        "log2fc_definition": "test (psoriasis lesional skin) / reference (normal skin)",
        "p_value_type": "adjusted", "adjustment_method": "Benjamini-Hochberg FDR (Atlas FAQ)",
        "statistics_documentation": FAQ + "#where-do-the-p-values-come-from",
        "analysis_methods_file": f"raw/{ACCESSION}-analysis-methods.tsv",
        "methods": (raw / f"{ACCESSION}-analysis-methods.tsv").read_text(encoding="utf-8"),
        "limitations": ["使用 Atlas 标准 analytics 发布值；log2FC 已取整到约一位小数，零值不能证明生物学无变化。",
                        "95/84 条测序记录对应 92/82 个 GSM 样本；本程序不重新建模技术重复或样本协变量。",
                        "来源统计方法以该研究 analysis-methods 文件为准（DESeq2 1.10.1），不使用 FAQ 的旧通用 DESeq 描述。"]}
    catalog = {"version": "1.0", "scope": "人类 bulk RNA-seq；银屑病皮肤；一个已核查疾病对照比较",
               "diseases": [{"id": "EFO:0000676", "name": "psoriasis", "aliases": ["银屑病", "牛皮癣", "EFO_0000676", "http://www.ebi.ac.uk/efo/EFO_0000676"]}],
               "comparisons": [comparison]}
    write_json(data_dir / "catalog.json", catalog)
    return catalog
