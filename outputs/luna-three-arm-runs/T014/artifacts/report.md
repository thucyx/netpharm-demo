# IL6 皮肤组织表达查询报告

## 查询条件

- 组织：皮肤（skin）。
- 基因：IL6。
- 疾病与比较：银屑病，指定比较 `E-GEOD-14905:g3_g1`。
- 比较方向：银屑病病灶皮肤（test）相对健康正常皮肤（reference）。

## 选择的研究与样本

已按用户指定选择 E-GEOD-14905（GSE14905）的 `g3_g1` 比较。该比较为人类皮肤 bulk 微阵列（Affymetrix Human Genome U133 Plus 2.0）；病灶银屑病组 33 个样本，正常对照组 21 个样本。样本数按唯一 SDRF Source Name / GEO GSM 统计。

## IL6 结果

IL6 的 log2FC 为 **-1.3**（定义为病灶银屑病皮肤 / 健康正常皮肤），方向为病灶组下调；Benjamini–Hochberg 校正 P 为 **0.000871911796266178**，按 0.05 阈值显著。该记录来自原始 Atlas analytics 表第 **6851 行**（表头为第 1 行），探针为 `205207_at`，基因 ID 为 `ENSG00000136244`。

因此，在该指定皮肤组织比较中，数据支持 IL6 在银屑病病灶皮肤相对正常皮肤降低；这里的判断是该研究的差异表达结果，不是跨研究合并效应。

## 证据来源

- 研究目录：`data/catalog_replication.json`，比较 ID `E-GEOD-14905:g3_g1`。
- 已整理结果：`data/E-GEOD-14905_g3_g1.tsv`。
- 原始统计表：`data/raw/E-GEOD-14905_A-AFFY-44-analytics.tsv`，第 6851 行。
- Expression Atlas 研究页：https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905
- 原始 analytics 下载：https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-14905/E-GEOD-14905_A-AFFY-44-analytics.tsv

## 局限

- Atlas 表中的 log2FC 按目录说明约保留一位小数；不能据此推断更精细的效应量。
- 这是 bulk 微阵列比较，结果受平台检测范围及原研究设计影响。
- 未对单个基因查询子集重新进行多重校正，也未合并其他研究。
- 结论仅针对指定的 `g3_g1`（病灶 vs 正常）比较，不代表非病灶皮肤或其他比较。
