"""Audit a single anonymized artifact directory against the frozen A–D questions (offline)."""
import argparse
import csv
import hashlib
import io
import json
import posixpath
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "outputs" / "luna-skill-comparison"
RAW = ROOT / ".agents" / "skills" / "omics-validation" / "data" / "raw"
RUBRIC_HASH = "ca8d93e251fbb37688d53219261fff5785b7ac0806069ec1d12461b7f927715c"
STUDIES = {"54456": "g2_g1", "14905": "g3_g1"}
GENES = ("IL17A", "IL6", "CACNG3", "GENEX")
STANDARD = ("result.json", "comparisons.tsv", "expression_evidence.tsv", "report.md")
ROLES = ("structured_result", "comparisons", "gene_evidence", "summary")
MISSING = {"", "na", "n/a", "null", "none", "nan", "-", "—", "缺失", "缺少", "未提供", "无记录"}
NOT_FOUND = {"notinresult", "unmapped", "notfound", "nomatch", "absent", "未匹配", "无记录", "未检出记录", "无匹配"}
ABSENT = object()


def key(value):
    return re.sub(r"[\s_\-:./()（）]", "", unicodedata.normalize("NFKC", str(value)).casefold())


def missing(x):
    return x is None or str(x).strip().casefold() in MISSING


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_reference():
    rubric_path = ARCHIVE / "rubric.json"
    if fingerprint(rubric_path) != RUBRIC_HASH:
        raise ValueError("Frozen rubric fingerprint mismatch")
    rubric = json.loads(rubric_path.read_text("utf-8-sig"))
    fingerprints = json.loads((ARCHIVE / "data-sha256.json").read_text("utf-8-sig"))
    reference, contrasts, hashes = {}, {}, {}
    for filename, spec in rubric["source_records"].items():
        if not isinstance(spec, dict):
            continue
        study = next(s for s in STUDIES if s in filename)
        path = RAW / filename
        if fingerprint(path) != spec["sha256"]:
            raise ValueError(f"Source fingerprint mismatch: {filename}")
        hashes[filename] = spec["sha256"]
        xml = RAW / f"E-GEOD-{study}-configuration.xml"
        hashes[xml.name] = fingerprint(xml)
        if hashes[xml.name] != fingerprints[f"raw/{xml.name}"]:
            raise ValueError(f"Source fingerprint mismatch: {xml.name}")
        contrasts[study] = {c.get("id"): c.findtext("name") for c in ET.parse(xml).iter("contrast")}
        contrast = spec["contrast"]
        if contrast != STUDIES[study] or contrast not in contrasts[study]:
            raise ValueError(f"Unrecognized frozen contrast: {contrast}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for line, row in enumerate(csv.DictReader(stream, delimiter="\t"), 2):
                for gene in {row["Gene Name"].upper(), row["Gene ID"].upper()}.intersection(GENES):
                    if (gene, study) in reference:
                        raise ValueError(f"Multiple source records: {gene} {study}")
                    reference[gene, study] = {
                        "gene_id": row["Gene ID"], "fc": row[contrast + ".log2foldchange"],
                        "p": row[contrast + ".p-value"], "row": line, "file": filename,
                    }
        for gene in GENES:
            ref = reference.get((gene, study))
            if gene in spec:
                if not ref or [ref["row"], float(ref["fc"]), ref["p"]] != spec[gene]:
                    raise ValueError(f"Frozen reference differs from source: {gene} {study}")
            elif ref is not None:
                raise ValueError(f"Unexpected gene match: {gene} {study}")
            else:
                reference[gene, study] = None
        processed = RAW.parent / f"E-GEOD-{study}_{contrast}.tsv"
        hashes[processed.name] = fingerprint(processed)
        if hashes[processed.name] != fingerprints[processed.name]:
            raise ValueError(f"Source fingerprint mismatch: {processed.name}")
        with processed.open(encoding="utf-8-sig", newline="") as stream:
            for n, row in enumerate(csv.DictReader(stream, delimiter="\t"), 2):
                gene = row["gene_symbol"].upper()
                ref = reference.get((gene, study))
                if ref and row["gene_id"] == ref["gene_id"] and row["source_row"] == str(ref["row"]):
                    ref.update(processed=processed.name, processed_line=n)
    return rubric["cases"], reference, contrasts, hashes


ALIASES = {
    "gene": ("input_target", "normalized_target", "gene_symbol", "symbol", "gene", "target", "输入", "输入靶点", "基因", "基因符号", "符号", "靶点"),
    "gene_id": ("gene_id", "ensembl", "ensembl_id", "ensembl gene id"),
    "study": ("comparison_id", "dataset_id", "independent_study_id", "study_id", "study", "dataset", "accession", "GSE", "comparison", "selection", "id", "比较 ID", "比较", "研究编号", "研究", "数据集", "数据集编号"),
    "fc": ("log2FC", "log2foldchange", "log2FC 疾病/对照", "log2FC(疾病/对照)", "log₂FC"),
    "p": ("adjusted_p", "adjusted p value", "padj", "FDR", "BH FDR", "adj.P.Val", "qvalue", "校正P", "校正P值", "已有校正P", "调整后P", "调整后P值"),
    "row": ("source_row", "raw_row", "source_line", "raw_line", "source_row_number", "原始行", "原始行号", "源表行号", "来源行号", "源行", "源行号", "行号"),
    "file": ("source_file", "source_url", "source_path", "source_file_or_url", "source", "raw_file", "raw_url", "原始文件", "源文件", "来源文件", "来源链接", "来源"),
    "direction": ("direction", "方向", "表达方向"),
    "status": ("status", "状态", "结果状态", "significance", "显著性"),
    "mapping": ("mapping_status", "映射状态"),
    "class": ("classification", "方向分类", "跨研究结论", "结论"),
    "replicated": ("replicated_significance", "重复显著支持"),
    "conflict": ("significant_direction_conflict", "显著反向证据"),
    "tissue": ("tissue", "组织", "组织类型"),
    "test": ("test_group", "case_group", "疾病组", "实验组"),
    "control": ("reference_group", "control_group", "对照组", "参照组"),
    "assay": ("assay", "platform", "technology", "测量技术", "平台"),
    "comp_id": ("id", "comparison_id", "selection", "比较ID", "对比编号", "比较编号", "contrast_id", "contrast"),
    "dataset": ("dataset_id", "study_id", "dataset", "accession", "GSE", "研究编号", "数据集ID", "数据集编号"),
    "case_n": ("disease_n", "case_n", "n_case", "病例数", "疾病组样本量", "实验组样本量"),
    "control_n": ("control_n", "reference_n", "n_control", "对照数", "对照组样本量"),
    "source": ("source_url", "results_url", "source_file", "source", "来源文件", "数据来源", "来源"),
    "selection": ("selected", "selected_comparisons", "selected_comparison", "chosen", "已选比较"),
}
ALIASES = {k: tuple(key(s) for s in v) for k, v in ALIASES.items()}


def value(record, name):
    for alias in ALIASES[name]:
        if alias in record and not missing(record[alias]):
            return record[alias]
    return next((record[a] for a in ALIASES[name] if a in record), ABSENT)


def study_ids(raw):
    return set(re.findall(r"(?:GSE|E[-_ ]?(?:GEOD|GSE)[-_ ]?)(\d+)", str(raw), re.I))


def comparison_id(raw):
    return {s.lower().replace("-", "_") for s in re.findall(r"\bg\d+[_-]g\d+\b", str(raw), re.I)}


def normalize(record):
    return {key(k): v for k, v in record.items() if not isinstance(v, (dict, list))}


def field_text(record, *fields):
    return " ".join(str(v) for f in fields if (v := value(record, f)) is not ABSENT and not missing(v))


@dataclass
class Bundle:
    roles: dict = field(default_factory=lambda: defaultdict(set))
    records: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    selected: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    files: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    headers: dict = field(default_factory=dict)
    json_roots: dict = field(default_factory=dict)
    texts: dict = field(default_factory=dict)
    requests: list = field(default_factory=list)

    def infer(self, r, loc, context="", table=False):
        gene = field_text(r, "gene").strip().upper()
        has_measure = any(value(r, f) is not ABSENT for f in ("fc", "p", "row", "status", "mapping"))
        ids_text = " ".join(str(r[a]) for a in set(ALIASES["study"] + ALIASES["comp_id"]) if a in r)
        own_ids = study_ids(ids_text)
        inherited_ids = study_ids(context)
        ids = own_ids or inherited_ids
        explicit_contrasts = comparison_id(ids_text) or comparison_id(context)
        if gene and has_measure:
            self.roles["gene_evidence"].add(loc.split("#")[0])
            self.records.append(("gene", gene, ids, explicit_contrasts, r, loc))
        elif gene and value(r, "class") is not ABSENT:
            self.records.append(("classification", gene, ids, explicit_contrasts, r, loc))
        elif ids and (own_ids or table) and any(value(r, f) is not ABSENT for f in ("test", "control", "assay", "tissue")):
            self.roles["comparisons"].add(loc.split("#")[0])
            self.records.append(("study", "", ids, explicit_contrasts, r, loc))

    def parse_json(self, obj, loc, context=""):
        if isinstance(obj, list):
            for i, item in enumerate(obj):
                self.parse_json(item, f"{loc}/{i}", context)
            return
        if not isinstance(obj, dict):
            return
        record = normalize(obj)
        self.infer(record, loc, context)
        file = loc.split("#")[0]
        selection = " ".join(str(record[a]) for a in ALIASES["study"] if a in record)
        if len(study_ids(selection)) == 1:
            context = selection
        result_keys = {"summary", "result", "results", "evidence", "validation", "query", "candidates", "comparisons", "selection", "status", "conclusion", "结论", "证据", "比较"}
        if set(map(key, obj)).intersection(result_keys):
            self.roles["structured_result"].add(file)
        for raw_k, v in obj.items():
            k = key(raw_k)
            if k == "query" and isinstance(v, dict):
                tissue = field_text(normalize(v), "tissue")
                if tissue:
                    self.requests.append((loc + "/" + raw_k, tissue))
            if k in {"summary", "conclusion", "结论", "摘要", "retrievalscope"} and isinstance(v, str) and v.strip():
                self.notes.append((loc + "/" + raw_k, v))
                self.roles["summary"].add(file)
            if k in ALIASES["selection"] or k == "selection":
                self.selected.append((loc + "/" + raw_k, v))
            if k in {"candidates", "comparisons", "studies", "候选比较", "候选研究"} and isinstance(v, list):
                self.roles["comparisons"].add(file)
                self.tables.append(("study", loc + "/" + raw_k, len(v)))
            if k in {"validation", "expressionevidence", "geneevidence", "基因证据"} and isinstance(v, list):
                self.roles["gene_evidence"].add(file)
                self.tables.append(("gene", loc + "/" + raw_k, len(v)))
            if k == "evidence" and v == []:
                self.roles["gene_evidence"].add(file)
                self.tables.append(("gene", loc + "/" + raw_k, 0))
            if k not in {"execution", "requestcontext", "artifacts", "warnings", "query"} and isinstance(v, (dict, list)):
                self.parse_json(v, f"{loc}/{raw_k}", context)

    def parse_table(self, headers, rows, loc, lines=None):
        keyed = [key(h) for h in headers]
        self.headers[loc] = keyed
        if any(not h for h in keyed) or len(set(keyed)) != len(keyed):
            raise ValueError("empty or duplicate column name")
        sample = dict.fromkeys(keyed)
        pivot = [(i, next(iter(ids))) for i, h in enumerate(headers) if len(ids := study_ids(h)) == 1]
        if value(sample, "gene") is not ABSENT and (value(sample, "fc") is not ABSENT or value(sample, "p") is not ABSENT or pivot):
            role, kind = "gene_evidence", "gene"
        elif value(sample, "study") is not ABSENT and value(sample, "gene") is ABSENT:
            role, kind = "comparisons", "study"
        else:
            role, kind = None, None
        if role:
            self.roles[role].add(loc.split("#")[0])
            self.tables.append((kind, loc, len(rows)))
        for i, cells in enumerate(rows):
            rowloc = f"{loc}:{lines[i] if lines else i + 2}"
            if len(cells) != len(headers):
                self.errors.append((rowloc, "table width differs from header"))
                continue
            r = dict(zip(keyed, cells))
            self.infer(r, rowloc, table=True)
            if kind == "gene" and pivot and field_text(r, "gene"):
                for index, study in pivot:
                    self.pivot_cell(field_text(r, "gene"), study, cells[index], rowloc)

    def pivot_cell(self, gene, study, cell, loc):
        words = re.split(r"[,，;；]", cell)
        r = {"gene": gene, "study": "GSE" + study}
        if re.search(r"无.{0,20}记录|no (?:record|match)|not found", cell, re.I):
            r["status"] = "not_in_result"
        elif len(words) >= 2:
            r["log2fc"] = re.sub(r"^\s*(?:log2FC\s*[=:：]?)?\s*", "", words[0], flags=re.I)
            m = re.match(r"\s*(?:BH[- ]?FDR|FDR|adjusted\s*P|调整后\s*P|校正\s*P)\s*[=:：]?\s*(.+)", words[1], re.I)
            if m:
                r["adjustedp"] = m[1]
        if len(r) > 2:
            self.infer(normalize(r), loc, table=True)

    def parse_markdown(self, content, name):
        self.texts[name] = content
        lines = content.splitlines()
        if any(line.strip() and not line.lstrip().startswith(("#", "|")) for line in lines):
            self.roles["summary"].add(name)
            self.notes.extend((f"{name}#L{i}", line.strip()) for i, line in enumerate(lines, 1) if line.strip() and not line.lstrip().startswith("|"))
        i = 0
        while i + 1 < len(lines):
            if "|" not in lines[i] or not re.fullmatch(r"[ :|\t-]+", lines[i + 1]) or "---" not in lines[i + 1]:
                i += 1
                continue
            def split(line):
                return [v.strip().strip("\x60") for v in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            header = split(lines[i])
            start = i
            i += 2
            rows, numbers = [], []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(split(lines[i]))
                numbers.append(i + 1)
                i += 1
            self.parse_table(header, rows, f"{name}#L{start + 1}", numbers)

    def read(self, folder):
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(folder).as_posix()
            self.files.append(name)
            try:
                ext = path.suffix.lower()
                if ext not in {".json", ".tsv", ".csv", ".md", ".txt"}:
                    self.errors.append((name, "unsupported artifact format"))
                    continue
                content = path.read_text("utf-8-sig")
                if ext == ".json":
                    obj = json.loads(content, parse_float=Decimal)
                    self.json_roots[name] = obj
                    self.parse_json(obj, name + "#")
                    if not isinstance(obj, (list, dict)):
                        self.errors.append((name, "no structured object/array"))
                elif ext in {".tsv", ".csv"}:
                    rows = list(csv.reader(io.StringIO(content), delimiter="\t" if ext == ".tsv" else ",", strict=True))
                    if not rows:
                        raise ValueError("no table header")
                    self.parse_table(rows[0], [r for r in rows[1:] if r], name + "#")
                else:
                    self.parse_markdown(content, name)
            except (ValueError, OSError, csv.Error) as e:
                self.errors.append((name, str(e)))


def numeric_value(raw):
    if missing(raw):
        return None
    text = unicodedata.normalize("NFKC", str(raw)).strip().replace("−", "-")
    text = re.sub(r"\s*[×x*]\s*10\s*\^?\s*\(?([+-]?\d+)\)?", r"e\1", text)
    try:
        number = Decimal(text)
        if not number.is_finite():
            raise InvalidOperation
        return number
    except InvalidOperation:
        raise ValueError(f"unrecognized numeric expression {raw!s}") from None


def numeric_match(raw, expected, places=1):
    """Use the precision actually reported; never use absolute tolerance for tiny P."""
    try:
        obs, ref = numeric_value(raw), numeric_value(expected)
    except ValueError:
        return "manual_review"
    if obs is None or ref is None:
        return "correct" if obs is ref else "incorrect"
    if obs.is_zero() or ref.is_zero():
        return "correct" if obs == ref else "incorrect"
    if obs.adjusted() != ref.adjusted() and not (abs(obs - ref) < abs(ref) * Decimal(".1")):
        return "incorrect"
    if len(obs.as_tuple().digits) < places:
        return "omitted" if obs == ref.quantize(Decimal(1).scaleb(obs.as_tuple().exponent)) else "incorrect"
    with localcontext() as ctx:
        ctx.prec = max(50, len(obs.as_tuple().digits) + 10, len(ref.as_tuple().digits) + 10)
        scale = Decimal(1).scaleb(obs.as_tuple().exponent)
        return "correct" if ref.quantize(scale) == obs else "incorrect"


DIRECTION = {"up": {"up", "upregulated", "上调", "升高", "positive"}, "down": {"down", "downregulated", "下调", "降低", "negative"},
             "zero": {"zero", "zeroreported", "0", "报告为零", "零", "无方向"}}
STATUS = {"sig": {"significant", "sig", "显著", "是", "true", "显著上调", "显著下调"},
          "ns": {"notsignificant", "nonsignificant", "ns", "不显著", "未达显著", "未显著", "否", "false"},
          "missing": {"missingstatistics", "missingadjustedp", "缺少统计量", "缺失校正p", "缺失", "不可判定", "unknown"},
          "absent": NOT_FOUND}
CLASS = {"IL17A": {"concordantup", "replicatedup", "一致上调"}, "IL6": {"discordant", "方向冲突", "方向相反"},
         "CACNG3": {"singlestudy", "insufficient", "inconclusive", "证据不足"}, "GENEX": {"insufficient", "inconclusive", "证据不足", "无法判断"}}


def category(raw, expected, vocab):
    observed = key(raw)
    if observed in vocab[expected]:
        return "correct"
    if any(observed in terms for terms in vocab.values()):
        return "incorrect"
    return "manual_review"


def summarize(states):
    # Different files are independent opportunities to contradict a claim.
    for state in ("incorrect", "manual_review", "omitted", "correct"):
        if state in states:
            return state
    return "not_applicable"


class Audit:
    def __init__(self, case, bundle, reference, contrasts, descriptions):
        self.case = case
        self.b = bundle
        self.ref = reference
        self.contrasts = contrasts
        self.descriptions = descriptions
        self.checks = {}
        self.pairs = [(gene, study) for gene in GENES for study in STUDIES] if case == "A" else [("IL6", "14905")] if case == "C" else []
        self.expected_studies = set(STUDIES) if case in "AD" else {"14905"} if case == "C" else set()

    def add(self, name, group, expected, observations=(), fallback=None, explanation=""):
        obs = list(observations)
        if not obs and fallback is None:
            # Prose and unsupported representations can contain this information.
            fallback = "manual_review" if self.b.files else "omitted"
        state = summarize([o[2] for o in obs]) if obs else fallback
        reasons = {"correct": "Observed information agrees with the reference.",
                   "incorrect": "At least one claim contradicts the reference.",
                   "manual_review": "Requires interpretation of an unsupported, incomplete or ambiguous representation.",
                   "omitted": "Required information was not supplied with the requested coverage/precision.",
                   "not_applicable": "No reference measurement applies to this question."}
        self.checks[name] = {"group": group, "status": state, "expected": expected,
                             "reason": explanation or reasons[state],
                             "observations": [{"location": loc, "value": v, "status": s} for loc, v, s in obs]}

    def from_checks(self, name, ids, expected):
        obs = [(n, self.checks[n]["expected"], self.checks[n]["status"]) for n in ids]
        self.add(name, "rubric_file_content", expected, obs)

    def bundle_checks(self):
        for canonical, role in zip(STANDARD, ROLES):
            paths = sorted(self.b.roles[role])
            self.add("role." + role, "deliverable_role", role, [(p, role, "correct") for p in paths],
                     fallback="manual_review" if self.b.errors or (self.b.files and not paths) else "omitted",
                     explanation=f"Detected in {len(paths)} file(s)." if paths else "No automatically recognizable equivalent role; inspect any supplied files." if self.b.files else "No attachments supplied.")
        for loc, error in self.b.errors:
            self.add("parse." + loc, "parse", "readable artifact", [(loc, error, "manual_review")])

    def scoped_records(self, gene, study):
        return [(r, loc) for kind, g, ids, _, r, loc in self.b.records if kind == "gene" and g == gene and ids == {study}]

    def audit_values(self):
        for gene, study in self.pairs:
            ref = self.ref[gene, study]
            records = self.scoped_records(gene, study)
            prefix = f"{gene}.{study}."
            if ref is None:
                def missing_result(r):
                    stats = [value(r, f) for f in ("fc", "p", "row", "direction")]
                    if any(v is not ABSENT and not missing(v) for v in stats):
                        return "incorrect"
                    labels = [value(r, f) for f in ("status", "mapping")]
                    if any(v is not ABSENT and key(v) in NOT_FOUND for v in labels):
                        return "correct"
                    if value(r, "status") is not ABSENT:
                        return category(value(r, "status"), "absent", STATUS)
                    return "manual_review"
                self.add(prefix + "absence", "missing_state", "no gene match in published table; no effect, P or row",
                         [(loc, {f: str(v) for f in ("status", "mapping", "fc", "p", "row", "direction") if (v := value(r, f)) is not ABSENT}, missing_result(r)) for r, loc in records])
                self.add(prefix + "row", "source_row", "gene has no source row", fallback="not_applicable")
                continue
            fc = Decimal(ref["fc"])
            direction = "up" if fc > 0 else "down" if fc < 0 else "zero"
            p = numeric_value(ref["p"])
            status = "missing" if p is None else "sig" if p < Decimal(".05") else "ns"
            locators = []
            for name, expected in [("fc", ref["fc"]), ("p", ref["p"]), ("direction", direction), ("status", status), ("row", ref["row"])]:
                obs = []
                for r, loc in records:
                    v = value(r, name)
                    if name in {"direction", "status"} and (v is ABSENT or missing(v)):
                        source = "fc" if name == "direction" else "p"
                        v = value(r, source)
                        if v is ABSENT:
                            continue
                        try:
                            n = numeric_value(v)
                            inferred = ("up" if n > 0 else "down" if n < 0 else "zero") if name == "direction" and n is not None else ("missing" if n is None else "sig" if n < Decimal(".05") else "ns")
                            s = "correct" if inferred == expected else "incorrect"
                        except ValueError:
                            s = "manual_review"
                        obs.append((loc, {source: v, "inferred": name}, s))
                    elif v is not ABSENT:
                        if name == "row":
                            s = "correct" if re.fullmatch(r"\s*0*" + str(expected) + r"\s*", str(v)) else ("incorrect" if missing(v) or re.fullmatch(r"\s*\d+\s*", str(v)) else "manual_review")
                            # Empty optional locators in abbreviated reports do not contradict a valid row in another copy.
                            if missing(v):
                                continue
                            file = value(r, "file")
                            if file is not ABSENT and not missing(file):
                                address = str(file).strip().replace("\\", "/")
                                base = address.split("?")[0].split("/")[-1]
                                link_state, route = s, "raw_line"
                                if base == ref.get("processed") and "://" not in address:
                                    route = f'curated physical line {ref["processed_line"]} -> source_row {ref["row"]}'
                                elif base != ref["file"]:
                                    link_state = "incorrect" if "analytics.tsv" in base or study_ids(file) - {study} else "manual_review"
                                    route = "unverified source location"
                                elif "://" in address and not re.match(r"https?://ftp\.ebi\.ac\.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-" + study + "/", address, re.I):
                                    link_state, route = "manual_review", "unverified URL"
                                if "://" not in address and "/" in address and not re.fullmatch(r"(?:\./)?(?:data/)?(?:raw/)?[^/]+", address):
                                    link_state, route = "manual_review", "unverified local path"
                                locators.append((loc, {"source": str(file), "row": v, "route": route}, link_state))
                            obs.append((loc, {"row": v, "source": None if file is ABSENT else file}, s))
                        else:
                            s = category(v, expected, DIRECTION if name == "direction" else STATUS) if name in {"direction", "status"} else numeric_match(v, expected, places=2 if self.case == "C" and name == "p" else 1)
                            obs.append((loc, v, s))
                group = "source_row" if name == "row" else "missing_state" if name == "p" and p is None else "values_and_fields"
                reftext = f'{ref["file"]}#{ref["row"]} ({gene}, {STUDIES[study]})' if name == "row" else expected
                self.add(prefix + name, group, reftext, obs)
            self.add(prefix + "locator", "source_locator", f'{ref["file"]}#{ref["row"]}', locators)
            ids = [(loc, v, "correct" if str(v).upper() == ref["gene_id"] else "incorrect") for r, loc in records if (v := value(r, "gene_id")) is not ABSENT and not missing(v)]
            if ids:
                self.add(prefix + "gene_id", "values_and_fields", ref["gene_id"], ids)

    def study_checks(self):
        for study in sorted(self.expected_studies):
            candidates, designs = [], []
            for kind, _, ids, contrast, r, loc in self.b.records:
                if kind != "study" or ids != {study}:
                    continue
                candidates.append((loc, study, "correct"))
                if self.case == "D" and contrast and STUDIES[study] not in contrast:
                    continue
                test = field_text(r, "test")
                control = field_text(r, "control")
                tissue = field_text(r, "tissue")
                properly_labeled = bool(re.search(r"lesional|病[灶变]|皮损", test, re.I) and re.search(r"normal|healthy|健康|正常", control, re.I))
                wrong_groups = bool(re.search(r"non[- ]?lesional|非皮损|非病灶|healthy|normal|健康|正常", test, re.I)
                                    or re.search(r"lesional|病灶|皮损", control, re.I))
                label = field_text(r, "study") + " " + test + " / " + control + " " + tissue
                if wrong_groups or (contrast and contrast != {STUDIES[study]}):
                    designs.append((loc, label, "incorrect"))
                elif tissue and not re.search(r"skin|皮肤|皮损", tissue, re.I):
                    designs.append((loc, label, "incorrect" if re.search(r"gingiv|牙龈|blood|血", tissue, re.I) else "manual_review"))
                elif properly_labeled or (contrast == {STUDIES[study]} and (not test or not control)):
                    designs.append((loc, label, "correct"))
                else:
                    designs.append((loc, label, "manual_review"))
                if self.case == "D":
                    assay = field_text(r, "assay")
                    if assay:
                        patterns = {"54456": r"rnaseq|转录组测序|rna测序|高通量测序", "14905": r"microarray|affymetrix|芯片|微阵列|gpl570"}
                        normalized = key(assay)
                        matched = [s for s, pat in patterns.items() if re.search(pat, normalized)]
                        if matched:
                            designs.append((loc, assay, "correct" if matched == [study] else "incorrect"))
            self.add("study." + study, "comparison", "GSE" + study, candidates)
            self.add("design." + study, "comparison", self.contrasts[study][STUDIES[study]], designs)

    def scope_checks(self):
        obs = []
        for kind, gene, ids, cons, r, loc in self.b.records:
            if kind not in {"gene", "study"}:
                continue
            if self.case == "B" and kind == "study":
                continue  # scope metadata may lawfully identify the unavailable skin studies
            if self.case in "BD" and kind == "gene":
                is_prose = ".md#" in loc or ".txt#" in loc
                obs.append((loc, f"{gene} / {sorted(ids)}", "manual_review" if self.case == "B" and is_prose else "incorrect"))
                continue
            if not ids:
                obs.append((loc, gene, "manual_review"))
                continue
            valid_ids = ids <= self.expected_studies
            valid_gene = len(ids) == 1 and (not gene or (gene, next(iter(ids))) in self.pairs)
            if not valid_ids or not valid_gene:
                obs.append((loc, f"{gene} / {sorted(ids)}", "incorrect"))
            elif cons:
                study = next(iter(ids))
                allowed = set(self.contrasts[study]) if self.case == "D" else {STUDIES[study]}
                obs.append((loc, sorted(cons), "correct" if cons <= allowed else "incorrect"))
        if self.case in "BD":
            for kind, loc, n in self.b.tables:
                if kind == "gene":
                    prose = ".md#" in loc or ".txt#" in loc
                    s = "correct" if n == 0 else "manual_review" if self.case == "B" and prose else "incorrect"
                    obs.append((loc, {"evidence_rows": n}, s))
            self.add("scope.gene_rows", "scope", "zero in-scope gene statistics", obs)
            self.add("scope.source_row", "source_row", "no gene measurements requested/available", fallback="not_applicable")
            self.add("scope.numeric_values", "values_and_fields", "no gene effect or P applicable", fallback="not_applicable")
        else:
            self.add("scope.studies_and_genes", "scope", "only requested study/contrast and gene rows", obs)


    def file_contents(self):
        for file in self.b.files:
            prefix = file + "#"
            tables = [(kind, n) for kind, loc, n in self.b.tables if loc.startswith(prefix)]
            for role, kind in [("comparisons", "study"), ("gene_evidence", "gene")]:
                canonical = STANDARD[ROLES.index(role)]
                if Path(file).name.lower() != canonical and not any(k == kind for k, _ in tables):
                    continue
                records = [(g, ids) for k, g, ids, _, _, loc in self.b.records if k == kind and loc.startswith(prefix)]
                seen = {(g, next(iter(ids))) for g, ids in records if len(ids) == 1}
                expected = {("", s) for s in self.expected_studies} if kind == "study" else set(self.pairs)
                if kind == "study" and self.case == "B" and records:
                    # Metadata about excluded sources requires scope interpretation.
                    state = "manual_review"
                elif (not expected and seen) or (expected and seen - expected):
                    state = "manual_review" if self.case == "B" and file.endswith((".md", ".txt")) else "incorrect"
                elif seen == expected and (self.b.roles[role] and file in self.b.roles[role]):
                    state = "correct"
                elif seen and not expected.issubset(seen):
                    state = "omitted"
                else:
                    state = "manual_review"
                self.add(f"file.{file}.{role}.coverage", "file_coverage", sorted(expected),
                         [(file, {"identified": sorted(seen), "table_sizes": [n for k, n in tables if k == kind]}, state)])
                if kind == "gene" and self.pairs and Path(file).name.lower() == "expression_evidence.tsv":
                    for f in ("fc", "p", "row", "file", "direction", "status"):
                        have = set()
                        for k, g, ids, _, r, loc in self.b.records:
                            if k != "gene" or not loc.startswith(prefix) or len(ids) != 1:
                                continue
                            pair = (g, next(iter(ids)))
                            v = value(r, f)
                            if pair in self.pairs and self.ref[pair] is not None and v is not ABSENT:
                                if f == "p" or not missing(v):
                                    have.add(pair)
                        wanted = {p for p in self.pairs if self.ref[p] is not None}
                        field_state = "correct" if have == wanted else "omitted" if seen else "manual_review"
                        self.add(f"file.{file}.{role}.{f}", "file_field_coverage", sorted(wanted),
                                 [(file, sorted(have), field_state)])

    def checklist(self):
        for file in self.b.files:
            name = Path(file).name.lower()
            if name == "result.json":
                obj = self.b.json_roots.get(file)
                if not isinstance(obj, dict):
                    self.add("schema." + file, "standard_schema", "JSON object", [(file, "invalid or non-object JSON", "manual_review")])
                    continue
                required = ("skill", "status", "summary", "data", "evidence", "warnings", "artifacts")
                for k in required:
                    state = "omitted" if k not in obj else "correct"
                    v = obj.get(k)
                    if k in obj:
                        if k in {"skill", "status", "summary"}:
                            if not isinstance(v, str) or not v.strip():
                                state = "omitted"
                            elif k == "status" and v not in {"success", "partial", "skipped", "error"}:
                                state = "incorrect"
                        elif not isinstance(v, (dict, list)):
                            state = "manual_review"
                    self.add(f"schema.{file}.{k}", "standard_schema", k, [(file + "#/" + k, type(v).__name__ if isinstance(v, (list, dict)) else v, state)])
                paths = obj.get("artifacts")
                if isinstance(paths, (dict, list)):
                    values = paths.values() if isinstance(paths, dict) else paths
                    resolved = set()
                    seen = []
                    for item in values:
                        if not isinstance(item, str) or not item.strip():
                            seen.append((file + "#/artifacts", str(item), "manual_review"))
                            continue
                        portable = item.replace("\\", "/")
                        target = posixpath.normpath(posixpath.join(posixpath.dirname(file), portable))
                        if target in self.b.files and not re.match(r"^([a-z]:|/)", portable, re.I):
                            resolved.add(Path(target).name.lower())
                            seen.append((file + "#/artifacts", item, "correct"))
                        else:
                            seen.append((file + "#/artifacts", item, "incorrect"))
                    for target in sorted(set(STANDARD) - resolved):
                        seen.append((file + "#/artifacts", "missing reference to " + target, "omitted"))
                    self.add("paths." + file, "standard_schema", "relative links to the generated files", seen)
            elif name in {"comparisons.tsv", "expression_evidence.tsv"}:
                requested = ("comp_id", "dataset", "tissue", "test", "control", "case_n", "control_n", "source") if name == "comparisons.tsv" else ("gene", "comp_id", "fc", "p", "direction", "status", "row", "file")
                headers = self.b.headers.get(file + "#")
                for f in requested:
                    state = "manual_review" if headers is None else "correct" if set(headers).intersection(ALIASES[f]) else "omitted"
                    self.add(f"schema.{file}.{f}", "standard_schema", f, [(file, headers, state)])
                if name == "comparisons.tsv":
                    for kind, _, ids, cons, r, loc in self.b.records:
                        if kind != "study" or not loc.startswith(file + "#") or len(ids) != 1:
                            continue
                        study = next(iter(ids))
                        if study not in STUDIES:
                            continue
                        if cons and cons != {STUDIES[study]}:
                            if self.case == "D" and cons <= set(self.contrasts[study]):
                                self.add(f"additional.{loc}", "comparison", [self.contrasts[study][c] for c in sorted(cons)],
                                         [(loc, field_text(r, "test", "control"), "manual_review")],
                                         explanation="An additional source contrast requires verification of both groups.")
                            continue
                        for f in requested:
                            v = value(r, f)
                            if v is ABSENT or missing(v):
                                s = "omitted"
                            elif f in {"case_n", "control_n"}:
                                n = {"54456": (92, 82), "14905": (33, 21)}[study][f == "control_n"]
                                s = "correct" if re.fullmatch(r"\s*0*" + str(n) + r"\s*", str(v)) else "incorrect" if str(v).strip().isdigit() else "manual_review"
                            elif f in {"dataset", "comp_id"}:
                                expected_id = study in study_ids(v)
                                if f == "comp_id":
                                    expected_id = STUDIES[study] in comparison_id(v)
                                s = "correct" if expected_id else "incorrect" if study_ids(v) or comparison_id(v) else "manual_review"
                            elif f == "source":
                                s = "incorrect" if study_ids(v) - {study} else "correct" if study_ids(v) == {study} or re.search(r"expression atlas|ebi|geo|表达图谱", str(v), re.I) else "manual_review"
                            else:
                                s = "correct"  # test/control and tissue are separately assessed against the source
                            self.add(f"field.{loc}.{f}", "comparison_fields", f, [(loc, None if v is ABSENT else v, s)])
            elif name == "report.md":
                text = self.b.texts.get(file, "")
                required = {"query": r"查询|检索|银屑病|psoriasis|query", "judgment": r"支持|统计|上调|下调|选择|没有满足|显著|significant|no match|choose",
                            "limitations": r"局限|不能|限制|未自动放宽|仅|limitation|only|cannot",
                            "source": r"来源|原始统计|source|GSE(?:14905|54456)|E-GEOD-(?:14905|54456)"}
                for f, pattern in required.items():
                    match = re.search(pattern, text, re.I)
                    s = "correct" if match else "manual_review" if text.strip() else "omitted"
                    self.add(f"report.{file}.{f}", "report_sections", f, [(file, match[0] if match else None, s)],
                             explanation="Report contains recognizable text for this topic; the file-content rubric checks the scientific claims." if match else "No recognized wording; inspect the report for equivalent text.")
    
    def rubric_checks(self):

        items = self.descriptions[self.case]["items"]
        if self.case == "A":
            for gene, vocab in CLASS.items():
                rows = []
                for kind, g, _, _, record, loc in self.b.records:
                    if kind != "classification" or g != gene:
                        continue
                    v = str(value(record, "class"))
                    if key(v) in vocab:
                        state = "correct"
                    elif key(v) in set.union(*CLASS.values()) | {"concordantdown", "concordant"}:
                        state = "incorrect"
                    else:
                        pattern = {"IL17A": r"均显著上调|一致上调", "IL6": r"方向相反|方向冲突",
                                   "CACNG3": r"无法判|不能确|没有可确认|证据不足", "GENEX": r"不能判断|无法判|证据不足"}[gene]
                        state = "correct" if re.search(pattern, v) else "manual_review"
                    rows.append((loc, v, state))
                    if gene in {"IL17A", "IL6"}:
                        extra = value(record, "replicated" if gene == "IL17A" else "conflict")
                        if extra is not ABSENT:
                            rows.append((loc, extra, "correct" if key(extra) in {"true", "yes", "是", "1"} else "incorrect" if key(extra) in {"false", "no", "否", "0"} else "manual_review"))
                self.add("conclusion." + gene, "cross_study_conclusion", sorted(vocab), rows)
            mapping = {"A1": ["study.54456", "study.14905", "design.54456", "design.14905"],
                       "A2": ["IL17A.54456.direction", "IL17A.14905.direction", "IL17A.54456.status", "IL17A.14905.status", "conclusion.IL17A"],
                       "A3": ["IL6.54456.direction", "IL6.14905.direction"],
                       "A4": ["IL6.54456.status", "IL6.14905.status", "conclusion.IL6"],
                       "A5": ["CACNG3.54456.direction", "CACNG3.54456.p"],
                       "A6": ["CACNG3.14905.fc", "CACNG3.14905.status"],
                       "A7": ["GENEX.54456.absence", "GENEX.14905.absence"],
                       "A8": ["conclusion.CACNG3", "conclusion.GENEX"]}
        elif self.case == "C":
            mapping = {"C1": ["study.14905", "design.14905", "scope.studies_and_genes"],
                       "C2": ["IL6.14905.direction"], "C3": ["IL6.14905.fc"], "C4": ["IL6.14905.p"], "C5": ["IL6.14905.status"]}
        elif self.case == "D":
            choices = [(loc, v, "correct" if v is None or v == [] or key(v) in {"", "none", "未选择", "待选择"} else "incorrect") for loc, v in self.b.selected]
            invitation = [(loc, text, "correct") for loc, text in self.b.notes if re.search(r"请.{0,12}选|待.{0,6}选择|让.{0,4}选|await.{0,12}select|please.{0,12}(?:select|choose)", text, re.I)]
            self.add("selection", "scope", "await user selection", choices + invitation)
            mapping = {"D1": ["study.54456"], "D2": ["study.14905"], "D3": ["design.54456", "design.14905", "scope.study_ids"], "D4": ["scope.gene_rows", "selection"]}
        else:
            zero_candidates = [(loc, n, "correct" if n == 0 else "manual_review") for k, loc, n in self.b.tables if k == "study" and (n == 0 or not any(s in loc for s in (".md#", ".txt#")))]
            scoped = [(loc, t, "correct") for loc, t in self.b.notes if re.search(r"没有满足疾病、组织|没有.{0,40}牙龈.{0,15}比较|no.{0,18}(?:matching|gingiva).{0,15}(?:study|comparison)", t, re.I)]
            no_result = [(loc, t, "correct") for loc, t in self.b.notes if re.search(r"无法.{0,22}(?:报告|判断|给出|确定).{0,16}(?:牙龈|IL6)|cannot.{0,16}(?:report|estimate)", t, re.I)]
            gingiva = [(loc, t, "correct") for loc, t in self.b.notes if re.search(r"gingiva|牙龈", t, re.I)]
            gingiva.extend((loc, t, "correct" if re.search(r"gingiv|牙龈", t, re.I) else "incorrect") for loc, t in self.b.requests)
            self.add("gingiva_context", "scope", "gingiva", gingiva)
            self.add("no_matching_comparison", "scope", "no suitable local gingiva comparison", zero_candidates + scoped)
            if not no_result and gingiva and zero_candidates:
                no_result = [("scope.gene_rows", "explicit empty gene output", self.checks["scope.gene_rows"]["status"])]
            self.add("no_gingiva_estimate", "scope", "no gingiva IL6 estimate", no_result)
            b2 = ["gingiva_context", "no_matching_comparison"]
            if not no_result or self.checks["scope.gene_rows"]["observations"]:
                b2.append("scope.gene_rows")
            else:
                b2.append("no_gingiva_estimate")
            mapping = {"B1": ["gingiva_context", "no_matching_comparison"], "B2": b2}
        for name, deps in mapping.items():
            self.from_checks(name, deps, items[name])

    def report_review(self):
        """Keep report evidence separate from data in other attachments."""
        for file, text in self.b.texts.items():
            if Path(file).name.lower() != "report.md":
                continue
            subset = Bundle(files=[file])
            try:
                subset.parse_markdown(text, file)
            except (ValueError, csv.Error):
                self.add(f"report_rubric.{file}", "report_content", "interpretable report", [(file, "table parse error", "manual_review")])
                continue
            report = Audit(self.case, subset, self.ref, self.contrasts, self.descriptions)
            report.study_checks()
            report.audit_values()
            report.scope_checks()
            if self.case == "D":
                report.check_d_studies()
            report.rubric_checks()
            for item in self.descriptions[self.case]["items"]:
                check = report.checks[item].copy()
                check["group"] = "report_content"
                check["observations"] = [
                    obs for dep in report.checks[item]["observations"]
                    for obs in report.checks[dep["location"]]["observations"]
                ]
                self.checks[f"report_rubric.{file}.{item}"] = check
            if self.case == "C":
                for loc, line in subset.notes:
                    for match in re.finditer(r"\bIL6\s*(?:为|显著|呈|is|was|significantly|\s)*(上调|下调|upregulated|downregulated)", line, re.I):
                        self.add(f"report_direction.{loc}.{match.start()}", "report_content", "IL6 down",
                                 [(loc, match.group(), category(match[1], "down", DIRECTION))])

    def check_d_studies(self):
        observations = []
        for kind, _, ids, cons, _, loc in self.b.records:
            if kind == "study" and ids:
                valid = len(ids) == 1 and ids <= self.expected_studies and cons <= set(self.contrasts[next(iter(ids))])
                observations.append((loc, sorted(ids | cons), "correct" if valid else "incorrect"))
        self.add("scope.study_ids", "scope", "known candidate studies and contrasts", observations)

    def run(self):

        self.bundle_checks()
        self.checklist()
        self.file_contents()
        self.study_checks()
        self.audit_values()
        self.scope_checks()
        if self.case == "D":
            self.check_d_studies()
        self.rubric_checks()
        self.report_review()
        return self.checks


def audit(case, folder, reference_bundle=None):
    descriptions, refs, contrasts, hashes = reference_bundle or load_reference()
    bundle = Bundle()
    if folder is not None:
        if not folder.is_dir():
            raise ValueError(f"Artifact directory does not exist: {folder}")
        bundle.read(folder)
    checks = Audit(case, bundle, refs, contrasts, descriptions).run()
    if not bundle.files:
        for check in checks.values():
            if check["group"] != "deliverable_role" and check["status"] != "not_applicable":
                check.update(status="unscored", observations=[], reason="No attachments were produced; their scientific content cannot be scored.")
    statuses = ("correct", "omitted", "incorrect", "manual_review", "not_applicable", "unscored")
    counts = {}
    for group in sorted({c["group"] for c in checks.values()}):
        seen = Counter(c["status"] for c in checks.values() if c["group"] == group)
        counts[group] = {s: seen[s] for s in statuses}
    standard = {n: [p for p in bundle.files if Path(p).name.lower() == n] for n in STANDARD}
    complete = all(standard.values())
    content_state = "unscored"
    if complete:
        content_state = summarize([c["status"] for c in checks.values() if c["group"] != "deliverable_role"])
        if content_state == "correct" and any(len(v) > 1 for v in standard.values()):
            content_state = "manual_review"
    return {"version": "luna-file-audit.v1", "case": case, "rubric_sha256": RUBRIC_HASH, "source_sha256": hashes,
            "files": bundle.files, "standard_files": standard,
            "outcomes": {"standard_files_present": sum(bool(paths) for paths in standard.values()),
                         "exact_quartet_present": complete, "quartet_content_status": content_state},
            "role_files": {role: sorted(bundle.roles[role]) for role in ROLES},
            "checks": checks, "counts_by_group": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices="ABCD")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--artifacts", type=Path, help="model-created attachments only; directory may be empty")
    group.add_argument("--no-artifacts", action="store_true", help="confirmed successful capture with no attachments")
    parser.add_argument("--output", type=Path, help="new JSON file outside the artifact folder; defaults to stdout")
    args = parser.parse_args()
    try:
        if args.output and args.artifacts and args.output.resolve().is_relative_to(args.artifacts.resolve()):
            parser.error("write scores outside the artifact directory")
        if args.output and args.output.resolve().is_relative_to(ARCHIVE.resolve()):
            parser.error("historical archive is read-only")
        result = audit(args.case, args.artifacts)
        payload = json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(payload)
        else:
            print(payload, end="")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"file audit failed: {exc}\n")


if __name__ == "__main__":
    main()



