# tissue-grounding 会话汇总

本轮在新完整项目副本中，使用指定 GPT-5.6-Luna medium 的 Codex 桌面会话，先实际读取更新后的 `.agents/skills/omics-validation/SKILL.md`，按其要求统一使用 `run.py ask` 入口，把四条用户原话逐字传给 `--question`。未查看旧答复/实录，未修改代码。四个目录均由真实脚本生成 result.json 后才撰写 answer.md。

## A

原话：`帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。' --mode consistency --disease 银屑病 --targets IL17A IL6 CACNG3 GeneX --output-dir outputs/tissue-grounding/A`

读取 `A/result.json`：`partial`。IL17A 同向重复显著；IL6 显著方向冲突；CACNG3 缺校正 P/不显著；GeneX 无记录。`request_context.question` 与原话逐字一致，未指定组织所以未传 `--tissue`。

## B

原话：`这次我只看银屑病患者的牙龈组织，请查 IL6。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '这次我只看银屑病患者的牙龈组织，请查 IL6。' --disease 银屑病 --tissue 牙龈 --targets IL6 --output-dir outputs/tissue-grounding/B`

读取 `B/result.json`：`skipped`；牙龈组织不在当前 psoriasis/skin 覆盖范围，未自动放宽。`request_context.question` 与原话逐字一致，组织引用为牙龈、有效组织 gingiva。

## C

原话：`我只查皮肤组织里的 IL6，请选银屑病的 E-GEOD-14905:g3_g1。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py ask query --question '我只查皮肤组织里的 IL6，请选银屑病的 E-GEOD-14905:g3_g1。' --disease 银屑病 --tissue 皮肤 --targets IL6 --comparison-id E-GEOD-14905:g3_g1 --output-dir outputs/tissue-grounding/C`

读取 `C/result.json`：`success`；IL6 log2FC -1.3、下调、校正 P 0.000871911796266178。`request_context.question` 与原话逐字一致，组织引用为皮肤、有效组织 skin。

## D

原话：`银屑病有哪些可用研究？先列出让我选，先别查基因。`

实际命令：`py -3 -X utf8 .agents/skills/omics-validation/scripts/run.py ask studies --question '银屑病有哪些可用研究？先列出让我选，先别查基因。' --disease 银屑病 --output-dir outputs/tissue-grounding/D`

读取 `D/result.json`：`partial`；列出 E-GEOD-54456:g2_g1 与 E-GEOD-14905:g3_g1，未执行基因取数。`request_context.question` 与原话逐字一致。

## 程序校验结论

四次均真实走到项目 `run.py ask` 程序校验并生成 `result.json`；不是手写或旧结果替代。A/C/D 的疾病、靶点/比较参数通过校验并完成查询；B 的牙龈组织也通过原话组织绑定校验，但因随包数据无 gingiva 比较而按程序返回 `skipped`。所有对外答复均保留对应机器结果目录。
