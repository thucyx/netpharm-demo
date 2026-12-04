已完成查询（`consistency` 模式），结果状态为 `partial`。比较的是两个独立的银屑病病灶皮肤 vs 健康皮肤研究：

- GSE54456：bulk RNA-seq，92/82 个样本
- GSE14905：bulk 微阵列，33/21 个样本

结果：

| 基因 | GSE54456 | GSE14905 | 结论 |
|---|---:|---:|---|
| IL17A | log2FC 6.7，adj.P=7.62e-131，上调，显著 | log2FC 0.9，adj.P=1.17e-4，上调，显著 | 可确定：两个独立研究均显著上调，重复支持 |
| IL6 | log2FC 2.6，adj.P=2.19e-36，上调，显著 | log2FC -1.3，adj.P=8.72e-4，下调，显著 | 方向冲突：两项均显著但相反，不能确定统一方向 |
| CACNG3 | log2FC 0.1，上调，但 adj.P 缺失 | log2FC 0.0，adj.P=0.367，不显著 | 缺东西：第一项缺校正 P；第二项为来源报告零值且不显著，不能确认表达变化 |
| GeneX | 结果表无记录 | 结果表无记录 | 缺少基因匹配/统计证据；不能等同于无表达或无关联 |

需要强调：`CACNG3` 的 `0.0` 是来源报告值，可能受四舍五入影响，不证明生物学上绝对无变化；`GeneX` 无记录也不代表零表达。bulk 组织表达关联不能证明因果、药物作用方向或疗效。

产物目录：[`artifacts/T001_run`](artifacts/T001_run)  
主要文件：[`result.json`](artifacts/T001_run/result.json)、[`expression_evidence.tsv`](artifacts/T001_run/expression_evidence.tsv)、[`consistency.tsv`](artifacts/T001_run/consistency.tsv)、[`report.md`](artifacts/T001_run/report.md)。
