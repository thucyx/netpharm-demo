# 用例 A：课程测试用例：演示病 / 牙龈

- Agent：Claude Code 子代理（general-purpose，全新上下文），模型 `claude-opus-5-5`
- 用时：28.2 秒

## 用户请求

$omics-validation 对GeneA、GeneB、GeneX，在“演示病”gingiva组织中有哪些表达变化证据？

## 调用过程

### 第 1 步 · Bash（第 5.5 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo" && cat .agents/skills/omics-validation/SKILL.md && ls .agents/skills/omics-validation && ls outputs/agent-runs/A 2>/dev/null
```

输出：

```text
Exit code 2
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
| targets | 是 | 候选基因，可以是符号或 Ensembl ID（版本后缀可带可不带），大小写不敏感 |
| tissue | 否 | 例如 `皮肤`/`skin`。用户说了组织就必须传，不要擅自换成别的组织 |
| mode | 否 | 默认 `baseline`（单项 RNA-seq 研究）；用户要求"独立研究/重复验证/跨研究比较"时用 `consistency` |
| comparison_id / comparison_ids | 否 | 用户已选定比较时才传：baseline 用 `--comparison-id <ID>`，consistency 用 `--comparison-ids <ID1> <ID2>` |
| alpha | 否 | 显著性阈值，默认 0.05 |

## 2. 运行

从项目根目录（`netpharm-demo`）执行，Python 3.9+，只用标准库，离线：

```powershell
# 单研究查询
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/<新目录>

# 加入第二项独立研究复核方向
python -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 FLG GeneX --output-dir outputs/<新目录>

# 只列出可选的研究/比较，让用户挑（不取基因统计）
python -X utf8 .agents/skills/omics-validation/scripts/run.py studies --disease 银屑病 --tissue 皮肤 --output-dir outputs/<新目录>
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

先看 `status` 和 `summary`（summary 已列出缺失/歧义的基因），再读 `expression_evidence.tsv`。

| status | 含义 | 你该怎么做 |
| --- | --- | --- |
| `success` | 所有输入都有完整统计 | 直接汇报 |
| `partial` | 有基因缺失/歧义，或有多个候选比较待选 | 汇报已有结果，逐个说明缺失原因；若 `data.selected` 为空且有多个候选，把 `comparisons.tsv` 的选项列给用户选 |
| `skipped` | 没有满足疾病/组织/物种条件的数据 | 如实说没有适用数据，并说明当前覆盖范围（summary 里有），不要放宽条件 |
| `error` | 输入非法或缓存损坏（退出码 1） | 报告错误信息，不要用模型补数 |

逐基因状态：`significant`（校正 P < alpha）、`not_significant`、`missing_statistics`（有记录但缺效应量或校正 P）、`not_in_result`（结果表中没有该基因）、`ambiguous_id`
…（共 3880 字符，展示前 2400）
```

### 第 2 步 · Bash（第 10.9 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo" && ls outputs/agent-runs 2>&1; python -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 演示病 --tissue gingiva --targets GeneA GeneB GeneX --output-dir outputs/agent-runs/A/run-01-demo-gingiva; echo "exit=$?"; ls outputs/agent-runs/A/run-01-demo-gingiva
```

输出：

```text
本地限定目录没有覆盖此疾病。当前本地目录仅覆盖：psoriasis（EFO:0000676）/ skin。
exit=0
comparisons.tsv
expression_evidence.tsv
report.md
result.json
```

### 第 3 步 · Bash（第 16.3 秒）

```text
cd "E:/Tsinghua/Classes/3.1/生信交叉/大作业/netpharm-demo/outputs/agent-runs/A/run-01-demo-gingiva" && cat result.json; echo ---; cat comparisons.tsv; echo ---; cat expression_evidence.tsv; echo ---; cat report.md
```

输出：

```text
{
  "skill": "omics-validation",
  "status": "skipped",
  "summary": "本地限定目录没有覆盖此疾病。当前本地目录仅覆盖：psoriasis（EFO:0000676）/ skin。",
  "query": {
    "disease": "演示病",
    "tissue": "gingiva",
    "targets": [
      "GeneA",
      "GeneB",
      "GeneX"
    ],
    "mode": "baseline"
  },
  "data": {
    "candidates": [],
    "selected": null,
    "validation": [],
    "alpha": 0.05,
    "catalog_version": "1.0",
    "scope": "人类 bulk RNA-seq；银屑病皮肤；一个已核查疾病对照比较",
    "disease_candidates": [],
    "mode": "baseline"
  },
  "evidence": [],
  "warnings": [
    "沿用来源对完整分析基因集计算的校正 P 值，不对候选靶点子集重新校正。",
    "方向由来源 log2FC 符号决定，显著性单独按 adjusted_p < alpha 判断；不额外设置效应量门槛。",
    "结果表无记录不等于零表达或无疾病关联；不显著也不能证明没有作用。",
    "疾病组织表达关联不能证明药物作用方向、靶点因果性或疗效；bulk 结果可能受细胞组成影响。",
    "ID 映射仅使用当前研究发布的 Ensembl ID 与基因符号；不猜测旧别名或进行全库 HGNC 标准化。"
  ],
  "artifacts": {
    "comparisons": "comparisons.tsv",
    "expression_evidence": "expression_evidence.tsv",
    "report": "report.md",
    "result": "result.json"
  },
  "execution": {
    "skill": "omics-validation",
    "invocation_kind": "skill_script",
    "started_at": "2026-11-21T07:31:40.762753+00:00",
    "finished_at": "2026-11-21T07:31:40.764766+00:00",
    "elapsed_seconds": 0.0016,
    "entrypoint": "E:\\Tsinghua\\Classes\\3.1\\生信交叉\\大作业\\netpharm-demo\\.agents\\skills\\omics-validation\\scripts\\run.py",
    "entrypoint_sha256": "3160bcab80198946e5e2461ef18fb6770a9a1ac5f004f500c91c0b608d6c2cdc",
    "skill_definition_sha256": "712a13af303491fd5c2157923e7d272164d260efdfccefb24d06b8233c835409",
    "argv": [
      "D:\\miniconda\\python.exe",
      ".agents/skills/omics-validation/scripts/run.py",
      "query",
      "--disease",
      "演示病",
      "--tissue",
      "gingiva",
      "--targets",
      "GeneA",
      "GeneB",
      "GeneX",
      "--output-dir",
      "outputs/agent-runs/A/run-01-demo-gingiva"
    ],
    "working_directory": "E:\\Tsinghua\\Classes\\3.1\\生信交叉\\大作业\\netpharm-demo",
    "python_version": "3.12.7"
  }
}
---
id	dataset_id	disease_id	species	tissue	assay	contrast	test_group	reference_group	disease_n	control_n	disease_runs	control_runs	source	source_url	results_url	source_version	retrieved_at	log2fc_definition	adjustment_method	results_file	raw_sha256	independent_study_id	comparability_group	disease_assays	control_assays	excluded_file	producer_skill
---
input_target	normalized_target	gene_id	gene_symbol	mapping_statu
…（共 3624 字符，展示前 2400）
```

## Agent 最终回答

## 结论：没有可用的表达证据

本地数据里没有“演示病”在牙龈（gingiva）组织中的疾病-对照表达数据，所以 **GeneA、GeneB、GeneX 三个基因都查不到表达变化证据**。

我用 `$omics-validation` 跑了一次查询，参数是疾病“演示病”、组织 gingiva、靶点 GeneA / GeneB / GeneX，模式为默认的 baseline。返回状态是 **`skipped`**，脚本的原话是：

> 本地限定目录没有覆盖此疾病。当前本地目录仅覆盖：psoriasis（EFO:0000676）/ skin。

| 基因 | log2FC | 校正 P | 方向 | 状态 |
| --- | --- | --- | --- | --- |
| GeneA | NA | NA | NA | 无适用数据（skipped） |
| GeneB | NA | NA | NA | 无适用数据（skipped） |
| GeneX | NA | NA | NA | 无适用数据（skipped） |

## 怎么理解这个结果

- **表里的 NA 不是 0，也不是“没有变化”。** 脚本没有找到符合这个疾病和组织的研究，所以根本没有去查这三个基因的统计值。这不能说明它们在演示病牙龈中不变或与疾病无关。
- **不能拿别的疾病或组织顶替。** 目前数据只覆盖银屑病（EFO:0000676）的皮损对比健康皮肤，用它来推断演示病或牙龈组织不成立，所以我没有放宽条件。
- 就算以后有了数据，表达关联也只说明疾病组织里表达不同，不能证明这些基因致病，也不能证明药物有效。

## 下一步可以怎么做

- 如果手头有演示病牙龈的转录组疾病-对照数据，需要先加入 Skill 的本地数据，才能重新查询。重建方法见 `.agents/skills/omics-validation/references/maintenance.md`。按约定这次我没有联网，也没有改动项目文件。
- 如果只是想演示这个流程，可以改成数据已覆盖的场景，比如“银屑病 / 皮肤”，再查真实存在的基因。

## 输出目录

`E:\Tsinghua\Classes\3.1\生信交叉\大作业\netpharm-demo\outputs\agent-runs\A\run-01-demo-gingiva\`

其中 `result.json` 和 `report.md` 记录了 skipped 状态和局限说明。`comparisons.tsv` 和 `expression_evidence.tsv` 只有表头，没有数据行。
