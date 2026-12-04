---
name: omics-validation
description: 给定疾病（名称或 ID）、候选靶点列表和可选组织/比较 ID，从公开转录组研究的疾病-对照比较中查询每个靶点的表达变化（log2FC、来源校正 P、方向、缺失状态），并可用第二项独立研究复核方向。用于网络药理学中"候选靶点在疾病组织中是否有表达证据"的问题。可检索疾病严重程度与随访研究，支持银屑病轻重分组及银屑病、类风湿关节炎、克罗恩病、溃疡性结肠炎的治疗随访。当前病例对照数据覆盖银屑病（EFO:0000676）皮损 vs 健康皮肤；其他疾病或组织会如实返回 skipped。
---

# 组学表达证据验证（第四组）

常规病例对照请求，使用下方 `run.py ask` 入口，将用户原话逐字传给 `--question`。把疾病和靶点作为查询参数。只有用户明确要求按某组织查，才传 `--tissue`。研究目录里的组织只用于解释结果。程序检查组织词是否能回到原话，未通过会停止查询。

## 疾病进展、严重程度和随访

用户问轻重程度时，运行 scripts/run.py trend --mode severity --disease 银屑病 --targets IL6（替换为实际基因）。问治疗前后或随访时改用 followup，将 --disease 设置为用户给定的疾病。类风湿关节炎查滑膜；克罗恩病分别给出结肠和回肠；溃疡性结肠炎查结肠。各组织分别报告药物、随访周数和配对差值。用户限定组织时传 --tissue。用 --output 指定结果 JSON。每个探针单独报告，空列表表示没有可唯一归属的探针。严重程度报告重组减轻组的平均表达差；随访报告同一患者各周相对基线的平均变化和配对人数。两者均为描述性统计。
用户问查找新研究时，使用 trend --mode discover --disease psoriasis（其他疾病用相应英文名）在线搜索 GEO。核对候选的疾病、组织、阶段、时间、用药和患者编号后才能用于分析。询问未治疗自然病程时，说明现有随访均记录治疗过程，需另检索自然随访。网络不可用时说明在线检索失败，已核验的四个矩阵可离线查询。

## 1. 从问题中提取输入

| 字段 | 必需 | 说明 |
| --- | --- | --- |
| disease | 是 | 疾病名称、别名或 ID，例如 `银屑病`、`psoriasis`、`EFO:0000676` |
| targets | query 必填 | 基因符号或 Ensembl ID（可带版本号），大小写不敏感。仅列候选的 studies 只需 disease，可附组织与物种 |
| species | 否 | 默认人类；用户指定其他物种时保留条件 |
| tissue | 否 | 例如 `皮肤`/`skin`。按用户原话选取组织；未指定则省略。限定了皮肤或牙龈时可用常见中英文同义词，其余组织用原文名称 |
| mode | 否 | 默认 `baseline`（单项 RNA-seq 研究）；用户要求"独立研究/重复验证/跨研究比较"时用 `consistency` |
| comparison_id / comparison_ids | 否 | 用户已选定比较时才传：baseline 用 `--comparison-id <ID>`，consistency 用 `--comparison-ids <ID1> <ID2>` |
| alpha | 否 | 显著性阈值，默认 0.05 |

## 2. 运行

从项目根目录执行，需要 Python 3.9+。Windows 上若没有 `python` 命令，请用 `py -3 -X utf8`，或使用当前宿主提供的 Python 解释器绝对路径。在 PowerShell 读取中文结果用 `Get-Content -Raw -Encoding utf8`。

```powershell
# 用户只说疾病和基因：按疾病查询，组织留空
python -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '查银屑病中 IL17A、IL6、FLG 和 GeneX 的表达' --disease 银屑病 --targets IL17A IL6 FLG GeneX --output-dir outputs/single-example

# 用户要求用两项独立研究复核，没说组织：仍然留空
python -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '用两个研究复核银屑病中 IL17A、IL6、FLG 和 GeneX 的表达' --mode consistency --disease 银屑病 --targets IL17A IL6 FLG GeneX --output-dir outputs/cross-study-example

# 用户只想列出该疾病的研究：不查基因
python -X utf8 .agents/skills/omics-validation/scripts/run.py ask studies --question '银屑病有哪些研究？' --disease 银屑病 --output-dir outputs/study-list-example
```

命令中的 --question 替换为用户本次的完整原话，不得改写或补词。仅当用户明确沿用之前的组织限制时，同时附上包含该要求的上一条用户原话。校验报错后保持原话重新构建参数，禁止退回旧查询入口绕过校验。仅提到组织、否定组织或解除限制时，按用户意图决定是否筛选；意图有歧义可请用户澄清。基因很多时用 `--targets-file genes.txt`（UTF-8，每行一个），或把字段写进 JSON 后用 `--input query.json`（字段见 [references/interface.md](references/interface.md)）。每次运行用一个新的输出目录。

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

用户在候选中选定一项时，保留原靶点、物种和组织，用 `ask query --question 用户原话 --comparison-id` 加完整 ID 查询该项。明确要求查微阵列时也可这样选择。只列研究时可直接运行 `ask studies`，无需占位基因。

- 用表格列出每个基因：log2FC、校正 P、方向（皮损相对对照）、状态；注明研究 ID、平台和样本量。
- consistency 模式再说明：哪些基因在两项研究同向且各自显著（`replicated_significance=true`），哪些方向相反；只有 `significant_direction_conflict=true` 才能说"显著冲突"。
- 遇到 missing_statistics 时按该行分别指出缺哪一列，并保留另一列的数值和方向。缺失、不显著、歧义要分开解释，NA 不能说成 0，"没找到"也不能说成"没有变化"。
- 沿用来源对全基因集计算的校正 P，不对候选子集重新校正；不合并两项研究的 P 值或效应量。
- 表达关联不等于致病因果或药物疗效，结论里要写明这一点。
- 最后附上输出目录路径。

## 5. 示例

课程示例：`$omics-validation 对GeneA、GeneB、GeneX，在"演示病"gingiva组织中有哪些表达变化证据？`

```powershell
python -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '对GeneA、GeneB、GeneX，在“演示病”gingiva组织中有哪些表达变化证据？' --disease 演示病 --tissue gingiva --targets GeneA GeneB GeneX --output-dir outputs/course-example
```

返回 `skipped`："本地限定目录没有覆盖此疾病。当前本地目录仅覆盖：psoriasis（EFO:0000676）/ skin。" 应回答：没有找到"演示病"在牙龈组织中的疾病-对照表达数据，因此三个基因都没有证据；不能用其他疾病或组织代替。

其他示例输入在 `examples/`：`01_inflammation.json`（炎症 10 基因）、`02_skin_barrier.json`（指定 comparison_id）、`03_mapping_and_missing.json`（别名、Ensembl 版本、未知基因）、`04_no_matching_tissue.json`（组织不匹配）。

## 6. 其他

- 数据下载/重建、逐步运行记录（`pipeline` 子命令）见 [references/maintenance.md](references/maintenance.md)；只有用户要求刷新数据时才用 `fetch --refresh`。
- 研究选择依据（为什么选这两项研究、样本独立性、探针歧义）见 [references/replication-source-selection.md](references/replication-source-selection.md)。
- 需要图表时可接着用 `$omics-visualization`；需要写成带出处的报告时用 `$omics-research-report`。核心查询不依赖它们。
