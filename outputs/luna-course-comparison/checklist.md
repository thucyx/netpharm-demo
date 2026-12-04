请在 artifacts/ 中交付下列四份可打开的结果文件，并在最终答复中用中文回答科研问题。文件可以集中放在 artifacts/ 的一个子目录中。

1. result.json。提供 skill、status、summary、data、evidence、warnings、artifacts 字段。skill 如实注明本次处理方式；status 使用 success、partial、skipped 或 error；artifacts 给出实际文件的相对路径。
2. comparisons.tsv。逐项列出符合请求的比较，注明比较及数据集 ID、组织、疾病组和对照组、两组样本量与来源。
3. expression_evidence.tsv。对已选择的比较，逐输入列出基因、比较 ID、log₂FC、来源校正 P、变化方向、显著或缺失状态，以及可复查的来源文件或链接与原始统计表行号（表头算第 1 行）。无法匹配或统计量缺失时如实标记，未有对应的源行可留空。未进行基因查询时保留表头。
4. report.md。说明查询条件、选择的研究或候选、能得出的判断、缺失项和局限，注明证据来源。若没有适用数据或需要等待选择，请如实说明。
