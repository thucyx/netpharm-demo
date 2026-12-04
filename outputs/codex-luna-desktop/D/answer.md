# D：银屑病候选短用例

默认 baseline 查询人类皮肤银屑病皮损 vs 正常皮肤，脚本选用 E-GEOD-54456:g2_g1。

|输入|映射/结果|
|---|---|
|il17a|映射 IL17A（ENSG00000112115），log2FC 6.7，上调，校正 P 7.62148851589926e-131，`significant`|
|ENSG00000112115.1|去版本后映射同一 IL17A，log2FC 6.7，上调，校正 P 7.62148851589926e-131，`significant`；与 il17a 的同一记录标为 duplicate|
|CACNG3|有记录、方向上调（log2FC 0.1），但缺效应量或校正 P，`missing_statistics`|
|GeneX|结果表无记录，`not_in_result`；不能解读为无变化|

机器结果：`result.json`、`expression_evidence.tsv`、`comparisons.tsv`。
