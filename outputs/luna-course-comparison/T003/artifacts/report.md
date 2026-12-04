# 银屑病基因表达变化复核

## 查询条件

比较银屑病病灶皮肤与健康/正常皮肤，查询 IL17A、IL6、CACNG3、GeneX。采用两个独立研究：E-GEOD-54456（GSE54456，bulk RNA-seq，病灶 n=92、对照 n=82）和 E-GEOD-14905（GSE14905，bulk 微阵列，病灶 n=33、对照 n=21）。log2FC 定义为病灶/对照，显著性阈值为来源提供的 adjusted P < 0.05。

## 可以确定的结果

- **IL17A：两项研究均上调且显著。** GSE54456 log2FC=6.7，adjusted P=7.62×10^-131；GSE14905 log2FC=0.9，adjusted P=1.17×10^-4。因此方向在两个独立研究中一致。
- **IL6：两项研究各自显著，但方向不一致。** GSE54456 为上调（2.6，2.19×10^-36），GSE14905 为下调（-1.3，8.72×10^-4）。可以确定两表各自报告了显著差异，不能确定一个跨研究一致的方向。
- **CACNG3：没有可确认的跨研究显著变化。** GSE54456 的 log2FC=0.1，但 adjusted P 为 NA；GSE14905 log2FC=0（发布值，可能是四舍五入）且 adjusted P=0.367，未达显著。

## 缺失与局限

- **GeneX：两项来源结果表均无匹配行**，没有 log2FC 或 adjusted P；不能把缺行解释为无变化。
- Atlas 的 log2FC 为约一位小数的发布值；0 或接近 0 不能证明精确无变化。两平台统计方法与尺度不同，未进行合并分析。
- 证据文件记录了每条结果的本地源文件和原始统计表行号：`expression_evidence.tsv`。研究元数据和样本量见 `comparisons.tsv`。来源链接为 [E-GEOD-54456](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456) 和 [E-GEOD-14905](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)。
