# 用例 C：多个候选研究：先列出来让用户选

- Agent：Claude Code 子代理（general-purpose，全新上下文），模型 `claude-opus-5-5`
- 用时：29.5 秒

## 用户请求

$omics-validation 银屑病皮肤有哪些可用的疾病-对照表达研究？先别查基因，把候选列出来让我选。

## 调用过程

### 第 1 步 · Read（第 5.1 秒）

```text
E:\Tsinghua\Classes\3.1\生信交叉\大作业\netpharm-demo\.agents\skills\omics-validation\SKILL.md
```

输出：

```text
---
name: omics-validation
description: 给定疾病（名称或 ID）、候选靶点列表和可选组织/比较 ID，从公开转录组研究的疾病-对照比较中查询每个靶点的表达变化（log2FC、来源校正 P、方向、缺失状态），并可用第二项独立研究复核方向。用于网络药理学中"候选靶点在疾病组织中是否有表达证据"的问题。当前随包数据覆盖银屑病（EFO:0000676）皮损 vs 健康皮肤；其他疾病或组织会如实返回 skipped。
---

# 组学表达证据验证（第四组）

把用户的自然语言问题转成一次脚本调用，读结果，再用中文解释。数值全部来自脚本输出，不要自己补数。

## 1. 从问题中提取输入

| 字段 | 必需 | 说明 |
| --- | --- | --- |
| disease | 是 | 疾病名称、别名或 ID，例如 `银屑病`、`psoriasis`、`EFO:0000676` |
| targets | 是 | 候选基因，可以是符号或 Ensembl ID（版本后缀可带可不带），大小写不敏感 |
| tissue | 否 | 例如 `皮肤`/`skin`。用户说了组织就必须传，不要擅自换成别的组织 |
| mode | 否 | 默认 `baseline`（单项 RNA-seq 研究）；用户要求"独立研究/重复验证/跨研究比较"时用 `consistency` |
| comparison_id / comparison_ids | 否 | 用户已选定比较时才传：baseline 用 `--comparison-id <ID>`，consistency 用 `--comparison-ids <ID1> <ID2>` |
| alpha | 否 | 显著性阈值，默认 0.05 |

## 2. 运行

从项目根目录（`netpharm-demo`）执行，Python 3.9+，只用标准库，离线：

```powershell
# 单研究查询
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/<新目录>

# 加入第二项独立研究复核方向
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/<新目录>

# 只列出可选的研究/比较，让用户挑（不取基因统计）
python -X utf8 .agents/skills/omics-validation/scripts/run.py studies --disease 银屑病 --tissue 皮肤 --output-dir outputs/<新目录>
```

基因很多时用 `--targets-file genes.txt`（UTF-8，每行一个），或把字段写进 JSON 后用 `--input query.json`（字段见 [references/interface.md](references/interface.md)）。每次运行用一个新的输出目录。

## 3. 读输出

每个输出目录都有下面这些文件：

| 文件 | 内容 |
| --- | --- |
| `result.json` | 统一结构：`skill`、`status`、`summary`、`data`、`evidence`、`warnings`、`artifacts` |
| `comparisons.tsv` | 候选比较：数据集、组织、疾病组/对照组、样本量、平台、来源链接 |
| `expression_evidence.tsv` | 每个输入 × 每个比较：log2FC、来源校正 P、方向、状态、源文件行号 |
| `report.md` | 可读摘要、数据来源与版本、方法限制 |
| `consistency.tsv` | 仅 consistency 模式：每个基因的跨研究方向与重复显著判断 |

先看 `status` 和 `summary`（summary 已列出缺失/歧义的基因），再读 `expression_evidence.tsv`。

| status | 含义 | 你该怎么做 |
| --- | --- | --- |
| `success` | 所有输入都有完整统计 | 直接汇报 |
| `partial` | 有基因缺失/歧义，或有多个候选比较待选 | 汇报已有结果，逐个说明缺失原因；若 `data.selected` 为空且有多个候选，把 `comparisons.tsv` 的选项列给用户选 |
| `skipped` | 没有满足疾病/组织/物种条件的数据 | 如实说没有适用数据，并说明当前覆盖范围（summary 里有），不要放宽条件 |
| `error` | 输入非法或缓存损坏（退出码 1） | 报告错误信息，不要用模型补数 |

逐基因状态：`significant`（校正 P < alpha）、`not_significant`、`missing_statistics`（有记录但缺效应量或校正 P）、`not_in_result`（结果表中没有该基因）、`ambiguous_id`（一个符号对应多个 ID
…（共 3718 字符，展示前 2400）
```

### 第 2 步 · Bash（第 9.7 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo" && ls outputs/agent-runs/C/ 2>/dev/null; python -X utf8 .agents/skills/omics-validation/scripts/run.py studies --disease 银屑病 --tissue 皮肤 --output-dir outputs/agent-runs/C/studies-psoriasis-skin-01; echo EXIT=$?
```

输出：

```text
2 个候选比较；请明确选择，不按显著性挑选研究。 本次只检索研究元数据，未执行基因取数。
EXIT=0
```

### 第 3 步 · Bash（第 16.0 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/outputs/agent-runs/C/studies-psoriasis-skin-01" && ls; cat result.json; echo; cat comparisons.tsv; echo; cat report.md
```

输出：

```text
comparisons.tsv
expression_evidence.tsv
report.md
result.json
{
  "skill": "omics-validation",
  "status": "partial",
  "summary": "2 个候选比较；请明确选择，不按显著性挑选研究。 本次只检索研究元数据，未执行基因取数。",
  "query": {
    "disease": "银屑病",
    "tissue": "皮肤",
    "include_cross_platform": true
  },
  "data": {
    "candidates": [
      {
        "id": "E-GEOD-54456:g2_g1",
        "dataset_id": "E-GEOD-54456",
        "disease_id": "EFO:0000676",
        "species": "Homo sapiens",
        "tissue": "skin",
        "tissue_id": "UBERON:0000014",
        "assay": "bulk_rna_seq",
        "contrast": "disease_vs_control",
        "comparison_name": "'psoriasis; lesional skin' vs 'normal; normal'",
        "test_group": "lesional skin; psoriasis",
        "reference_group": "normal; normal",
        "disease_n": 92,
        "control_n": 82,
        "disease_runs": 95,
        "control_runs": 84,
        "sample_count_basis": "unique SDRF Assay Name (GSM); not sequencing runs",
        "source": "Expression Atlas",
        "source_url": "https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456",
        "geo_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE54456",
        "results_url": "https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-54456/E-GEOD-54456-analytics.tsv",
        "source_version": "Tue, 14 Dec 2021 18:01:25 GMT",
        "retrieved_at": "2026-09-26T02:04:51.970120+00:00",
        "raw_file": "raw/E-GEOD-54456-analytics.tsv",
        "raw_sha256": "3bb86fb04ab3f670b77c4665b4cafd39f6888acc73abfd6b7a3e973d74d83650",
        "results_file": "E-GEOD-54456_g2_g1.tsv",
        "results_sha256": "704c3ece96e74185e704a2e4a1a8f84b1fbbeb73ddbdb55a3793ac4e9ec34874",
        "gene_count": 58735,
        "log2fc_definition": "test (psoriasis lesional skin) / reference (normal skin)",
        "p_value_type": "adjusted",
        "adjustment_method": "Benjamini-Hochberg FDR (Atlas FAQ)",
        "statistics_documentation": "https://ebi-gene-expression-group.github.io/atlas-faqs/atlas-faqs.html#where-do-the-p-values-come-from",
        "analysis_methods_file": "raw/E-GEOD-54456-analysis-methods.tsv",
        "methods": "Pipeline version\t<a href=\"http://nunofonseca.github.io/irap/\">iRAP</a> 1.0.1 \nAnalyzed Libraries\tSee <a href=\"Experiment Design\">experiment design</a>\nFiltering Step 1\tDiscard reads below minimum quality threshold\nFiltering Step 2\tC
…（共 14178 字符，展示前 2400）
```

## Agent 最终回答

按 `$omics-validation` 的说明，我只运行了 `studies` 子命令，读取的是研究元数据，没有查任何基因。本地数据里，银屑病（EFO:0000676）皮肤组织共有 **2 个**疾病-对照比较可选。状态为 `partial`，意思是有多个候选需要你来选，不是出错。工具也不会按显著性替你挑研究。

| # | 比较 ID | 研究（GEO / 论文） | 测量技术与平台 | 比较内容 | 样本数（皮损/健康） | 结果表基因数 | 统计方法 |
|---|---|---|---|---|---|---|---|
| 1 | `E-GEOD-54456:g2_g1` | GSE54456，PMID:24441097（2014，University of Michigan） | bulk RNA-seq | 银屑病皮损皮肤 vs 正常皮肤 | 92 / 82 个样本（测序记录 95 / 84） | 58,735 | DESeq2 1.10.1，BH-FDR 校正 |
| 2 | `E-GEOD-14905:g3_g1` | GSE14905，PMID:18648529（2008，MedImmune） | bulk 微阵列，Affymetrix HG-U133 Plus 2.0（GPL570） | 银屑病皮损皮肤 vs 健康人皮肤 | 33 / 21 | 21,014（另有 20 个基因因多探针或歧义被排除） | RMA + limma，BH-FDR 校正 |

两项研究都来自 EBI Expression Atlas 的标准统计表，物种都是人。

**选之前需要知道的几点：**
- 第 1 项样本量大，覆盖的基因也更多，适合做主研究。
- 第 2 项是另一个平台的独立研究，适合用来复核方向。两项研究的论文、机构都不同，也没有共用的 GEO 样本编号。不过公开数据是脱敏的，没法完全排除受试者有重叠。
- 两项研究的 log2FC 都只保留约一位小数，报告值为 0 不代表没有变化。微阵列和 RNA-seq 的效应量尺度不同，所以只比较方向，不合并数值。
- 第 2 项里，一个基因对应多个探针、或一个探针对应多个基因的测量都不会被挑选，这类基因会标为 `ambiguous_measurement`。

**你可以这样选：**
- **只用第 1 项（或只用第 2 项）**：做单研究查询。
- **两项一起用**：先在第 1 项里查，再用第 2 项复核方向，结果会标出哪些基因在两项研究里同向且各自显著。

选好后把候选基因给我，我再查表达变化。

文件在 `E:\Tsinghua\Classes\3.1\生信交叉\大作业\netpharm-demo\outputs\agent-runs\C\studies-psoriasis-skin-01\`：
- `comparisons.tsv`
- `result.json`
- `report.md`
- `expression_evidence.tsv`（这次没有查基因，所以只有表头）
