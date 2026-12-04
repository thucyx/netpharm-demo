"""Descriptive severity and paired treatment follow-up queries from GEO matrices."""
import argparse
import csv
import gzip
import json
import re
from pathlib import Path
from statistics import mean
from urllib.parse import urlencode
from urllib.request import urlopen

DATA = Path(__file__).resolve().parent / "data" / "trend"
STUDIES = {"severity": ("GSE78097", "GPL570"), "followup": ("GSE11903", "GPL571")}


ALIASES = {
    "银屑病": "psoriasis", "efo:0000676": "psoriasis",
    "类风湿关节炎": "rheumatoid arthritis", "类风湿性关节炎": "rheumatoid arthritis", "ra": "rheumatoid arthritis",
    "克罗恩病": "crohn's disease", "克隆病": "crohn's disease", "crohn disease": "crohn's disease",
    "crohn disease of intestine": "crohn's disease", "crohns disease": "crohn's disease", "cd": "crohn's disease",
    "溃疡性结肠炎": "ulcerative colitis", "uc": "ulcerative colitis",
}
# Study-specific title prefixes and visit suffixes are taken from GEO sample metadata.
COHORTS = {
    "rheumatoid arthritis": [("滑膜", "RTX", "GSE24742", " T0", " T12", "12", "rituximab")],
    "ulcerative colitis": [("结肠", "UC", "GSE16879", "_beforeT", "_afterT", "4-6", "infliximab")],
    "crohn's disease": [
        ("结肠", "CDc", "GSE16879", "_beforeT", "_afterT", "4-6", "infliximab"),
        ("回肠", "CDi", "GSE16879", "_beforeT", "_afterT", "4-6", "infliximab"),
    ],
}
TISSUES = {"滑膜组织":"滑膜","synovium":"滑膜","synovial tissue":"滑膜","关节滑膜":"滑膜",
           "结肠黏膜":"结肠","colon":"结肠","colonic mucosa":"结肠",
           "回肠黏膜":"回肠","ileum":"回肠","ileal mucosa":"回肠"}


def discover(disease):
    terms = f'("{disease}"[Title] OR "{disease}"[Description]) AND "Homo sapiens"[Organism] AND (severity OR severe OR longitudinal OR "time course" OR follow-up)'
    params = urlencode(dict(db="gds", term=terms, retmode="json", retmax=30))
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + params
    with urlopen(url, timeout=30) as response:
        ids = json.load(response)["esearchresult"]["idlist"]
    if not ids:
        return []
    params = urlencode(dict(db="gds", id=",".join(ids), retmode="json"))
    with urlopen("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + params, timeout=30) as response:
        records = json.load(response)["result"]
    return [{"study": records[i]["accession"], "title": records[i]["title"]} for i in ids
            if records.get(i, {}).get("accession", "").startswith("GSE")]


def analyze(mode, targets, cohort=None):
    study, platform = (cohort[2], "GPL570") if cohort else STUDIES[mode]
    probes = {}
    with gzip.open(DATA / (platform + ".tsv.gz"), "rt", encoding="utf-8") as handle:
        for probe, symbol in csv.reader(handle, delimiter="\t"):
            probes[probe] = symbol
    targets = list(dict.fromkeys(t.strip().upper() for t in targets))
    results = {t: [] for t in targets}
    with gzip.open(DATA / (study + ".gz"), "rt", encoding="latin1") as handle:
        for row in csv.reader(handle, delimiter="\t"):
            if not row:
                continue
            if row[0] == "!Sample_title":
                titles = row[1:]
                if cohort:
                    tissue, prefix, _, before, after, week, treatment = cohort
                    visits = set(titles)
                    pairs = [(t, t[:-len(before)] + after) for t in titles
                             if t.startswith(prefix) and t.endswith(before) and t[:-len(before)] + after in visits]
                    if not pairs or len(visits) != len(titles):
                        raise ValueError("无法唯一配对样本")
            symbol = probes.get(row[0])
            if symbol not in results:
                continue
            samples = dict(zip(titles, map(float, row[1:])))
            if cohort:
                changes = [samples[end] - samples[start] for start, end in pairs]
                summary = {week: dict(pairs=len(changes), mean_change=mean(changes))}
            elif mode == "severity":
                groups = [[v for title, v in samples.items() if label in title]
                          for label in ("Mild psoriasis", "Severe psoriasis")]
                mild, severe = map(mean, groups)
                summary = dict(mild_n=len(groups[0]), severe_n=len(groups[1]), mild_mean=mild,
                               severe_mean=severe, severe_minus_mild=severe-mild)
            else:
                baseline = {title.split("_")[0]: v for title, v in samples.items() if title.endswith("_LS_Time0")}
                summary = {}
                for week in (1, 2, 4, 12):
                    differences = [samples[f"{patient}_LS_Wk{week}"]-v for patient,v in baseline.items()
                                   if f"{patient}_LS_Wk{week}" in samples]
                    summary[str(week)] = dict(pairs=len(differences), mean_change=mean(differences) if differences else None)
            results[symbol].append(dict(probe=row[0], values=summary))
    return dict(**(dict(tissue=tissue, treatment=treatment, followup_weeks=week, paired_samples=pairs) if cohort else {}), study=study, source="https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc="+study,
                measure="processed expression, descriptive differences", results=results,
                missing=[g for g, rows in results.items() if not rows])


def main(argv):
    parser = argparse.ArgumentParser(description="疾病严重程度与治疗随访表达证据")
    parser.add_argument("--mode", choices=["discover", *STUDIES], required=True)
    parser.add_argument("--disease", required=True)
    parser.add_argument("--tissue")
    parser.add_argument("--targets", nargs="+")
    parser.add_argument("--output", type=Path)
    a = parser.parse_args(argv)
    name = a.disease.strip().lower().replace("’", "'")
    disease = ALIASES.get(name, name)
    tissue = (a.tissue or "").strip().lower()
    tissue = TISSUES.get(tissue, tissue)
    if a.mode == "discover":
        if a.tissue:
            parser.error("在线初筛使用疾病英文名；组织需在候选研究的样本表中核对")
        result = dict(candidates=discover(disease))
    elif not a.targets:
        parser.error("请提供 --targets")
    elif disease in COHORTS:
        cohorts = [c for c in COHORTS[disease] if not tissue or tissue == c[0]]
        if a.mode != "followup" or not cohorts:
            result = dict(status="skipped", reason="该疾病、组织和模式组合没有已核验队列")
        else:
            result = dict(disease=disease, cohorts=[analyze(a.mode, a.targets, c) for c in cohorts])
    elif disease == "psoriasis" and tissue in {"", "皮肤", "皮损", "skin"}:
        result = analyze(a.mode, a.targets)
    else:
        result = dict(status="skipped", reason="当前目录没有该疾病和组织组合")
    body = json.dumps(result, ensure_ascii=False, indent=2)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(body, encoding="utf-8")
    print(body)

