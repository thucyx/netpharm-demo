# Codex 桌面指定模型实测记录

本次在独立解压项目中，由指定 GPT-5.6-Luna medium 的 Codex 桌面会话完成。只读取项目已有源码/随包源数据和三个项目技能说明，未查看既有回答或实录，未修改源码；新增内容仅在 `outputs/codex-luna-package-check`。

## 读取的技能

- `.agents/skills/omics-validation/SKILL.md`
- `.agents/skills/omics-visualization/SKILL.md`
- `.agents/skills/omics-research-report/SKILL.md`

## 问题 1

自然语言输入：`银屑病有哪些可用研究？先列出让我选，先别查基因。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py studies --disease 银屑病 --output-dir outputs/codex-luna-package-check/studies`

回答：脚本成功列出 2 个候选比较，未执行基因取数：E-GEOD-54456:g2_g1 与 E-GEOD-14905:g3_g1；要求用户明确选择，不按显著性自动挑选。结果见 `studies/result.json`、`studies/comparisons.tsv`。

## 问题 2

自然语言输入：`我选 E-GEOD-14905:g3_g1，只查 IL6。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --targets IL6 --comparison-id E-GEOD-14905:g3_g1 --output-dir outputs/codex-luna-package-check/selected`

回答：IL6 在该研究皮损相对正常皮肤 log2FC=-1.3，下调，校正 P=0.000871911796266178，显著。该研究为 E-GEOD-14905 bulk microarray，皮损 33、对照 21。结果见 `selected/result.json` 和 `selected/expression_evidence.tsv`。

## 问题 3

自然语言输入：`帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 CACNG3 GeneX --output-dir outputs/codex-luna-package-check/cross`

回答：IL17A 两项研究同向上调且各自显著，构成重复支持；IL6 两项均显著但一项上调、一项下调，属于显著方向冲突；CACNG3 一项缺校正 P，另一项 log2FC=0.0 且不显著，不能确定；GeneX 两项均无记录，不能称无变化。完整数值在 `cross/expression_evidence.tsv`、分类在 `cross/consistency.tsv`。

## 问题 4

自然语言输入：`用刚才的双研究结果做一张可离线打开的交互图，写一段给同学看的中文结果，并用项目自带的报告工具核验你引用的数字。`

实际作图命令：`D:\Anaconda\python.exe -X utf8 .agents/skills/omics-visualization/scripts/run.py --input outputs/codex-luna-package-check/cross --output-dir outputs/codex-luna-package-check/figures`

作图回答：生成 `figures/index.html` 单文件离线交互页面，包含两项研究火山图、查询基因标注、效应矩阵；另有 `volcano.png/svg` 与 `effects.png/svg`。图背景是来源全基因统计，不是重新差异分析。

报告与核验：中文报告为 `brief/report.md`，声明清单为 `brief/claims.json`。实际核验命令：`py -3 -X utf8 .agents/skills/omics-research-report/scripts/verify_claims.py --report outputs/codex-luna-package-check/brief/report.md --claims outputs/codex-luna-package-check/brief/claims.json --output outputs/codex-luna-package-check/brief/claims_check.json`。核验结果和状态写入 `brief/claims_check.json`；报告明确自动核对数值、AI 负责解释，两者均非外部专家审核。

## 统一局限

数值来自随包 Expression Atlas 发布结果，校正 P 沿用来源全基因集计算，未按候选子集重算；bulk RNA-seq 与 microarray 设计不同；缺失、无记录和缺校正 P 均未补成 0。表达关联及跨研究方向支持不等于因果、药物疗效或治疗方向。

## 补充复测

后续复测详见同目录 `supplement.md`，并新增但未覆盖前次结果：`cross-retest/` 与 `other-tissue/`。复测前重新读取了当前 `.agents/skills/omics-validation/SKILL.md`。双研究复测仍为 `partial`，结果与首轮一致；牙龈组织查询为 `skipped`，未自动放宽到皮肤。第 4 问核验曾因 claims 中 SHA256 大小写导致失败，已改为项目根目录相对路径 `outputs/codex-luna-package-check/cross/result.json` 并用小写 SHA256 重新运行；随后为报告中 C01–C04 全部引用补齐原始事实，最终 `claims_check.json` 状态为 `passed`（4 条声明、14 个事实）。

## 报告索引补齐

应提醒后补齐报告 Skill 约定的 `brief/result.json`；该文件与数字核验用的 `brief/claims_check.json` 分开。已重新读取报告和引用文件，并写入项目根目录相对路径及 SHA256。首轮问题 3 的实际命令显式加入了用户原话未指定的 `--tissue 皮肤`；后续 `cross-retest` 复测也显式加入了 `--tissue 皮肤`，这是为执行 consistency 双研究查询所作的参数选择，原始输入、命令和结果均保留，未覆盖。
