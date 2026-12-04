"""Add one curated cross-platform psoriasis comparison without altering the baseline.

All statistics are taken from the same upstream Atlas analytics table. Ambiguous
gene/probe relationships are retained in an exclusion ledger rather than selected
by effect size or significance. No p-value is recalculated on the target subset.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

from .storage import ROOT, digest, local_file, read_json, read_tsv, write_json, write_tsv

ACCESSION = "E-GEOD-14905"
CONTRAST = "g3_g1"
COMPARABILITY_GROUP = "psoriasis_lesional_skin_vs_healthy"
BASE_URL = f"https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/{ACCESSION}/"
ANALYTICS = f"{ACCESSION}_A-AFFY-44-analytics.tsv"
ATLAS_FILES = [ANALYTICS, f"{ACCESSION}-configuration.xml",
               f"{ACCESSION}.condensed-sdrf.tsv", f"{ACCESSION}.sdrf.txt",
               f"{ACCESSION}-analysis-methods.tsv", f"{ACCESSION}.idf.txt"]
FAQ = "https://ebi-gene-expression-group.github.io/atlas-faqs/atlas-faqs.html"
URLS = {name: BASE_URL + name for name in ATLAS_FILES}
URLS.update({
    "GSE14905-series.txt": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE14905&targ=self&form=text&view=full",
    "GSE54456-series.txt": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE54456&targ=self&form=text&view=full",
    "atlas-faq-replication.html": FAQ,
})


def fetch_replication(data_dir=ROOT / "data", refresh=False):
    """Fetch and checksum the new evidence, preserving the original baseline files."""
    data_dir = Path(data_dir)
    raw = data_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    manifest_path = raw / "manifest_replication.json"
    old = {r["file"]: r for r in read_json(manifest_path)} if manifest_path.exists() else {}
    records = []
    for name, url in URLS.items():
        dest = raw / name
        if dest.exists() and name in old and not refresh:
            if digest(dest) != old[name]["sha256"]:
                raise ValueError(f"Replication cache checksum mismatch: {name}; inspect or explicitly refresh")
            records.append(old[name])
            continue
        request = urllib.request.Request(url, headers={"User-Agent": "omics-coursework/2.0 (public-data coursework)"})
        with urllib.request.urlopen(request, timeout=60) as response:
            content = response.read()
            modified = response.headers.get("Last-Modified")
            final_url = response.url
        if not content or (not name.endswith(".html") and content.lstrip().lower().startswith((b"<!doctype html", b"<html"))):
            raise ValueError(f"Empty data or unexpected HTML: {name}")
        temporary = dest.with_suffix(dest.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(dest)
        records.append({"file": name, "url": url, "resolved_url": final_url,
                        "sha256": digest(dest), "bytes": len(content),
                        "last_modified": modified, "retrieved_at": datetime.now(timezone.utc).isoformat()})
    write_json(manifest_path, records)
    return build_replication_catalog(data_dir)


def _verify_raw(data_dir):
    raw = data_dir / "raw"
    manifest = {r["file"]: r for r in read_json(raw / "manifest_replication.json")}
    for name in URLS:
        if name not in manifest or digest(raw / name) != manifest[name]["sha256"]:
            raise ValueError(f"Replication raw cache checksum mismatch: {name}")
    return raw, manifest


def _groups(raw):
    config = ET.parse(raw / f"{ACCESSION}-configuration.xml").getroot()
    if config.get("experimentType") != "microarray_1colour_mrna_differential":
        raise ValueError("The replication adapter requires the curated bulk microarray experiment")
    contrast = config.find(f"./analytics/contrasts/contrast[@id='{CONTRAST}']")
    if contrast is None or contrast.findtext("name") != "'lesional; psoriasis' vs 'normal'":
        raise ValueError("Upstream contrast definition changed; manual curation is required")
    if contrast.findtext("test_assay_group") != "g1" or contrast.findtext("reference_assay_group") != "g3":
        raise ValueError("Upstream contrast orientation changed")
    groups = {g.get("id"): g for g in config.findall("./analytics/assay_groups/assay_group")}
    sdrf = read_tsv(raw / f"{ACCESSION}.sdrf.txt")
    assay_map = {}
    for row in sdrf:
        assay = row["Hybridization Name"]
        if assay in assay_map:
            raise ValueError(f"Duplicate hybridization in SDRF: {assay}")
        assay_map[assay] = row
    selected, counts = {}, {}
    for group_id, disease, phenotype, expected_n in [("g1", "psoriasis", "lesional", 33),
                                                    ("g3", "normal", "non-lesional", 21)]:
        assays = [a.text for a in groups[group_id].findall("assay")]
        if len(assays) != len(set(assays)):
            raise ValueError("Repeated array in contrast group")
        rows = [assay_map[a] for a in assays]
        for row in rows:
            required = {"Characteristics[organism]": "Homo sapiens", "Characteristics[organism part]": "skin",
                        "Characteristics[disease]": disease, "Characteristics[clinical information]": phenotype,
                        "Array Design REF": "A-AFFY-44"}
            if any(row[k] != value for k, value in required.items()):
                raise ValueError("SDRF sample does not match the curated comparison")
        samples = {r["Source Name"] for r in rows}
        if len(samples) != expected_n or len(rows) != expected_n:
            raise ValueError("Upstream sample counts changed; manual curation is required")
        selected[group_id] = rows
        counts[group_id] = {"samples": len(samples), "assays": len(rows)}
    if {r["Source Name"] for r in selected["g1"]} & {r["Source Name"] for r in selected["g3"]}:
        raise ValueError("The case and healthy control groups share a sample")
    return contrast, groups, counts, selected


def _normalize_measurements(rows):
    """Return unique measurements and an auditable ledger for every excluded gene."""
    gene_rows = defaultdict(list)
    probe_genes = defaultdict(set)
    for source_row, row in enumerate(rows, 2):
        gene_rows[row["Gene ID"]].append((source_row, row))
        probe_genes[row["Design Element"]].add(row["Gene ID"])
    excluded, normalized = [], []
    for gene_id, records in gene_rows.items():
        reasons = []
        if len(records) != 1:
            reasons.append("multiple_rows_or_probes_for_gene")
        if any(len(probe_genes[r["Design Element"]]) != 1 for _, r in records):
            reasons.append("probe_maps_to_multiple_genes")
        if not gene_id or any(not r["Design Element"] for _, r in records):
            reasons.append("missing_gene_or_probe_identifier")
        if reasons:
            excluded.append({"gene_id": gene_id, "gene_symbol": records[0][1]["Gene Name"],
                             "reason": ";".join(reasons),
                             "probe_ids": sorted({r["Design Element"] for _, r in records}),
                             "source_rows": [n for n, _ in records]})
            continue
        source_row, row = records[0]
        normalized.append({"gene_id": gene_id, "gene_symbol": row["Gene Name"],
                           "log2fc": row[f"{CONTRAST}.log2foldchange"],
                           "adjusted_p": row[f"{CONTRAST}.p-value"],
                           "source_row": source_row, "design_element": row["Design Element"]})
    return normalized, excluded


def build_replication_catalog(data_dir=ROOT / "data"):
    """Build catalog_replication.json from verified snapshots; keep catalog.json intact."""
    data_dir = Path(data_dir)
    raw, manifest = _verify_raw(data_dir)
    baseline_catalog = read_json(data_dir / "catalog.json")
    baseline = deepcopy(next(c for c in baseline_catalog["comparisons"] if c["id"] == "E-GEOD-54456:g2_g1"))
    for key, hash_key in [("raw_file", "raw_sha256"), ("results_file", "results_sha256")]:
        if digest(local_file(data_dir, baseline[key])) != baseline[hash_key]:
            raise ValueError(f"Baseline file checksum mismatch: {baseline[key]}")
    contrast, groups, counts, selected = _groups(raw)
    methods = (raw / f"{ACCESSION}-analysis-methods.tsv").read_text(encoding="utf-8")
    if "limma" not in methods or "Benjamini & Hochberg" not in methods:
        raise ValueError("Upstream statistics method changed; adjusted P provenance needs review")
    geo_texts = {a: (raw / f"{a}-series.txt").read_text(encoding="utf-8") for a in ["GSE14905", "GSE54456"]}
    for a, text in geo_texts.items():
        if f"^SERIES = {a}" not in text:
            raise ValueError(f"Invalid GEO series snapshot: {a}")
    geo_samples = {a: set(re.findall(r"!Series_sample_id = (GSM\d+)", t)) for a, t in geo_texts.items()}
    if not all(geo_samples.values()) or geo_samples["GSE14905"] & geo_samples["GSE54456"]:
        raise ValueError("Missing GEO samples or overlap with the baseline study")
    atlas_samples = {re.search(r"GSM\d+", r["Source Name"])[0]
                     for rows in selected.values() for r in rows}
    if not atlas_samples.issubset(geo_samples["GSE14905"]):
        raise ValueError("Atlas selected samples are not all listed in the GEO registration")
    if "MedImmune" not in geo_texts["GSE14905"] or "University of Michigan" not in geo_texts["GSE54456"]:
        raise ValueError("Study registration changed; independence provenance requires review")
    rows = read_tsv(raw / ANALYTICS)
    normalized, excluded = _normalize_measurements(rows)
    result_file = f"{ACCESSION}_{CONTRAST}.tsv"
    excluded_file = f"{ACCESSION}_{CONTRAST}_excluded_measurements.json"
    write_tsv(data_dir / result_file, normalized,
              ["gene_id", "gene_symbol", "log2fc", "adjusted_p", "source_row", "design_element"])
    write_json(data_dir / excluded_file, excluded)
    record = manifest[ANALYTICS]
    comparison = {
        "id": f"{ACCESSION}:{CONTRAST}", "dataset_id": ACCESSION, "disease_id": "EFO:0000676",
        "species": "Homo sapiens", "tissue": "skin", "tissue_id": "UBERON:0000014",
        "assay": "bulk_microarray", "platform": "Affymetrix Human Genome U133 Plus 2.0 (GPL570 / A-AFFY-44)",
        "contrast": "disease_vs_control", "comparison_name": contrast.findtext("name"),
        "test_group": groups["g1"].get("label"), "reference_group": groups["g3"].get("label"),
        "disease_n": counts["g1"]["samples"], "control_n": counts["g3"]["samples"],
        "disease_runs": None, "control_runs": None,
        "disease_assays": counts["g1"]["assays"], "control_assays": counts["g3"]["assays"],
        "sample_count_basis": "unique SDRF Source Name / GEO GSM; one microarray per selected sample",
        "source": "Expression Atlas", "source_url": f"https://www.ebi.ac.uk/gxa/experiments/{ACCESSION}",
        "geo_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE14905",
        "publication_url": "https://pubmed.ncbi.nlm.nih.gov/18648529/",
        "results_url": record["url"], "source_version": record["last_modified"], "retrieved_at": record["retrieved_at"],
        "raw_file": "raw/" + ANALYTICS, "raw_sha256": record["sha256"],
        "results_file": result_file, "results_sha256": digest(data_dir / result_file), "gene_count": len(normalized),
        "excluded_file": excluded_file, "excluded_sha256": digest(data_dir / excluded_file),
        "excluded_gene_count": len(excluded), "raw_measurement_count": len(rows),
        "log2fc_definition": "test (psoriasis lesional skin) / reference (healthy normal skin)",
        "p_value_type": "adjusted", "adjustment_method": "Benjamini-Hochberg FDR (study analysis-methods.tsv)",
        "statistics_documentation": BASE_URL + f"{ACCESSION}-analysis-methods.tsv",
        "analysis_methods_file": f"raw/{ACCESSION}-analysis-methods.tsv", "methods": methods,
        "independent_study_id": "GSE14905", "comparability_group": COMPARABILITY_GROUP,
        "replication_eligible": True,
        "independence_basis": {
            "baseline_study": "GSE54456", "replication_study": "GSE14905",
            "baseline_publication": "PMID:24441097 (2014)", "replication_publication": "PMID:18648529 (2008)",
            "baseline_submitter_institution": "University of Michigan", "replication_submitter_institution": "MedImmune, LLC",
            "shared_geo_sample_accessions": 0,
            "geo_series_snapshots": ["raw/GSE54456-series.txt", "raw/GSE14905-series.txt"],
            "interpretation": "Separate registered studies, publications and recruiting contexts; no shared GEO sample accessions or documented reuse found. Public de-identified data do not establish person-level identity exhaustively."
        },
        "probe_handling": {
            "policy": "Exclude every gene with multiple analytics rows and every probe mapped to multiple genes; retain the upstream unique row unchanged otherwise.",
            "upstream_scope": "Atlas processed analytics; annotations and any upstream probe summarization are inherited. Uniqueness is assessed within this published table, not the raw array design.",
            "upstream_documentation": FAQ,
            "project_selection_by_effect_or_p": False,
        },
        "limitations": [
            "这是 bulk 微阵列与 bulk RNA-seq 的跨平台复核；两项研究的效应量尺度、检测灵敏度和统计方法不同，不合并表达矩阵或效应量。",
            "只使用病灶皮肤对健康人皮肤；同研究中的非病灶比较不计作独立研究。",
            "Atlas 标准表中的 log2FC 约保留一位小数；零值不能解释为确定无变化。",
            "保留上游已调整 P 值和 NA；不对查询子集重新校正，不从其他发布表拼接更精细的数值。",
            "重复基因或歧义探针关系全部记入排除表；未排除的测量仍继承 Atlas 处理和注释的局限。",
            "独立性基于研究登记、机构、论文与无重叠 GSM；公开脱敏登记无法穷尽证明受试者身份没有重合。",
        ]
    }
    baseline.update({"independent_study_id": "GSE54456", "comparability_group": COMPARABILITY_GROUP,
                     "replication_eligible": True, "publication_url": "https://pubmed.ncbi.nlm.nih.gov/24441097/"})
    catalog = {"version": "2.0", "scope": "人类皮肤 bulk 转录组；银屑病病灶对健康皮肤；RNA-seq baseline 加独立微阵列跨平台复核",
               "diseases": deepcopy(baseline_catalog["diseases"]), "comparisons": [baseline, comparison],
               "baseline_catalog": "catalog.json", "replication_mode": "cross_platform_directional_support",
               "statistics_policy": "Separate study-specific log2FC and adjusted P; no pooled effect size, pooled P, or target-subset multiple testing.",
               "manifest_file": "raw/manifest_replication.json"}
    write_json(data_dir / "catalog_replication.json", catalog)
    return catalog
