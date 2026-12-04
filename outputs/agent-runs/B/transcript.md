# 用例 B：银屑病皮损：单研究 + 独立研究复核

- Agent：Claude Code 子代理（general-purpose，全新上下文），模型 `claude-opus-5-5`
- 用时：46.8 秒

## 用户请求

$omics-validation 帮我查 IL17A、IL6、FLG、ITGB1、CACNG3、GeneX 在银屑病皮损里的表达变化，再用另一项独立研究看看方向是否一致，哪些结论靠得住？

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

### 第 2 步 · Bash（第 11.0 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo" && ls outputs/agent-runs/B/ 2>/dev/null; python -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG ITGB1 CACNG3 GeneX --output-dir outputs/agent-runs/B/consistency-run-01; echo EXIT=$?
```

输出：

```text
在 2 个登记的独立研究中查询 6 个输入；1 个不同基因获得同方向重复显著支持，2 个不同基因出现方向冲突；结果表无记录：GeneX；缺效应量或校正P：CACNG3；多测量歧义：ITGB1。
EXIT=0
```

### 第 3 步 · Bash（第 19.7 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/outputs/agent-runs/B/consistency-run-01" && ls && cat result.json && echo ---- && cat comparisons.tsv && echo ---- && cat expression_evidence.tsv && echo ---- && cat consistency.tsv && echo ---- && cat report.md
```

输出：

```text
（输出超过 50 KB，Agent 只看到了截断提示，随后改为分别读取各文件。）
```

### 第 4 步 · Bash（第 26.2 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/outputs/agent-runs/B/consistency-run-01" && cat comparisons.tsv && echo ---- && cat expression_evidence.tsv && echo ---- && cat consistency.tsv && echo ---- && cat report.md; python -X utf8 -c "import json;d=json.load(open('result.json',encoding='utf-8'));print(d['warnings']);print(d['data'].keys())"
```

输出：

```text
id	dataset_id	disease_id	species	tissue	assay	contrast	test_group	reference_group	disease_n	control_n	disease_runs	control_runs	source	source_url	results_url	source_version	retrieved_at	log2fc_definition	adjustment_method	results_file	raw_sha256	independent_study_id	comparability_group	disease_assays	control_assays	excluded_file	producer_skill
E-GEOD-54456:g2_g1	E-GEOD-54456	EFO:0000676	Homo sapiens	skin	bulk_rna_seq	disease_vs_control	lesional skin; psoriasis	normal; normal	92	82	95	84	Expression Atlas	https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456	https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-54456/E-GEOD-54456-analytics.tsv	Tue, 14 Dec 2021 18:01:25 GMT	2026-09-26T02:04:51.970120+00:00	test (psoriasis lesional skin) / reference (normal skin)	Benjamini-Hochberg FDR (Atlas FAQ)	E-GEOD-54456_g2_g1.tsv	3bb86fb04ab3f670b77c4665b4cafd39f6888acc73abfd6b7a3e973d74d83650	GSE54456	psoriasis_lesional_skin_vs_healthy				omics-validation
E-GEOD-14905:g3_g1	E-GEOD-14905	EFO:0000676	Homo sapiens	skin	bulk_microarray	disease_vs_control	lesional; psoriasis	normal; normal	33	21			Expression Atlas	https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905	https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-14905/E-GEOD-14905_A-AFFY-44-analytics.tsv	Tue, 14 Dec 2021 17:37:07 GMT	2026-10-02T15:26:46.994573+00:00	test (psoriasis lesional skin) / reference (healthy normal skin)	Benjamini-Hochberg FDR (study analysis-methods.tsv)	E-GEOD-14905_g3_g1.tsv	2c7564f322bdb243b021152b354f509159c30957ddebd87feba623fa64a72880	GSE14905	psoriasis_lesional_skin_vs_healthy	33	21	E-GEOD-14905_g3_g1_excluded_measurements.json	omics-validation
----
input_target	normalized_target	gene_id	gene_symbol	mapping_status	candidate_gene_ids	comparison_id	dataset_id	species	tissue	test_group	reference_group	log2fc	adjusted_p	direction	status	duplicate_of	source_row	source_url	input_index	independent_study_id	assay	design_element	measurement_reason	candidate_probe_ids	source_rows	producer_skill
IL17A	IL17A	ENSG00000112115	IL17A	symbol	ENSG00000112115	E-GEOD-54456:g2_g1	E-GEOD-54456	Homo sapiens	skin	lesional skin; psoriasis	normal; normal	6.7	7.62148851589926e-131	up	significant		4003	https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-54456/E-GEOD-54456-analytics.tsv	0	GSE54456	bulk_rna_seq					omics-validation
IL17A	IL17A	ENSG00
…（共 12779 字符，展示前 2400）
```

## Agent 最终回答

我用 consistency 模式查了这 6 个基因，比较对象是银屑病（EFO:0000676）皮损和健康人皮肤，数据来自两项独立研究。运行状态是 `partial`：IL17A、IL6、FLG 两项研究都有完整统计；ITGB1、CACNG3 各只有一项研究能判断方向，GeneX 两项都没有记录。

**两项研究**
- 研究 1：E-GEOD-54456（GSE54456），bulk RNA-seq，皮损 92 例，对照 82 例（95/84 条测序记录）。
- 研究 2：E-GEOD-14905（GSE14905），Affymetrix 微阵列，皮损 33 例，对照 21 例。
- 两者都来自 Expression Atlas，校正 P 都是来源对全基因集算的 BH-FDR，没有对这 6 个基因重新校正。显著阈值为校正 P < 0.05。

**逐基因结果（皮损相对健康皮肤）**

| 基因 | 研究 1 log2FC / 校正 P / 状态 | 研究 2 log2FC / 校正 P / 状态 | 跨研究判断 |
| --- | --- | --- | --- |
| IL17A | 6.7 / 7.6e-131 / 上调，显著 | 0.9 / 1.2e-4 / 上调，显著（探针 216876_s_at） | 同向上调，两项各自显著 |
| IL6 | 2.6 / 2.2e-36 / 上调，显著 | -1.3 / 8.7e-4 / 下调，显著（探针 205207_at） | 方向相反，两项都显著，属于显著冲突 |
| FLG | -0.9 / 3.5e-10 / 下调，显著 | 0.4 / 0.27 / 上调，不显著（探针 215704_at） | 方向不一致，但研究 2 不显著，不算显著冲突 |
| ITGB1 | -0.3 / 2.4e-8 / 下调，显著 | NA，多测量歧义 | 只有研究 1 可用 |
| CACNG3 | 0.1 / NA / 缺校正 P | 0.0 / 0.37 / 来源报告为 0，不显著 | 证据不足 |
| GeneX | 结果表中无此基因 | 结果表中无此基因 | 无数据 |

**哪些结论靠得住**
1. **IL17A 最可靠。** 它是唯一满足"两项独立研究同向且各自显著"的基因，跨 RNA-seq 和微阵列两种平台都成立。可以说"银屑病皮损中 IL17A 表达上调"有重复证据。两项的 log2FC（6.7 和 0.9）尺度不同，不能直接比较或平均。
2. **IL6 不能下定论。** RNA-seq 显著上调，微阵列显著下调，是显著的方向冲突。不能只引用其中一项说它"上调"或"下调"。
3. **FLG 只算单研究证据。** 只有 RNA-seq 显著下调，微阵列是不显著的上调。可以说"一项研究提示下调，但未被独立研究重复"。
4. **ITGB1 只算单研究证据。** RNA-seq 显著下调，但幅度很小（log2FC -0.3）。微阵列里它对应两个探针（211945_s_at、230930_at），程序不挑选其中一个，所以没有复核结果。
5. **CACNG3 没有可用的显著性证据。** RNA-seq 缺校正 P，不能判断是否显著；微阵列报告值为 0.0，可能是舍入造成的，不能理解为"确定没有变化"。
6. **GeneX 是查不到，不是没变化。** 两项研究的结果表里都没有这个基因，可能是名称不规范或不在注释中，这不说明它在银屑病里不变化。

**几点限制**
- 这些是 bulk 组织层面的表达关联，可能受皮损中细胞组成变化影响。它不能证明靶点的致病因果，也不能说明药物作用方向或疗效。
- 两项研究的 P 值和效应量没有合并，只分别报告。
- "不显著"不等于"没有作用"，NA 也不等于 0。

所有文件都在 `E:\Tsinghua\Classes\3.1\生信交叉\大作业\netpharm-demo\outputs\agent-runs\B\consistency-run-01\`：
- `report.md`：可读摘要
- `expression_evidence.tsv`：逐基因、逐研究的统计
- `consistency.tsv`：跨研究判断
- `comparisons.tsv`：两项研究的信息
- `result.json`：完整结构化结果
