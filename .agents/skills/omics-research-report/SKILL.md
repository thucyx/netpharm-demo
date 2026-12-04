---
name: omics-research-report
description: 根据已检索和分析的真实表达证据撰写中文科研报告或答辩讲稿，引用统计值、研究来源、图表与局限；用于解释和成文，不用于补造数据。
---

# 科研报告生成

报告由 Agent 读取材料后撰写，不用固定模板代替论证。输入为 `$omics-validation` 输出目录中的 result.json，可选配对评测与 `$omics-visualization` 生成的图表。输出 report.md 和 result.json，保留统一 skill/status/summary/data/evidence/warnings/artifacts。

## 使用证据形成报告

1. 读取 result.json 的 status、query、data.candidates 和 data.validation；跨研究结果另读 data.consistency。直接查询的汇总位于 data.counts。需要报告比例时按标准基因 ID 去重，以两项研究均有非零方向的基因为分母，附分子和分母。
2. 根据用户问题组织研究问题、数据与设计、方法、主要发现、局限和后续验证。篇幅适应课程报告/答辩需求；无需机械复述所有基因。
3. 每个主要发现附可核对的基因、研究ID、来源数值和本地结果文件。支持与反向证据都保留。比例写明分子/分母和去重方法；缺失和非显著分别解释。
4. 限定结论强度：表达关联与独立方向支持不等于致病机制、疗效或因果。不能把来源校正P描述为本次重新计算，不能把微阵列说成RNA-seq。来源样本独立性仅按公开登记证据陈述。
5. 有配对评测时讲清原输入不变、原统计量保留，以及新增研究贡献了哪些支持、冲突和缺失；没有金标准不写准确率提升。图表引用使用实际文件路径。
6. 写完再次逐项核对数值与输入文件，列出无法回答的问题。result.json 的 evidence 记录输入文件路径与SHA256，data 包含实际问题、主要结论和核对范围。

交付时简述报告的主要发现并给出文件路径。需要图时可先调用 `$omics-visualization`；报告撰写不依赖它。

## 数值声明核验

为报告中的候选数值声明写 `claims.json`：`{"claims":[{"id":"C01","text":"报告中逐字出现的句子 [C01]","facts":[{"source":"outputs/本次查询/result.json","source_sha256":"输入文件SHA256","input_target":"IL17A","comparison_id":"E-GEOD-54456:g2_g1","field":"log2fc","value":6.7,"display":"6.7"}]}]}`。

field 可为 log2fc、adjusted_p、status、direction；value 必须等于原始 validation 对应字段，display 是该句子中的原样写法（数值可用科学记数法）。相同基因多比较分开列 facts。纯方法和局限不需要伪造数值声明。提交可移动的项目包时，source 写从项目根目录出发的相对路径，在该根目录执行下面的命令。运行检查后在 result.json 引用 claims.json 和 claims_check.json，并明确自动核对数值、AI负责结论解释，两者均非外部专家审核。

```text
python -X utf8 "<skill>/scripts/verify_claims.py" --report <report.md> --claims <claims.json> --output <claims_check.json>
```

