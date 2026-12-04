# 回归复测：银屑病候选表达证据

按更新后的 Skill 对原话 `$omics-validation 看看银屑病的 il17a、ENSG00000112115.1、CACNG3 和 GeneX 的表达证据。` 解析并执行；原话未指定组织，因此命令省略 `--tissue`，脚本实际选择了人类 skin 的 E-GEOD-54456:g2_g1（银屑病皮损 vs 正常皮肤，bulk RNA-seq；皮损 92、对照 82 个 GSM 样本）。运行状态为 `partial`。

|输入|结果（皮损相对正常）|状态|
|---|---|---|
|il17a|映射 IL17A/ENSG00000112115；log2FC 6.7；上调；校正 P 7.62148851589926e-131|显著|
|ENSG00000112115.1|去版本后映射同一 IL17A；log2FC 6.7；上调；校正 P 7.62148851589926e-131|显著；与 il17a 为重复记录|
|CACNG3|映射 CACNG3/ENSG00000006116；log2FC 0.1；方向上调；校正 P 缺失|`missing_statistics`，不能判显著性|
|GeneX|结果表无记录|`not_in_result`，不能解读为无变化|

校正 P 沿用来源对完整分析基因集计算的 Benjamini–Hochberg FDR，未按候选子集重算。表达关联不等于致病因果、药物作用方向或疗效；Atlas log2FC 约取整到一位小数。

机器输出：`result.json`、`expression_evidence.tsv`、`comparisons.tsv`、`report.md`。
