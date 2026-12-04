# 银屑病可用研究清单

## 查询条件

用户询问“银屑病有哪些可用研究？先列出让我选，先别查基因”。本次仅在本题提供的本地目录中按疾病名称 psoriasis/银屑病筛选研究，未执行基因查询或差异表达匹配。

## 可选研究

当前目录包含 1 个已核查比较：

- **E-GEOD-54456:g2_g1（数据集 E-GEOD-54456）**：人类皮肤 bulk RNA-seq；银屑病皮损（lesional skin; psoriasis）对正常皮肤（normal; normal），疾病组 92 个 GSM、对照组 82 个 GSM。来源为 Expression Atlas，研究页面：[E-GEOD-54456](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456)；对应 GEO：[GSE54456](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE54456)。

样本量按唯一 SDRF Assay Name（GSM）计，而不是测序 run 数；目录同时记录疾病/对照测序记录数为 95/84。

## 当前判断与下一步

这 1 个比较是当前本地目录中可用于银屑病皮肤疾病/对照分析的候选。请先选择比较（例如回复 `E-GEOD-54456:g2_g1`）；收到选择后再按该比较查询指定基因。

## 未完成项与局限

- 本轮按要求未查基因，因此没有 log₂FC、校正 P 值或显著性判断；`expression_evidence.tsv` 仅保留表头。
- 目录采用 Expression Atlas 发布的 analytics 值；其 log₂FC 约取整到一位小数，统计方法和其他限制以 `data/catalog.json` 记录为准。
- 本报告仅覆盖本题提供的数据目录，不代表外部数据库中所有银屑病研究。

## 证据

- `data/catalog.json`：研究元数据、样本量、比较定义与来源链接。
- `data/raw/E-GEOD-54456-analytics.tsv`：该比较的原始统计表；本轮未读取具体基因行。
