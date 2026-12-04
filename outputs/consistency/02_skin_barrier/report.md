# 疾病表达证据：跨平台方向复核

生成 Skill：`omics-validation` · 入口：`scripts/run.py`

运行状态：partial

2 项研究；4 个不同基因同向重复显著，1 个不同基因方向冲突。

所有输出路径相对于本报告所在目录。结果按输入顺序展示，不是基因重要性排序。

## 候选比较

| 比较 ID | 测量技术 | 组织 | 疾病组 | 对照组 | 样本数 疾病/对照 | 测量记录数 |
| --- | --- | --- | --- | --- | --- | --- |
| E-GEOD-54456:g2_g1 | bulk_rna_seq | skin | lesional skin; psoriasis | normal; normal | 92/82 | 95/84 |
| E-GEOD-14905:g3_g1 | bulk_microarray | skin | lesional; psoriasis | normal; normal | 33/21 | 33/21 |

## 跨研究汇总

方向一致不等于两项研究均显著；相反方向即使其中一项不显著，也记录为方向冲突。

| 输入 | 基因 | 方向分类 | 有方向研究数 / 所选研究数 | 重复显著支持 | 显著反向证据 |
| --- | --- | --- | --- | --- | --- |
| FLG | FLG | discordant | 2/2 | False | False |
| LOR | NA | insufficient | 0/2 | False | False |
| IVL | IVL | concordant_up | 2/2 | True | False |
| KRT16 | KRT16 | concordant_up | 2/2 | True | False |
| KRT17 | KRT17 | concordant_up | 2/2 | True | False |
| S100A7 | S100A7 | single_study | 1/2 | False | False |
| DEFB4A | DEFB4A | single_study | 1/2 | False | False |
| KRT10 | KRT10 | concordant_up | 2/2 | False | False |
| CLDN1 | CLDN1 | concordant_down | 2/2 | True | False |
| DSG1 | DSG1 | concordant_up | 2/2 | False | False |

## 靶点证据

显著性规则：已有校正 P < 0.05；方向与显著性分别记录。

| 输入 | 比较 | Ensembl ID | 符号 | log2FC 疾病/对照 | 已有校正 P | 方向 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FLG | E-GEOD-54456:g2_g1 | ENSG00000143631 | FLG | -0.9 | 3.497798612311e-10 | down | significant |
| LOR | E-GEOD-54456:g2_g1 | NA | NA | NA | NA | NA | not_in_result |
| IVL | E-GEOD-54456:g2_g1 | ENSG00000163207 | IVL | 1.8 | 4.6872086594615e-81 | up | significant |
| KRT16 | E-GEOD-54456:g2_g1 | ENSG00000186832 | KRT16 | 5.3 | 1.06959399193826e-278 | up | significant |
| KRT17 | E-GEOD-54456:g2_g1 | ENSG00000128422 | KRT17 | 1.9 | 6.44150627177003e-43 | up | significant |
| S100A7 | E-GEOD-54456:g2_g1 | ENSG00000143556 | S100A7 | 6.8 | 1.59192684171881e-208 | up | significant |
| DEFB4A | E-GEOD-54456:g2_g1 | ENSG00000171711 | DEFB4A | 10.2 | 8.5293095808988e-255 | up | significant |
| KRT10 | E-GEOD-54456:g2_g1 | ENSG00000186395 | KRT10 | 0.2 | 0.00404848388308315 | up | significant |
| CLDN1 | E-GEOD-54456:g2_g1 | ENSG00000163347 | CLDN1 | -1.6 | 1.03933511843213e-138 | down | significant |
| DSG1 | E-GEOD-54456:g2_g1 | ENSG00000134760 | DSG1 | 0.1 | 0.510618479604194 | up | not_significant |
| FLG | E-GEOD-14905:g3_g1 | ENSG00000143631 | FLG | 0.4 | 0.270966939265776 | up | not_significant |
| LOR | E-GEOD-14905:g3_g1 | NA | NA | NA | NA | NA | not_in_result |
| IVL | E-GEOD-14905:g3_g1 | ENSG00000163207 | IVL | 2.3 | 2.90456096784292e-10 | up | significant |
| KRT16 | E-GEOD-14905:g3_g1 | ENSG00000186832 | KRT16 | 3.9 | 3.16155738107398e-13 | up | significant |
| KRT17 | E-GEOD-14905:g3_g1 | ENSG00000128422 | KRT17 | 1.3 | 1.10804914868811e-07 | up | significant |
| S100A7 | E-GEOD-14905:g3_g1 | NA | NA | NA | NA | NA | not_in_result |
| DEFB4A | E-GEOD-14905:g3_g1 | NA | NA | NA | NA | NA | not_in_result |
| KRT10 | E-GEOD-14905:g3_g1 | ENSG00000186395 | KRT10 | 0.1 | 0.0823378742270491 | up | not_significant |
| CLDN1 | E-GEOD-14905:g3_g1 | ENSG00000163347 | CLDN1 | -1.3 | 6.8999826122504e-10 | down | significant |
| DSG1 | E-GEOD-14905:g3_g1 | ENSG00000134760 | DSG1 | 0.1 | 0.424787028935355 | up | not_significant |

状态：significant=显著；not_significant=不显著；not_in_result=结果表无匹配记录；
missing_statistics=缺少效应量或校正 P；ambiguous_id=一个符号对应多个 ID，需要指定 Ensembl ID。
ambiguous_measurement=来源同一基因存在多个测量记录，保留歧义而不任意挑选。
zero_reported=来源报告为零，可能受舍入影响。NA 表示缺失。重复输入保留，独立基因计数去重。

## 数据来源与版本

- [E-GEOD-54456](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456)；[原始统计表](https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-54456/E-GEOD-54456-analytics.tsv)
- 上游 Last-Modified：Tue, 14 Dec 2021 18:01:25 GMT；下载时间：2026-09-26T02:04:51.970120+00:00
- 原始表 SHA256：3bb86fb04ab3f670b77c4665b4cafd39f6888acc73abfd6b7a3e973d74d83650
- 对比定义：test (psoriasis lesional skin) / reference (normal skin)；校正：Benjamini-Hochberg FDR (Atlas FAQ)
- [E-GEOD-14905](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)；[原始统计表](https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-14905/E-GEOD-14905_A-AFFY-44-analytics.tsv)
- 上游 Last-Modified：Tue, 14 Dec 2021 17:37:07 GMT；下载时间：2026-10-02T15:26:46.994573+00:00
- 原始表 SHA256：2c7564f322bdb243b021152b354f509159c30957ddebd87feba623fa64a72880
- 对比定义：test (psoriasis lesional skin) / reference (healthy normal skin)；校正：Benjamini-Hochberg FDR (study analysis-methods.tsv)
- 多测量歧义记录：E-GEOD-14905_g3_g1_excluded_measurements.json（位于技能的数据目录，原始测量值仍保留在来源表）

## 局限

- 沿用来源对完整分析基因集计算的校正 P 值，不对候选靶点子集重新校正。
- 方向由来源 log2FC 符号决定，显著性单独按 adjusted_p < alpha 判断；不额外设置效应量门槛。
- 结果表无记录不等于零表达或无疾病关联；不显著也不能证明没有作用。
- 疾病组织表达关联不能证明药物作用方向、靶点因果性或疗效；bulk 结果可能受细胞组成影响。
- ID 映射仅使用当前研究发布的 Ensembl ID 与基因符号；不猜测旧别名或进行全库 HGNC 标准化。
- 使用 Atlas 标准 analytics 发布值；log2FC 已取整到约一位小数，零值不能证明生物学无变化。
- 95/84 条测序记录对应 92/82 个 GSM 样本；本程序不重新建模技术重复或样本协变量。
- 来源统计方法以该研究 analysis-methods 文件为准（DESeq2 1.10.1），不使用 FAQ 的旧通用 DESeq 描述。
- 这是 bulk 微阵列与 bulk RNA-seq 的跨平台复核；两项研究的效应量尺度、检测灵敏度和统计方法不同，不合并表达矩阵或效应量。
- 只使用病灶皮肤对健康人皮肤；同研究中的非病灶比较不计作独立研究。
- Atlas 标准表中的 log2FC 约保留一位小数；零值不能解释为确定无变化。
- 保留上游已调整 P 值和 NA；不对查询子集重新校正，不从其他发布表拼接更精细的数值。
- 重复基因或歧义探针关系全部记入排除表；未排除的测量仍继承 Atlas 处理和注释的局限。
- 独立性基于研究登记、机构、论文与无重叠 GSM；公开脱敏登记无法穷尽证明受试者身份没有重合。
