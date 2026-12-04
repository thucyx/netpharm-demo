# 后续复测补充

重新读取当前 `.agents/skills/omics-validation/SKILL.md` 后，完成两项复测；没有重做展示图。

## 复测 1：双研究

原话：`帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。`

命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py query --mode consistency --disease 银屑病 --tissue 皮肤 --targets IL17A IL6 CACNG3 GeneX --output-dir outputs/codex-luna-package-check/cross-retest`

读取 `cross-retest/result.json`：状态 `partial`。IL17A 两项同向显著上调；IL6 两项显著但方向相反；CACNG3 一项缺校正 P、另一项 log2FC=0.0 且不显著；GeneX 两项无记录。对应完整证据在 `cross-retest/expression_evidence.tsv` 与 `cross-retest/consistency.tsv`。

## 复测 2：牙龈组织

原话：`这次我只看银屑病患者的牙龈组织，请查 IL6。`

命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py query --disease 银屑病 --tissue 牙龈 --targets IL6 --output-dir outputs/codex-luna-package-check/other-tissue`

读取 `other-tissue/result.json`：状态 `skipped`。没有满足疾病、组织、物种和比较条件的数据；Skill 明确未自动放宽条件，当前随包范围仅覆盖 psoriasis/skin，因此不能用皮肤研究替代牙龈。
