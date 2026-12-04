# 疾病表达证据 baseline 报告

生成 Skill：`omics-validation` · 入口：`scripts/run.py`

运行状态：partial

2 个候选比较；请明确选择，不按显著性挑选研究。 本次只检索研究元数据，未执行基因取数。

所有输出路径相对于本报告所在目录。结果按输入顺序展示，不是基因重要性排序。

## 候选比较

| 比较 ID | 测量技术 | 组织 | 疾病组 | 对照组 | 样本数 疾病/对照 | 测量记录数 |
| --- | --- | --- | --- | --- | --- | --- |
| E-GEOD-54456:g2_g1 | bulk_rna_seq | skin | lesional skin; psoriasis | normal; normal | 92/82 | 95/84 |
| E-GEOD-14905:g3_g1 | bulk_microarray | skin | lesional; psoriasis | normal; normal | 33/21 | 33/21 |

## 靶点证据

显著性规则：已有校正 P < 0.05；方向与显著性分别记录。

| 输入 | 比较 | Ensembl ID | 符号 | log2FC 疾病/对照 | 已有校正 P | 方向 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |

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

