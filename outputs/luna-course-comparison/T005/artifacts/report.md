# 银屑病可用研究（供选择）

## 查询条件

用户问题是“银屑病有哪些可用研究？先列出让我选，先别查基因。”本次仅在本地目录 `data/` 的研究目录与随附原始登记文件中筛选人类、皮肤、银屑病病灶对健康/正常皮肤的 bulk 转录组研究；没有进行基因查询、效应量提取或显著性判断。

## 可选研究

1. **E-GEOD-54456 / GSE54456**：RNA-seq，病灶银屑病皮肤 vs 正常皮肤；92 个疾病样本、82 个对照样本（按唯一 GSM/Assay Name；测序记录为 95/84）。登记机构为 University of Michigan。Expression Atlas：[实验页](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456)，论文：[PMID 24441097](https://pubmed.ncbi.nlm.nih.gov/24441097/)。
2. **E-GEOD-14905 / GSE14905**：Affymetrix Human Genome U133 Plus 2.0 微阵列，病灶银屑病皮肤 vs 正常健康皮肤；33 个疾病样本、21 个正常样本。登记机构为 MedImmune, LLC。Expression Atlas：[实验页](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)，论文：[PMID 18648529](https://pubmed.ncbi.nlm.nih.gov/18648529/)。该研究原始设计还包含同一银屑病患者的非病灶样本，但本次目录选择的是病灶 vs 正常对照比较。

## 当前能得出的判断

两项研究均符合“人类银屑病皮肤病灶 vs 健康/正常皮肤对照”的选择条件，可分别作为 RNA-seq 基线和独立微阵列跨平台复核。两项研究的效应量和统计结果尚未按用户要求查询，因此不能据此判断任何具体基因上调、下调或显著。

## 缺失项与局限

- 尚未选择具体研究，也未查询任何基因；`expression_evidence.tsv` 仅保留表头。
- 两项研究平台、样本来源和统计流程不同，不应在未进一步分析前合并效应量或 P 值。
- 样本量按目录规定的唯一样本标识统计，不等同于测序运行数。
- 详细的来源文件、统计字段和目录校验信息见 `data/catalog_replication.json` 及 `data/raw/`；逐项候选及样本信息见 `comparisons.tsv`。
