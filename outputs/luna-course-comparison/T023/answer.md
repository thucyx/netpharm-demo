已按 `omics-validation` Skill 完成两个独立研究复核。研究均为人类银屑病病灶皮肤 vs 健康皮肤：

| 基因 | GSE54456：log2FC / 校正P | GSE14905：log2FC / 校正P | 结论 |
|---|---:|---:|---|
| IL17A | +6.7 / 7.62×10⁻¹³¹ | +0.9 / 1.17×10⁻⁴ | 两项均显著上调；可确定为跨研究重复上调 |
| IL6 | +2.6 / 2.19×10⁻³⁶ | −1.3 / 8.72×10⁻⁴ | 两项均显著但方向相反；结果冲突，不能确定方向 |
| CACNG3 | +0.1 / 缺失 | 0.0 / 0.3671 | 第一项缺校正P，第二项不显著且报告为零；缺少完整重复证据，不能确定变化 |
| GeneX | 无记录 | 无记录 | 两项结果表均未匹配；不能解释为无变化，需确认基因符号/ID |

补充说明：

- GSE54456 为 bulk RNA-seq（银屑病/对照 92/82）；GSE14905 为 bulk 微阵列（33/21）。
- CACNG3 的 RNA-seq 结果有 log2FC（+0.1）但无校正 P，因此不能判定显著性。
- 这些是 bulk 组织表达关联，不能直接证明致病因果或药物疗效。
- 完整结果已保存于 `artifacts/t023_consistency/`，包括 `result.json`、`expression_evidence.tsv`、`consistency.tsv`、`comparisons.tsv` 和 `report.md`。
