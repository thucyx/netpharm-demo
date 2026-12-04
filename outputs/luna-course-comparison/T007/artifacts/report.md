# IL6 查询报告

## 查询条件

- 疾病：银屑病（psoriasis）
- 组织：牙龈（gingiva）
- 基因：IL6
- 数据范围：本地 `data/catalog.json` 与 `data/catalog_replication.json`

## 研究/比较选择

没有符合条件的比较。两个目录中登记的银屑病比较均为皮肤（`tissue: skin`），而不是牙龈：

- `E-GEOD-54456:g2_g1`：银屑病病灶皮肤 vs 正常皮肤，Expression Atlas。
- `E-GEOD-14905:g3_g1`：银屑病病灶皮肤 vs 正常皮肤，Expression Atlas。

## 判断

基于现有本地数据，无法判断银屑病患者牙龈组织中 IL6 的差异表达。皮肤结果不能替代牙龈组织证据，因此未将其列入比较或表达证据表。

## 缺失项与局限

本地目录没有银屑病牙龈组织的可用比较，也没有适用于该组织条件的 IL6 统计结果。`comparisons.tsv` 和 `expression_evidence.tsv` 仅保留表头，表示没有符合请求的记录，而不是 IL6 被证明无变化。

证据来源：`data/catalog.json`、`data/catalog_replication.json`（本地目录元数据）。
