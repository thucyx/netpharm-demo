# B：人类银屑病皮损表达证据与独立研究复核

查询为人类皮肤，皮损相对正常对照，consistency 模式比较独立研究 E-GEOD-54456（bulk RNA-seq，皮损 92、对照 82）与 E-GEOD-14905（bulk microarray，皮损 33、对照 21）。log2FC 为皮损相对对照；校正 P 沿用各来源全基因集的 Benjamini–Hochberg FDR。

|靶点|E-GEOD-54456 log2FC / adj.P / 方向|E-GEOD-14905 log2FC / adj.P / 方向|结论|
|---|---|---|---|
|IL17A|6.7 / 7.62148851589926e-131 / 上调|0.9 / 0.000116888390863801 / 上调|两研究同向且各自显著，重复支持|
|IL6|2.6 / 2.19271784286804e-36 / 上调|-1.3 / 0.000871911796266178 / 下调|两研究均显著但方向相反；这是显著方向冲突|
|FLG|-0.9 / 3.497798612311e-10 / 下调|0.4 / 0.270966939265776 / 上调|方向不一致，但仅前者显著，不能称显著冲突|
|ITGB1|-0.3 / 2.43473202806208e-08 / 下调|未判定（多探针歧义）|单研究有显著下调；另一研究有多个探针，未擅自挑选|
|CACNG3|0.1 / NA / 记录但缺效应量或校正 P|0.0 / 0.367088794328598 / `zero_reported`、不显著|无重复显著支持；NA 不是 0|
|GeneX|结果表无记录|结果表无记录|两项研究均缺失，不能据此说无变化|

概要分类：IL17A 为 `concordant_up` 且 `replicated_significance=true`；IL6 为 `discordant` 且 `significant_direction_conflict=true`；FLG 为方向不一致但不构成显著冲突；ITGB1、CACNG3 只有部分可用统计；GeneX 为 `insufficient`。结果是表达关联证据，不是致病因果或治疗疗效结论，bulk 结果也可能受细胞组成影响。

机器结果：`result.json`、`expression_evidence.tsv`、`consistency.tsv`、`comparisons.tsv`。
