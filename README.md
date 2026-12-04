# 第四组 · 疾病表达证据检索与靶点支持分析

**作者：陈宇轩、陈奕帆、田语盈** · [MIT 许可证](LICENSE) · [在线交互展示](https://thucyx.github.io/netpharm-showcase/)

源码仓库：<https://github.com/thucyx/netpharm-demo>。展示站点由独立的 `netpharm-showcase` 仓库发布。

技术细节见[主 Skill 设计与使用手册](.agents/skills/omics-validation/DESIGN.md)。先看 [课程报告](report/report.pdf) 了解研究结果。查阅老师反馈后的新增功能、原始 baseline 对照及验收记录，请打开 [项目改进与评测说明](项目改进与评测说明.md)。

**[论文报告（PDF）](report/report.pdf) · [LaTeX 源稿](report/report.tex) · [离线交互展示](outputs/showcase/index.html)**

`$omics-validation` 从公开转录组研究查询候选基因的疾病表达证据，并支持独立研究方向复核、严重程度分组和治疗前后随访分析。查询使用随包的已处理统计表或表达矩阵；证据缺失、方向冲突与统计不显著分别报告。

## 作业 4 的完成情况与拓展创新

本项目对应《网络药理学 Skill 课程大作业》中的第四组“疾病表达证据检索与靶点支持分析”。课程重点是**真实疾病—对照数据、动态靶点查询、结果可核查和 baseline 改进比较**，不要求全库或所有疾病覆盖。下表把基础验收与额外拓展分开。

| 作业 4 要求 | 本项目如何完成 | 证据 |
| --- | --- | --- |
| ① 真实人类 bulk 数据与疾病名称/ID 匹配 | Expression Atlas 银屑病皮损/健康皮肤比较；名称、别名与 EFO ID 解析 | [研究与分组](outputs/consistency/01_inflammation/comparisons.tsv) |
| ② 保存比较元数据、统计量、来源版本，支持离线目录 | 保存组织、分组、样本量、方向和来源；随包原始/标准化数据与哈希 | [研究选择说明](.agents/skills/omics-validation/DESIGN.md#sources) |
| ③ 条件筛选、多候选提示、无数据如实返回 | 不放宽用户组织条件；候选待选与无适用数据分别返回状态 | [边界测试](outputs/edge-cases/summary.json) |
| ④ 靶点标准化、效应和已有校正 P，区分缺失与不显著 | 保留符号/Ensembl 映射、log₂FC、校正 P、方向、缺失及源行号，不对候选子集重做校正 | [逐基因证据](outputs/consistency/01_inflammation/expression_evidence.tsv) |
| ⑤ baseline 与一项改进 | 单研究查询 → 加入独立研究，按方向和显著性复核，而非简单增加数据行 | [候选分类](outputs/analysis/candidates.tsv) |
| 交付：多组动态查询，每组核查前 10 项；规范输出 | 三组各 10 个输入；单研究 30 行、双研究 60 行逐行核查；交付三份课程文件及统一 result.json | [90 行核查](outputs/evaluation/audit.tsv) · [主 Skill 与接口](.agents/skills/omics-validation/SKILL.md) |

**我们具体扩展了什么：**

1. **证据层：独立研究复核。** 18 个单研究显著候选中 13 个获同向显著支持；显式揭示 IL6 的方向冲突，并通过阈值敏感性分析检查结论。这是课程要求的主要改进。
2. **任务层：矩阵分析选做。** 增加轻重分组、患者内治疗前后配对和多疾病/组织查询，使用四项 GEO 矩阵；新增疾病随访不冒充已经覆盖这些疾病的标准病例对照目录。
3. **验证层：原始程序 A/B 实测。** 原目录与登记同一新研究两个条件各运行六次，区分疾病覆盖不足和平台/比较设计限制，证明任务范围确实扩展。
4. **工程层：可追溯交付与 Agent 评测。** 加入同模型有/无 Skill 对照、跨模型归档核对、证据驱动交互展示，以及保护历史记录的离线复现。

这里的创新指相对于初始项目的任务、证据和工程能力拓展；没有提出新的差异表达算法，也不将表达关联解释为治疗有效性或因果机制。

## 能力与数据范围

| 分析任务 | 已核验研究 | 输出口径 |
| --- | --- | --- |
| 银屑病皮损相对健康皮肤 | GSE54456：RNA-seq，92 份皮损/82 份健康皮肤；GSE14905：微阵列，33/21 | Expression Atlas 发布的 log₂FC 与全基因集校正 P；逐研究列出，不合并不同平台效应 |
| 银屑病轻症与重症 | GSE78097：14 份轻症、13 份重症 | 重症减轻症的均值差，逐探针报告 |
| 银屑病治疗随访 | GSE11903：依那西普，第 1、2、4、12 周 | 相对本人治疗前的配对均值差；分别有 15、15、14、15 对 |
| 类风湿关节炎滑膜 | GSE24742：利妥昔单抗，第 12 周 | 12 对患者的治疗后减治疗前均值差 |
| 克罗恩病结肠与回肠、溃疡性结肠炎结肠 | GSE16879：英夫利昔单抗，4–6 周 | 按疾病与组织分别配对，人数为 18、18、24 |

随访均值差以各研究发布的表达单位计，不等同于病例对照 log₂FC，也不表示统计显著或治疗疗效。无匹配记录不等于零表达。多探针结果保留，不挑选其中一条代表整个基因。[研究选择依据](.agents/skills/omics-validation/DESIGN.md#sources) · [随访方法说明](项目改进与评测说明.md#progress)

本项目包含两类不同对照：**单研究与双研究复核**用于评价表达方向的重复支持；**原始程序 A/B 与新版能力对照**用于检查原始程序能否完成新增任务。二者不使用同一个“baseline”概念。[原版对照说明](项目改进与评测说明.md#baseline)

## 快速开始

在包含本 README 的 `netpharm-demo` 项目根目录启动 Agent，可以提出：

> $omics-validation 帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。

或提出治疗随访任务：

> $omics-validation 查克罗恩病治疗后 IL6 在结肠和回肠的变化，分别报告研究、随访窗口与配对人数。

Python 3.9+ 可直接离线运行；Windows 上也可将 `python` 换为 `py -3`。以下路径均相对于项目根目录。

```powershell
python -X utf8 run.py ask query --question '帮我查 IL17A、IL6、CACNG3、GeneX 在银屑病的表达变化，用两个独立研究复核。请说出哪些结果可以确定，哪些缺东西。' --mode consistency --disease 银屑病 --targets IL17A IL6 CACNG3 GeneX --output-dir outputs/my-query
python -X utf8 run.py trend --mode followup --disease 克罗恩病 --targets IL17A IL6 CACNG3 GeneX --output outputs/my-followup.json
python -X utf8 run.py trend --mode severity --disease 银屑病 --targets IL6 --output outputs/my-severity.json
```

常规查询生成 `report.md`、`comparisons.tsv`、`expression_evidence.tsv`、`result.json`；双研究模式另有 `consistency.tsv`。随访与轻重比较生成逐探针 JSON，包括研究、样本数、均值差与缺失列表。[主 Skill](.agents/skills/omics-validation/SKILL.md) · [查询接口](.agents/skills/omics-validation/DESIGN.md#interface)

## 结果与证据索引

| 内容 | 核查文件 |
| --- | --- |
| 三组各 10 个输入，30 行单研究与 60 行双研究输出 | [逐行来源核对](outputs/evaluation/audit.tsv) · [分组比较](outputs/evaluation/comparison.tsv) |
| 18 个单研究显著基因中，13 个获得独立研究同向显著支持 | [候选证据](outputs/analysis/candidates.tsv) · [阈值敏感性](outputs/analysis/summary.json) |
| 六项新增任务的原始程序 A/B 与新版结果 | [审计摘要](outputs/original_baseline/audit.json) · [B 研究目录](outputs/original_baseline/B_catalog.json) · [说明](项目改进与评测说明.md#baseline) |
| 无适用组织、多候选、缺失统计量等边界情况 | [九个边界用例](outputs/edge-cases/summary.json) |
| GPT-5.6-Luna 有 Skill/无 Skill（附交付清单），各 10 场 | [实验设计与实测结果](outputs/luna-course-comparison/README.md) · [用量与耗时](outputs/luna-course-comparison/usage-runs.tsv) |
| 四项自然语言查询与三项跨模型配对记录 | [查询原话与命令](outputs/tissue-grounding/session.md) · [跨模型证据索引](项目改进与评测说明.md#review) |

新增治疗随访的验证是程序入口实测；原有 Codex、Claude 会话仍对应其归档题目，不视为新增任务的模型评测。现有样例不支持对所有疾病、所有模型或治疗效果作泛化结论。

## 离线复现

已具备 `matplotlib` 时，以下命令使用本地数据运行测试、查询并生成图表与展示页。加 `--report` 可编译论文，需可用的 XeLaTeX 与 ctex。编译器从 `XELATEX` 环境变量或系统 `PATH` 查找，不依赖某台电脑的盘符。

```powershell
python -X utf8 reproduce.py
python -X utf8 reproduce.py --report
```

该流程使用归档模型会话作为展示素材，不重新调用模型。测试与重建在项目 `work/` 下的临时隔离副本完成，成功后删除临时副本，仅将分析、展示、可视化及可选论文产物更新回原项目。原有查询、评测与历史审计记录保留；本轮验证日志和状态写入 `outputs/verification/latest/`。[绘图依赖](requirements-display.txt) · [复现脚本](reproduce.py)

完整重跑原始程序 A/B 还需要外部的最初源码目录；本包仅包含其归档输出与哈希。下例的 `../original-baseline` 是自行替换的目录参数，必须包含 `run.py`、`omics_baseline/` 和 `data/catalog.json`。输出目录必须尚不存在。也可在完整复现命令中加 `--original-baseline ../original-baseline`，新的 A/B 结果写入 `outputs/original_baseline_rechecks/` 下的时间戳目录。

```powershell
python -X utf8 tools/evaluate_original_baseline.py ../original-baseline --output-dir outputs/original-baseline-recheck
```

## 目录与归档约定

| 目录 | 用途 |
| --- | --- |
| `.agents/skills/` | 主查询 Skill、可视化与报告 Skill；含本地数据和测试 |
| `tools/` | 分析、展示生成与原版对照工具 |
| `report/` | 论文 LaTeX、生成表格、矢量图件与 PDF |
| `outputs/` | 查询结果、归档评测证据、分析图表与离线展示 |

正式文档、网页链接和新增运行元数据使用项目相对路径；外部输入以具名参数表示，并保留内容哈希。历史原始会话与原版程序的原始返回可能记录当时机器的绝对路径，这些仅作为来源事实保留，不能作为当前运行前提。网页中的路径规范化展示不改变原始证据。[本次规范化说明](项目改进与评测说明.md#review#本次规范化与归档约定)


## GitHub Pages 发布与证据链接

线上地址：https://thucyx.github.io/netpharm-showcase/

不能只上传 `outputs/showcase/index.html`：页面还引用证据表、JSON、会话回答、论文和 Skill 文档。根首页的路径基准与项目内页面不同。

更新展示后，在项目根目录运行：

```powershell
python tools/build_showcase.py
node tools/tests/showcase_behavior.cjs
python tools/build_pages.py
```

`work/github-pages-site/` 是完整发布目录。根首页保留链接基准 `./outputs/showcase/`；证据文件保持项目相对目录结构。`.nojekyll` 使 `.agents/` 下的来源文档也可被 GitHub Pages 提供。不要只取该目录的首页上传。

已配置 GitHub Git 凭据且明确需要发布时，运行 `python tools/publish_pages.py`，将经过检查的文件发布到本项目的 `thucyx/netpharm-showcase` 仓库，保留既有提交历史。随后运行 `python tools/verify_pages.py` 检查全部发布文件的 HTTP 状态。脚本不会下载远端文件到本机，也不会保存认证凭据。

检查清单保存在 `outputs/verification/latest/pages-links.json`，发布提交记录和线上检查分别保存在 `pages-publish.json`、`pages-online-check.json`。


## 开源与引用

原创代码采用 [MIT 许可证](LICENSE)。第三方表达数据与注释的使用条件不因本仓库开源而改变，见 [第三方资料说明](THIRD_PARTY_NOTICES.md)。本仓库保留随包数据、课程报告、PPT、演示视频及历史评测证据，以支持离线核查。

演示视频与 PPT 体积较大，单独放在 [GitHub Releases](https://github.com/thucyx/netpharm-demo/releases)，本地原文件保留。
