# IL6 皮肤组织查询报告

## 查询条件

- 基因：`IL6`（精确基因符号，不把 `IL6ST`、`IL6R` 等近似符号计入）
- 组织：皮肤（skin）
- 疾病：银屑病（psoriasis）
- 指定比较：`E-GEOD-14905:g3_g1`
- 组别：银屑病病灶皮肤（33 个样本） vs 正常皮肤（21 个样本）

## 判断

在该 Expression Atlas 比较中，IL6 的 `log2FC=-1.3`（病灶/正常），方向为下调；Benjamini–Hochberg 调整 P 值为 `0.000871911796266178`，按调整 P ≤ 0.05 判定显著。

## 证据来源

原始统计表为 `data/raw/E-GEOD-14905_A-AFFY-44-analytics.tsv`，IL6 对应统计表第 6851 行（表头计第 1 行），探针 `205207_at`。目录元数据及比较定义见 `data/catalog_replication.json`；公开结果页为 [Expression Atlas E-GEOD-14905](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)。

## 缺失项与局限

本次只查询用户指定的一个比较和一个基因，没有进行跨研究合并或重新统计。数据是 bulk 微阵列，效应量继承 Atlas 发布精度，结论不外推到其他组织、平台或非病灶皮肤。
