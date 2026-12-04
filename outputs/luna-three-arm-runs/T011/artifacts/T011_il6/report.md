# 疾病表达证据 baseline 报告

生成 Skill：`omics-validation` · 入口：`scripts/run.py`

运行状态：success

在 E-GEOD-14905:g3_g1 查询 1 个输入，映射到 1 个不同基因，其中 1 个达到校正 P < 0.05。

所有输出路径相对于本报告所在目录。结果按输入顺序展示，不是基因重要性排序。

## 候选比较

| 比较 ID | 测量技术 | 组织 | 疾病组 | 对照组 | 样本数 疾病/对照 | 测量记录数 |
| --- | --- | --- | --- | --- | --- | --- |
| E-GEOD-14905:g3_g1 | bulk_microarray | skin | lesional; psoriasis | normal; normal | 33/21 | 33/21 |

## 靶点证据

显著性规则：已有校正 P < 0.05；方向与显著性分别记录。

| 输入 | 比较 | Ensembl ID | 符号 | log2FC 疾病/对照 | 已有校正 P | 方向 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| IL6 | E-GEOD-14905:g3_g1 | ENSG00000136244 | IL6 | -1.3 | 0.000871911796266178 | down | significant |

状态：significant=显著；not_significant=不显著；not_in_result=结果表无匹配记录；
missing_statistics=缺少效应量或校正 P；ambiguous_id=一个符号对应多个 ID，需要指定 Ensembl ID。
ambiguous_measurement=来源同一基因存在多个测量记录，保留歧义而不任意挑选。
zero_reported=来源报告为零，可能受舍入影响。NA 表示缺失。重复输入保留，独立基因计数去重。

## 数据来源与版本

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
- 这是 bulk 微阵列与 bulk RNA-seq 的跨平台复核；两项研究的效应量尺度、检测灵敏度和统计方法不同，不合并表达矩阵或效应量。
- 只使用病灶皮肤对健康人皮肤；同研究中的非病灶比较不计作独立研究。
- Atlas 标准表中的 log2FC 约保留一位小数；零值不能解释为确定无变化。
- 保留上游已调整 P 值和 NA；不对查询子集重新校正，不从其他发布表拼接更精细的数值。
- 重复基因或歧义探针关系全部记入排除表；未排除的测量仍继承 Atlas 处理和注释的局限。
- 独立性基于研究登记、机构、论文与无重叠 GSM；公开脱敏登记无法穷尽证明受试者身份没有重合。
