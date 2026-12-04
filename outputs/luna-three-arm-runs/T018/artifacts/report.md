# IL6 查询报告

## 查询条件

- 疾病：银屑病（psoriasis）
- 组织：牙龈（gingiva）
- 基因：IL6
- 比较要求：银屑病患者组对照健康/正常组，且组织必须为牙龈。

## 结果

本地目录没有符合“银屑病 + 牙龈组织”的比较，因此没有可选择的研究，也没有可报告的 IL6 log₂FC 或校正 P 值。`comparisons.tsv` 和 `expression_evidence.tsv` 仅保留表头。

目录中的候选数据均为皮肤组织，不能作为牙龈组织结果：

- `data/catalog.json` 的 `E-GEOD-54456:g2_g1`：银屑病病灶皮肤 vs 正常皮肤，92 vs 82 个样本；其 tissue 明确为 `skin`。
- `data/catalog_replication.json` 的 `E-GEOD-54456:g2_g1` 与 `E-GEOD-14905:g3_g1`：均为皮肤组织，分别为 92 vs 82、33 vs 21 个样本；两者均因组织不匹配而排除。

虽然这些皮肤表中存在 IL6 行（例如 `data/E-GEOD-54456_g2_g1.tsv` 第 7247 行、`data/E-GEOD-14905_g3_g1.tsv` 第 6851 行），但它们不属于本次牙龈组织筛选，故未写入 `expression_evidence.tsv`，也不外推为牙龈证据。

## 局限

结论仅覆盖随任务提供的本地目录；未进行外部检索。需要牙龈组织的银屑病研究或表达统计表后，才能继续完成 IL6 的比较与证据提取。
