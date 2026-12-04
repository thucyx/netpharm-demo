# 用例 D：ID 标准化与缺失：别名、Ensembl 版本、未知基因

- Agent：Claude Code 子代理（general-purpose，全新上下文），模型 `claude-opus-5-5`
- 用时：41.6 秒

## 用户请求

$omics-validation 查银屑病中这些输入的表达证据：il17a、ENSG00000112115.1、TNF、CACNG3、ENSG99999999999、GeneX。说明每个输入被识别成了什么基因，哪些没有结果、为什么。

## 调用过程

### 第 1 步 · Read（第 4.8 秒）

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

### 第 2 步 · Bash（第 10.5 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo" && ls outputs/agent-runs/D/ 2>/dev/null; python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --targets il17a ENSG00000112115.1 TNF CACNG3 ENSG99999999999 GeneX --output-dir outputs/agent-runs/D/run-mapping-01; echo EXIT=$?
```

输出：

```text
在 E-GEOD-54456:g2_g1 查询 6 个输入，映射到 3 个不同基因，其中 2 个达到校正 P < 0.05；结果表无记录：ENSG99999999999、GeneX；缺效应量或校正P：CACNG3。
EXIT=0
```

### 第 3 步 · Bash（第 16.4 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/outputs/agent-runs/D/run-mapping-01" && ls && cat result.json && echo ---- && cat expression_evidence.tsv && echo ---- && cat comparisons.tsv && echo ---- && cat report.md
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
  "summary": "在 E-GEOD-54456:g2_g1 查询 6 个输入，映射到 3 个不同基因，其中 2 个达到校正 P < 0.05；结果表无记录：ENSG99999999999、GeneX；缺效应量或校正P：CACNG3。",
  "query": {
    "disease": "银屑病",
    "targets": [
      "il17a",
      "ENSG00000112115.1",
      "TNF",
      "CACNG3",
      "ENSG99999999999",
      "GeneX"
    ],
    "mode": "baseline"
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
        "methods": "Pipeline version\t<a href=\"http://nunofonseca.github.io/irap/\">iRAP</a> 1.0.
…（共 19472 字符，展示前 2400）
```

### 第 4 步 · Bash（第 23.7 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/.agents/skills/omics-validation" && f=$(find . -name "E-GEOD-54456_g2_g1.tsv" | head -1); echo $f; head -1 "$f"; grep -n "CACNG3\|ENSG99999999999\|GeneX" "$f" | head; grep -ic "genex" "$f"
```

输出：

```text
./data/E-GEOD-54456_g2_g1.tsv
gene_id	gene_symbol	log2fc	adjusted_p	source_row
125:ENSG00000006116	CACNG3	0.1	NA	125
0
```

## Agent 最终回答

已按 `$omics-validation` 跑完查询。用户只说了"银屑病"，没指定组织，所以没传 `--tissue`。本地数据只有一个银屑病比较，脚本自动选中了它：**E-GEOD-54456**（Expression Atlas，人类 bulk RNA-seq，银屑病皮损 vs 健康皮肤，样本 92/82 个 GSM）。运行状态是 `partial`。

## 每个输入识别成了什么

| 输入 | 识别方式 | 识别结果（Ensembl ID / 符号） | log2FC（皮损/对照） | 来源校正 P（BH-FDR） | 方向 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| il17a | 按符号匹配（不分大小写，转成 IL17A） | ENSG00000112115 / IL17A | 6.7 | 7.62e-131 | 上调 | significant（显著） |
| ENSG00000112115.1 | 按 Ensembl ID 匹配（去掉版本后缀 .1） | ENSG00000112115 / IL17A | 6.7 | 7.62e-131 | 上调 | significant（与 il17a 是同一基因） |
| TNF | 按符号匹配 | ENSG00000232810 / TNF | 0.8 | 2.77e-16 | 上调 | significant（显著） |
| CACNG3 | 按符号匹配 | ENSG00000006116 / CACNG3 | 0.1 | NA | 上调（只看 log2FC 符号） | missing_statistics（缺统计量） |
| ENSG99999999999 | 未能映射 | — | NA | NA | NA | not_in_result（结果表无记录） |
| GeneX | 未能映射（转成 GENEX 也没匹配上） | — | NA | NA | NA | not_in_result（结果表无记录） |

6 个输入实际对应 3 个不同基因，其中 IL17A 和 TNF 两个在校正 P < 0.05 下显著。

**il17a 和 ENSG00000112115.1 是同一个基因。** 两者都指向 IL17A，取的是源文件同一行（第 4003 行），结果里标了 `duplicate_of=il17a`。所以统计独立基因时只算一次。

## 哪些没有结果、为什么

- **CACNG3：有记录，但统计量不全。** 源结果表第 125 行有这个基因，log2FC 为 0.1，但来源没有给出校正 P（记为 NA）。因此无法判断是否显著。
  - NA 不能当成 0。
  - 也不能说成"不显著"或"表达没有变化"。
- **ENSG99999999999：在这项研究里查不到。** 它格式上像 Ensembl 基因 ID，但这项研究的结果表（约 5.9 万个基因）里没有这个 ID。它很可能不是真实存在的基因 ID。
- **GeneX：在这项研究里查不到。** 结果表里既没有这个基因符号，也没有对应的 ID。它更像占位名，不是正式基因符号。
- **ID 映射的范围有限。** 脚本只用这项研究自己发布的 Ensembl ID 和基因符号做映射，不猜旧别名，也不做全库 HGNC 标准化。
  - 所以对后两个输入来说，"查不到"只表示这项研究里没有记录。
  - 不代表该基因不表达，也不代表与疾病无关。

## 解读时请注意

- 校正 P 直接用来源对全部基因计算的结果，没有针对这 6 个输入重新校正。
- log2FC 在来源中已四舍五入到约一位小数。
- 这里只有一项研究，没有用第二项独立研究复核方向。如需复核，可以用 `--mode consistency` 再跑一次。
- 皮损中表达上调只说明表达和疾病相关，不能证明这些靶点致病，也不能说明药物作用的方向或疗效。

结果都在 `E:\Tsinghua\Classes\3.1\生信交叉\大作业\netpharm-demo\outputs\agent-runs\D\run-mapping-01\` 里：
- result.json
- expression_evidence.tsv
- comparisons.tsv
- report.md
