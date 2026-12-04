# IL6 查询报告

## 查询条件

- 组织：皮肤（Homo sapiens bulk 微阵列）。
- 疾病：银屑病；指定比较 `E-GEOD-14905:g3_g1`。
- 比较：银屑病病灶皮肤（n=33）对正常皮肤（n=21）。
- 目标基因：IL6；未将 IL6ST、IL6R 或 IL6-AS1 等相近符号当作 IL6。

## 判断

在指定比较中，IL6 的 log2FC 为 **-1.3**（定义为病灶/正常），说明病灶皮肤相对正常皮肤下调；Benjamini–Hochberg 校正 P 值为 **0.000871911796266178**，按 adjusted P ≤ 0.05 判定为显著。

## 证据来源

数值来自本地保存的 Expression Atlas analytics 原始表 `data/raw/E-GEOD-14905_A-AFFY-44-analytics.tsv`，表头为第 1 行，IL6 位于第 6851 行；筛选后的结果表为 `data/E-GEOD-14905_g3_g1.tsv`。研究页面：[Expression Atlas E-GEOD-14905](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)。比较元数据和样本量见 `comparisons.tsv`。

## 局限

该结果是 Atlas 发布的单研究、bulk Affymetrix 微阵列统计值；log2FC 约保留一位小数，未对 IL6 查询子集重新校正，也未重新拟合模型。结果支持该研究中的方向和显著性，不等同于跨研究合并效应。
