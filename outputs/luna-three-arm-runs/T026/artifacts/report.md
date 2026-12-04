# 银屑病表达变化复核报告

## 查询条件

查询基因：IL17A、IL6、CACNG3、GeneX。比较限定为人类皮肤 bulk 转录组中的银屑病病灶（lesional）对健康/正常皮肤（normal），显著性按各源表的 Benjamini–Hochberg 调整 P 值 ≤ 0.05。未合并两个研究的效应量或 P 值。

## 研究与证据

使用两个独立研究：E-GEOD-54456（bulk RNA-seq，病灶 n=92、对照 n=82；Expression Atlas，PMID:24441097）和 E-GEOD-14905（Affymetrix bulk 微阵列，病灶 n=33、对照 n=21；Expression Atlas，PMID:18648529）。完整样本与来源见 `comparisons.tsv`，逐基因原始统计表行号见 `expression_evidence.tsv`。

## 可以确定的结果

- **IL17A：** 两个独立研究均显著上调。E-GEOD-54456 的 log2FC=6.7、调整 P=7.62e-131；E-GEOD-14905 的 log2FC=0.9、调整 P=1.17e-4。因此，方向上的跨研究复核支持病灶皮肤 IL17A 上调。
- **IL6：** 两个研究都达到显著，但方向冲突：E-GEOD-54456 上调（log2FC=2.6，调整 P=2.19e-36），E-GEOD-14905 下调（log2FC=-1.3，调整 P=8.72e-4）。可确定“研究间存在显著差异”，不能确定统一的上调或下调方向。

## 缺少或不能确定的结果

- **CACNG3：** E-GEOD-14905 报告 log2FC=0、调整 P=0.367（不显著）；E-GEOD-54456 报告 log2FC=0.1，但调整 P 为 NA。因此不能完成两研究的一致显著性复核，也不能据此断言无变化。
- **GeneX：** 在两个提供的源统计表中均未找到匹配基因行；没有 log2FC 或调整 P，无法判断表达变化。可能需要确认基因符号/别名或补充能覆盖该基因的研究。

## 局限与证据来源

证据直接来自 `data/raw/E-GEOD-54456-analytics.tsv` 与 `data/raw/E-GEOD-14905_A-AFFY-44-analytics.tsv`；表头计为第 1 行的原始行号已列在 `expression_evidence.tsv`。两个研究跨平台，log2FC 的尺度和检测能力不可直接等同；Atlas 表中的 log2FC 约保留一位小数，报告的 0 不能证明生物学上绝对无变化。研究详情与比较定义来自 `data/catalog_replication.json`。
