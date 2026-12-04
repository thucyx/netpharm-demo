---
name: omics-validation
description: 给定疾病（名称或 ID）、候选靶点列表和可选组织/比较 ID，从公开转录组研究的疾病-对照比较中查询每个靶点的表达变化（log2FC、来源校正 P、方向、缺失状态），并可用第二项独立研究复核方向。用于网络药理学中"候选靶点在疾病组织中是否有表达证据"的问题。当前随包数据覆盖银屑病（EFO:0000676）皮损 vs 健康皮肤；其他疾病或组织会如实返回 skipped。
---

# 组学表达证据验证（第四组）

把用户的自然语言问题转成一次脚本调用，读结果，再用中文解释。数值全部来自脚本输出，不要自己补数。

## 1. 从问题中提取输入

| 字段 | 必需 | 说明 |
| --- | --- | --- |
| disease | 是 | 疾病名称、别名或 ID，例如 `银屑病`、`psoriasis`、`EFO:0000676` |
| targets | query 必填 | 基因符号或 Ensembl ID（可带版本号），大小写不敏感。仅列候选的 studies 只需 disease，可附组织与物种 |
| species | 否 | 默认人类；用户指定其他物种时保留条件 |
| tissue | 否 | 例如 `皮肤`/`skin`。保留用户指定的组织；未指定时省略 --tissue，答复中再注明所选研究的实际组织 |
| mode | 否 | 默认 `baseline`（单项 RNA-seq 研究）；用户要求"独立研究/重复验证/跨研究比较"时用 `consistency` |
| comparison_id / comparison_ids | 否 | 用户已选定比较时才传：baseline 用 `--comparison-id <ID>`，consistency 用 `--comparison-ids <ID1> <ID2>` |
| alpha | 否 | 显著性阈值，默认 0.05 |

## 2. 运行

从项目根目录执行，需要 Python 3.9+。Windows 上若没有 `python` 命令，请用 `py -3 -X utf8`，或使用当前宿主提供的 Python 解释器绝对路径。在 PowerShell 读取中文结果用 `Get-Content -Raw -Encoding utf8`。

```powershell
# 单研究查询
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/single-example

# 加入第二项独立研究复核方向
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/cross-study-example

# 只列出可选的研究/比较，让用户挑（不取基因统计）
python -X utf8 .agents/skills/omics-validation/scripts/run.py studies --disease 银屑病 --tissue 皮肤 --output-dir outputs/study-list-example
```

基因很多时用 `--targets-file genes.txt`（UTF-8，每行一个），或把字段写进 JSON 后用 `--input query.json`（字段见 [references/interface.md](references/interface.md)）。每次运行用一个新的输出目录。

## 3. 读输出

每个输出目录都有下面这些文件：

| 文件 | 内容 |
| --- | --- |
| `result.json` | 统一结构：`skill`、`status`、`summary`、`data`、`evidence`、`warnings`、`artifacts` |
| `comparisons.tsv` | 候选比较：数据集、组织、疾病组/对照组、样本量、平台、来源链接 |
| `expression_evidence.tsv` | 每个输入 × 每个比较：log2FC、来源校正 P、方向、状态、源文件行号 |
| `report.md` | 可读摘要、数据来源与版本、方法限制 |
| `consistency.tsv` | 仅 consistency 模式：每个基因的跨研究方向与重复显著判断 |

只有读到了本次运行的 result.json，才报告运行状态。命令未执行或文件未生成时，说明具体故障。

先看 `status` 和 `summary`（summary 已列出缺失/歧义的基因），再读 `expression_evidence.tsv`。

| status | 含义 | 你该怎么做 |
| --- | --- | --- |
| `success` | 所有输入都有完整统计 | 直接汇报 |
| `partial` | 部分证据或待选比较 | 先读 `data.validation`。有证据行时解释已完成的比较和缺失项。跨研究完成后 `selected` 也为空。仅当没有证据行且提示待选时，列出候选和分组并等待选择 |
| `skipped` | 没有满足疾病/组织/物种条件的数据 | 如实说没有适用数据，并说明当前覆盖范围（summary 里有），不要放宽条件 |
| `error` | 输入非法或缓存损坏（退出码 1） | 报告错误信息，不要用模型补数 |

逐基因状态：`significant`（校正 P < alpha）、`not_significant`、`missing_statistics`（有记录但缺效应量或校正 P）、`not_in_result`（结果表中没有该基因）、`ambiguous_id`（一个符号对应多个 ID）、`ambiguous_measurement`（微阵列多探针，不挑选）。来源四舍五入后为 0 的效应量记为方向 `zero_reported`。

## 4. 回答用户

用户在候选中选定一项时，保留原靶点、物种和组织，用 `query --comparison-id` 加完整 ID 查询该项。明确要求查微阵列时也可这样选择。只列研究时可直接运行 `studies`，无需占位基因。

- 用表格列出每个基因：log2FC、校正 P、方向（皮损相对对照）、状态；注明研究 ID、平台和样本量。
- consistency 模式再说明：哪些基因在两项研究同向且各自显著（`replicated_significance=true`），哪些方向相反；只有 `significant_direction_conflict=true` 才能说"显著冲突"。
- 遇到 missing_statistics 时按该行分别指出缺哪一列，并保留另一列的数值和方向。缺失、不显著、歧义要分开解释，NA 不能说成 0，"没找到"也不能说成"没有变化"。
- 沿用来源对全基因集计算的校正 P，不对候选子集重新校正；不合并两项研究的 P 值或效应量。
- 表达关联不等于致病因果或药物疗效，结论里要写明这一点。
- 最后附上输出目录路径。

## 5. 示例

课程示例：`$omics-validation 对GeneA、GeneB、GeneX，在"演示病"gingiva组织中有哪些表达变化证据？`

```powershell
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 演示病 --tissue gingiva --targets GeneA GeneB GeneX --output-dir outputs/course-example
```

返回 `skipped`："本地限定目录没有覆盖此疾病。当前本地目录仅覆盖：psoriasis（EFO:0000676）/ skin。" 应回答：没有找到"演示病"在牙龈组织中的疾病-对照表达数据，因此三个基因都没有证据；不能用其他疾病或组织代替。

其他示例输入在 `examples/`：`01_inflammation.json`（炎症 10 基因）、`02_skin_barrier.json`（指定 comparison_id）、`03_mapping_and_missing.json`（别名、Ensembl 版本、未知基因）、`04_no_matching_tissue.json`（组织不匹配）。

## 6. 其他

- 数据下载/重建、逐步运行记录（`pipeline` 子命令）见 [references/maintenance.md](references/maintenance.md)；只有用户要求刷新数据时才用 `fetch --refresh`。
- 研究选择依据（为什么选这两项研究、样本独立性、探针歧义）见 [references/replication-source-selection.md](references/replication-source-selection.md)。
- 需要图表时可接着用 `$omics-visualization`；需要写成带出处的报告时用 `$omics-research-report`。核心查询不依赖它们。
