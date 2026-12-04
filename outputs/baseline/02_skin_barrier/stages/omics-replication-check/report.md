# 疾病表达证据：跨平台方向复核

生成 Skill：`omics-validation` · 入口：`scripts/run.py`

运行状态：partial

1 项研究；0 个不同基因同向重复显著，0 个不同基因方向冲突。

所有输出路径相对于本报告所在目录。结果按输入顺序展示，不是基因重要性排序。

## 候选比较

| 比较 ID | 测量技术 | 组织 | 疾病组 | 对照组 | 样本数 疾病/对照 | 测量记录数 |
| --- | --- | --- | --- | --- | --- | --- |
| E-GEOD-54456:g2_g1 | bulk_rna_seq | skin | lesional skin; psoriasis | normal; normal | 92/82 | 95/84 |

## 跨研究汇总

方向一致不等于两项研究均显著；相反方向即使其中一项不显著，也记录为方向冲突。

| 输入 | 基因 | 方向分类 | 有方向研究数 / 所选研究数 | 重复显著支持 | 显著反向证据 |
| --- | --- | --- | --- | --- | --- |
| FLG | FLG | single_study | 1/1 | False | False |
| LOR | NA | insufficient | 0/1 | False | False |
| IVL | IVL | single_study | 1/1 | False | False |
| KRT16 | KRT16 | single_study | 1/1 | False | False |
| KRT17 | KRT17 | single_study | 1/1 | False | False |
| S100A7 | S100A7 | single_study | 1/1 | False | False |
| DEFB4A | DEFB4A | single_study | 1/1 | False | False |
| KRT10 | KRT10 | single_study | 1/1 | False | False |
| CLDN1 | CLDN1 | single_study | 1/1 | False | False |
| DSG1 | DSG1 | single_study | 1/1 | False | False |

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

状态：significant=显著；not_significant=不显著；not_in_result=结果表无匹配记录；
missing_statistics=缺少效应量或校正 P；ambiguous_id=一个符号对应多个 ID，需要指定 Ensembl ID。
ambiguous_measurement=来源同一基因存在多个测量记录，保留歧义而不任意挑选。
zero_reported=来源报告为零，可能受舍入影响。NA 表示缺失。重复输入保留，独立基因计数去重。

## 数据来源与版本

- [E-GEOD-54456](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-54456)；[原始统计表](https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-54456/E-GEOD-54456-analytics.tsv)
- 上游 Last-Modified：Tue, 14 Dec 2021 18:01:25 GMT；下载时间：2026-09-26T02:04:51.970120+00:00
- 原始表 SHA256：3bb86fb04ab3f670b77c4665b4cafd39f6888acc73abfd6b7a3e973d74d83650
- 对比定义：test (psoriasis lesional skin) / reference (normal skin)；校正：Benjamini-Hochberg FDR (Atlas FAQ)

## 局限

- 沿用来源对完整分析基因集计算的校正 P 值，不对候选靶点子集重新校正。
- 方向由来源 log2FC 符号决定，显著性单独按 adjusted_p < alpha 判断；不额外设置效应量门槛。
- 结果表无记录不等于零表达或无疾病关联；不显著也不能证明没有作用。
- 疾病组织表达关联不能证明药物作用方向、靶点因果性或疗效；bulk 结果可能受细胞组成影响。
- ID 映射仅使用当前研究发布的 Ensembl ID 与基因符号；不猜测旧别名或进行全库 HGNC 标准化。
- 使用 Atlas 标准 analytics 发布值；log2FC 已取整到约一位小数，零值不能证明生物学无变化。
- 95/84 条测序记录对应 92/82 个 GSM 样本；本程序不重新建模技术重复或样本协变量。
- 来源统计方法以该研究 analysis-methods 文件为准（DESeq2 1.10.1），不使用 FAQ 的旧通用 DESeq 描述。
