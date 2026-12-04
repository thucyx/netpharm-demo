# 主 Skill 设计与使用手册

用户给出疾病和候选基因后，Agent 选择查询方式，脚本筛选研究、匹配基因并提取统计量。理解代码从第一节开始，查参数看第二节，答辩时解释研究依据看第三节，重新运行和维护数据看第四节。

1. [一次查询如何执行](#framework)
2. [输入、输出与状态](#interface)
3. [研究选择与探针处理](#sources)
4. [数据维护、复现与测试](#maintenance)

<a id="framework"></a>

## 一次查询如何执行

### 我们到底在计算什么

第四组的基础任务是查已有的疾病组织表达证据。上游数据库已经完成差异表达分析，我们负责找到正确的比较、对齐基因、忠实提取统计量并解释状态。输入不需要表达矩阵，不需要训练模型，也不需要重新运行 DESeq2。

整个设计分成“数据准备”和“证据查询”两条路径：

```text
准备：官方下载 → 保存原文件和校验值 → 核查比较方向/样本设计 → 建本地目录和标准表
查询：输入 → 解析疾病 → 筛选比较 → 解析候选靶点 → 提取已有数值 → 输出四类文件
```

拆开的原因是数据下载可能慢、会失败、还会随版本变化，而同一份比较可以反复查询不同靶点。把下载放到 fetch，把查询做成纯离线 query，便于复现和通过 Skill 调用。

### 各模块如何配合

`scripts/run.py` 是唯一入口，按子命令分发：`query`/`fetch`/`build` 交给 `cli.main()`，`studies` 交给 `research_workflow.py`，`pipeline` 交给 `science_tools.py`。`cli.py` 解析命令，将 JSON 输入和命令行覆盖项合并，调用相应业务函数，把可预期错误变为统一的 error 结果。科学计算逻辑不放在参数处理层。

`atlas.py` 是一个针对已核查研究的数据适配器。它下载官方 analytics、configuration、SDRF、analysis-methods、IDF 等文件，并用 SHA256 记录本地快照。`build_catalog()` 从 XML 的 test/reference 节点读方向，从 SDRF 核对人类、皮肤和疾病条件，按 GSM 去重统计样本量，再生成标准结果表。它故意不接受任意研究 accession：新数据集必须先核对设计并扩展适配器，不能只换 ID 就假设是疾病对照研究。

`query.py` 提供核心 `analyze(query, catalog_path)`，返回普通 Python 字典，不下载数据，不直接写报告。这让测试可以直接传入小型目录，也让自然语言入口只需把用户问题转为 JSON，而不必重写分析流程。

`report.py` 接收同一个结果字典，统一生成四个输出，避免 JSON 和报告使用不同分析规则。`storage.py` 集中处理编码、读写、校验以及数据目录内路径解析。

### 一次查询的具体步骤

1. 校验输入：必须有疾病和非空候选列表，alpha 必须在 0 与 1 之间；拒绝未知字段，避免拼错参数却悄悄忽略。
2. 疾病匹配：名称、标准 ID 或已登记别名必须唯一命中。无覆盖返回 skipped，名称歧义返回 partial 和候选疾病。
3. 比较筛选：疾病、组织、物种、bulk RNA-seq 和疾病对照条件必须同时满足。零候选如实报告；多个候选不擅自按样本量或显著性挑选，交回 comparison_id 供用户选择。
4. 校验缓存：标准表和原始结果的 SHA256 必须与目录一致。坏文件不能继续给出看似可信的数值。
5. 建索引：Ensembl ID 对应唯一记录，符号对应 ID 集合。一个符号若有多个 ID 就保留歧义。输入 Ensembl 数字版本后缀可去掉，普通符号中的点不删。
6. 查每个输入：保持输入顺序和重复项，输出命中的标准 ID、原始行号、FC、P 值和状态；独立基因计数去重。
7. 导出：选中比较、逐靶点结果、来源与局限一起输出，成功、部分结果、无数据和错误都使用统一结构。

### 最重要的科学约束

**方向与显著性分开。** 方向由 FC 的正负决定；significant 仅表示已有校正 P 小于阈值，不暗示效应量大。来源报告零值使用 zero_reported，避免把经过舍入的零说成真实效应完全为零。

**缺失与不显著分开。** GCLC 在真实示例中有数值但不显著；CACNG3 找到记录但校正 P 为 NA；GeneX 则找不到记录。这三种情况不能都写成“无差异”。

**不对目标子集重新校正。** 查询十个或一百个靶点不会改变同一基因的 adjusted_p。重新校正会改变来源统计检验的含义，而且通常没有原始 P 值可用。

**方向必须读元数据。** g2_g1 中 reference=g2、test=g1，结果是疾病相对正常，不能看比较 ID 的字面顺序就取反。样本数也必须区分 GSM 与测序 run。

**数值必须属于同一快照。** 来源普通 analytics 与 unrounded 的统计结果不完全一致，本项目选定普通 analytics 为唯一统计来源，同时保留其精度限制。不会从另一文件拼一个更精确的 FC。

### 为什么 baseline 先这样做

这个 baseline 的范围小，但从真实来源到可解释输出的链条完整。疾病与组织采用明确字典和精确匹配；没有自动宽松组织匹配，没有跨数据集打分，也没有让模型决定证据强弱。新增的一致性模块在汇总层接入独立研究，并用相同输入和原始baseline数据快照进行配对对照。

这里的精确组织过滤是正确选择比较所需的基础功能；后续“组织匹配改进”应另行定义，如有出处的组织本体映射，而不是把现有功能重复称作改进。当前已完成 Skill 封装，并新增独立微阵列研究的跨平台方向复核；不把现有精确过滤重复算作改进。

### 怎样验证

`tests/test_baseline.py` 的小型合成夹具覆盖多候选比较、疾病与基因歧义、缺失统计量、未知基因、不适用组织/物种、边界 P 值、重复输入、坏缓存、非法数值及无二次校正。真实缓存测试则锁定已核查的 IL17A 等结果和 92/82 样本量，防止方向或来源改变而不被发现。

`run_examples.py` 再独立打开官方原始统计表，核对三组各前十条输出的数值、方向和行号，并用原始 SDRF/XML 复核元数据。核对记录可用于组员逐条人工复查；它本身是程序核对，不冒称外部专家审核。

### 后续扩展位置

增加真实研究时扩展 atlas 适配与目录；增加有出处的别名映射时扩展 query 的映射层；跨比较方向一致性属于单独的新分析模块。Skill 承担“理解问题、组织参数、调用脚本和呈现结果”，核心数据计算仍由当前模块负责。


### 跨平台方向复核扩展

`replication_atlas.py`核查第二研究的病灶/健康对照、平台、33/21样本及来源已校正P，生成独立目录，保留baseline目录。原表同一基因多行或探针对多个基因的情况全部记录为多测量歧义，避免按结果挑选。

`consistency.py`复用单研究查询器，要求登记独立研究ID和相同可比条件。按每个输入生成逐比较长表及方向汇总；至少两项非零效应量才判断方向一致或冲突，至少两研究各自显著且无反方向才标为重复显著。`significant_direction_conflict`单独区分双方显著的反向证据。它不合并P值或跨平台效应量。

查询器默认仍只选RNA-seq；扩展由明确的consistency模式允许微阵列。错误输入、坏缓存、缺样本元数据和空表在导出之前返回结构化error。零值、缺P、未匹配、ID歧义及多测量歧义分别保留。

`evaluate.py`对三组原始输入进行baseline/改进配对评测，独立直接打开官方原表核查90行，并逐字段确认原RNA-seq结果没有被改写。新增测试分别验证跨研究规则、微阵列适配和审阅发现的缓存边界。

<a id="interface"></a>

## 输入、输出与状态

### 查询

`run.py ask query|studies|pipeline --question '用户原话'` 是对话入口，三个操作都要求原话。JSON 输入或命令行里的组织条件都在取数前校验。成功时 `request_context` 保存原话、组织原词及实际过滤值；未指定组织时后两项均为 null。若组织没有原文依据，程序返回 error 并且不查任何研究。已有结构化调用继续接收调用方明确提供的条件。

必需字段为 `disease`、非空字符串列表 `targets`。可选 `tissue`、`species`、`comparison_id`、`contrast`、`alpha`。基因符号不区分大小写，Ensembl 数字版本后缀可去掉，映射不猜测旧别名。

`--mode baseline` 查询一个已选择比较；`--mode consistency` 对明确可比的独立研究进行方向复核。JSON 可用 `mode` 指定模式，一致性模式可用 `comparison_ids` 字符串列表。命令行字段覆盖 JSON 对应字段。未指定自定义目录时，两种模式分别读取 `data/catalog.json` 和 `data/catalog_replication.json`。

默认单研究查询使用 RNA-seq。用户明确提供 comparison_id 时可从已安装的扩展目录选择单项研究，包括微阵列；自定义 --catalog 优先。未指定比较且不需要基因数据时，用 studies 列出可选研究。跨研究比较要求登记为独立、组织与对照条件可比。至少两个研究有非零方向才能判断方向是否重复。

### 输出

每次运行生成统一 `result.json`，含 `skill/status/summary/data/evidence/warnings/artifacts`，另有原始 query。四个状态依次为完整执行、部分结果、错误和条件不满足。`error` 的退出码为 1，命令行语法错误为 2；其他状态为 0。

`data.validation` 为逐输入、逐比较证据长表；输入顺序和重复项保留。`data.consistency` 为一致性模式逐输入汇总。独立基因计数按标准 ID 去重；独立研究按登记的来源研究 ID 计数。所有 artifacts 路径相对输出目录。

| 文件 | 用途 |
| --- | --- |
| comparisons.tsv | 候选比较、组织、分组、样本、方向和来源 |
| expression_evidence.tsv | 原样提取的 log2FC、已有校正P、状态与源文件行号 |
| consistency.tsv | 一致性模式的逐输入跨研究汇总 |
| report.md | 可读结果和方法限制 |
| result.json | 供 Agent 与展示 Skill 读取的结构化结果 |

方向一致的分母是存在非零、非缺失效应量的独立研究；来源报告零不参与方向投票。校正 P 缺失的研究可以提供所报告效应方向，但不能作为显著性重复支持。至少两个独立研究均有相同方向且各自校正 P < alpha，并且没有已观察到的相反方向，才标记 `replicated_significance=true`。这是一条描述性规则，不是新的统计检验，也不合并 P 值。

<a id="sources"></a>

## 研究选择与探针处理

本改进保留原 `catalog.json` 的单研究 RNA-seq baseline，并在 `catalog_replication.json` 中加入微阵列研究。改进目标是检查候选基因能否在另一个可比研究中获得方向支持，以及是否出现冲突；不计算合并效应量、合并 P 值或准确率提升。

### 已接入的研究

| 项目 | Baseline | 跨平台复核 |
|---|---|---|
| 研究 | GSE54456 / E-GEOD-54456 | GSE14905 / E-GEOD-14905 |
| 研究发表 | PMID 24441097，2014 | PMID 18648529，2008 |
| 登记机构 | University of Michigan | MedImmune, LLC |
| 检测 | bulk RNA-seq | bulk 微阵列，Affymetrix U133 Plus 2.0 / GPL570 |
| 对比 | 银屑病病灶皮肤 / 健康人皮肤 | 银屑病病灶皮肤 / 健康人皮肤 |
| Atlas contrast | g2_g1 | g3_g1 |
| 独立样本数 | 92 / 82 | 33 / 21 |
| 分析方法 | Atlas DESeq2 1.10.1 | Atlas RMA / oligo 1.36.1，limma 3.28.21 |
| 统计量 | 原始发布表 log2FC 与 BH adjusted P | 原始发布表 log2FC 与 BH adjusted P |
| 本地可查基因数 | 58,735 | 21,014 |

证据链接：[GSE54456 登记](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE54456)、[GSE14905 登记](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE14905)、[14905 Atlas 页面](https://www.ebi.ac.uk/gxa/experiments/E-GEOD-14905)、[14905 分析方法](https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-14905/E-GEOD-14905-analysis-methods.tsv)。

下载快照、请求 URL、Last-Modified、SHA-256 和获取时间保存在 `data/raw/manifest_replication.json`。以清单中的时间为准；第三方文件中的版本时间不等同于本项目运行时间。

GSE14905 原研究共有 82 个芯片：33 个病灶、28 个患者非病灶及 21 个健康人皮肤。本项目只读取 g3_g1，使用 54 个样本。健康样本的 SDRF `clinical information` 也写作 `non-lesional`，因此程序同时验证 `disease=normal` 与选定 XML 分组，绝不把患者非病灶组混为健康对照。每个选定芯片对应一个 GSM 样本。

### 独立性与不可合并的研究

两项接入研究的登记号、论文与提交机构不同；公开 GEO 样本编号无交集，未发现注明重用的证据。程序校验两份 GEO 登记快照中的 GSM 集合，并验证 Atlas 选中样本均属于 GSE14905。该依据支持将它们作为不同研究进行复核；脱敏公开登记无法提供身份层面的穷尽证明，结果中保留此限制。

特别排除了 E-GEOD-13355 / GSE13355。GSE54456 官方摘要明确说明其中 **42 个样本**也做过 GSE13355 微阵列；仅更换平台或 accession 别名不能产生独立重复。[GSE54456 原论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC4057954/)

不把 E-GEOD-54456 和 GSE54456 当作两个研究。一个研究内的多个 contrast 也不能重复计数；目录使用 `independent_study_id` 记录实际研究编号。

### 为什么使用微阵列复核

已检查 [Atlas 官方全实验索引](https://www.ebi.ac.uk/gxa/json/experiments)，并逐一探查相关 RNA-seq 候选。可访问来源中未取得第二个同时满足本项目疾病、组织、健康对照及现成全量差异表要求的 Atlas RNA-seq 比较。

| 候选 | 官方信息或访问结果 | 未接入原因 |
|---|---|---|
| E-GEOD-41745 | Atlas RNA-seq，病灶对患者非病灶 | 对照类型不同 |
| E-MTAB-6555 | 依那西普研究，血液 | 组织与干预条件不符 |
| E-MTAB-6556 | 依那西普皮肤研究，时间及病灶/非病灶比较 | 缺少符合本次目标的健康皮肤比较 |
| GSE121212 | GEO 提供 readcount 矩阵，28 名银屑病患者、38 名健康对照；探查的 Atlas accession 页面 404 | 未取得可直接接入的官方全量差异统计表；需要另行设计并验证原始 counts 分析 |
| GSE114286 | GEO 提供 All_Counts 矩阵，18 个病灶、9 个健康；探查的 Atlas accession 页面 404 | 同上 |

[GSE121212 官方登记](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE121212)、[GSE114286 官方登记](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE114286)。这里的“未取得”描述本次选源结果，不断言该研究永远没有其他可用资源。增加原始 counts 分析会构成另一项需独立验证的方法工作。

微阵列与 RNA-seq 都测量整块皮肤的 bulk 转录组，但检测范围、灵敏度、尺度及分析方法不同。因此所有结果保留平台信息和各自的统计量，只比较方向及研究内的显著性状态；方向相同不自动成为致病或药效证据，方向冲突也必须如实展示。

### 探针与基因映射规则

[原始标准 analytics 表](https://ftp.ebi.ac.uk/pub/databases/microarray/data/atlas/experiments/E-GEOD-14905/E-GEOD-14905_A-AFFY-44-analytics.tsv)包含 21,055 行、21,034 个不同 Gene ID。20 个基因出现多行，共 41 行；未观察到同一 Design Element 在该表中对应多个 Gene ID。项目全部排除这些重复基因，不按最大 fold change、最小 P 值或出现顺序择优；保留 21,014 个表内一对一测量。

排除记录保存在 `E-GEOD-14905_g3_g1_excluded_measurements.json`，每个记录包含 gene_id、gene_symbol、reason、probe_ids、source_rows。查询命中排除表时应报告 `ambiguous_measurement`，不能当作未测到、零表达或不显著。保留测量表增加 `design_element` 字段，并用 `source_row` 追溯原始文件。

“表内一对一”只针对 Atlas 已发布结果，不能推断原芯片设计对该基因只有一个探针。上游处理及注释仍有自身局限。[Atlas FAQ](https://ebi-gene-expression-group.github.io/atlas-faqs/atlas-faqs.html)说明其界面可能用效应最大的探针显示汇总；本项目不重新执行该挑选，也不把界面汇总规则当作本地新方法。

分析方法文件明确说明 `p-value` 已进行 Benjamini–Hochberg 校正。程序保留 `.g3_g1.log2foldchange` 和 `.g3_g1.p-value` 原始字符串以及 `NA`；不会用查询基因的子集重新计算 FDR。标准表 log2FC 约保留一位小数，报告为零可能来自舍入。

### 可直接核查的例子

| 基因 | 微阵列 log2FC | 微阵列 adjusted P | 适合展示的解释 |
|---|---:|---:|---|
| IL17A | 0.9 | 0.000116888390863801 | 与 RNA-seq 同向时可增加研究支持，效应大小仍分开呈现 |
| KRT16 | 3.9 | 3.16155738107398e-13 | 显著上调的清晰例子 |
| IL6 | -1.3 | 0.000871911796266178 | 应检查是否与 baseline 出现显著方向冲突，不能挑选更“漂亮”的研究 |
| FLG | 0.4 | 0.270966939265776 | 方向数值存在但该研究不显著，不能算显著反向证据 |
| CACNG3 | 0 | 0.367088794328598 | 有统计量但报告方向为零，不参与有符号方向一致性分母 |
| ITGB1 | 排除 | 排除 | 多探针/多行导致测量歧义，保留排除证据 |

自动测试将所有 21,014 个保留结果逐行与原始表核对，并验证探针歧义、样本分组方向、原缓存校验以及 baseline 文件不被重建操作修改。它验证软件及来源一致性，不替代组员的科研复核或身份层面的独立性核验。

<a id="maintenance"></a>

## 数据维护、复现与测试

### 数据快照

随包数据位于 `data/`：

| 文件 | 内容 |
| --- | --- |
| `raw/` | 从 Expression Atlas 下载的原始文件（analytics、configuration XML、SDRF、IDF、analysis-methods）及 GEO series 记录；`manifest*.json` 记录下载 URL、时间和 SHA-256 |
| `catalog.json` | baseline 目录：一项 RNA-seq 研究（E-GEOD-54456） |
| `catalog_replication.json` | 扩展目录：再加一项独立微阵列研究（E-GEOD-14905） |
| `E-GEOD-*.tsv` | 从原始 analytics 表标准化出的逐基因结果表 |

```powershell
# 只用已有缓存重建目录（离线）
python -X utf8 .agents/skills/omics-validation/scripts/run.py build
python -X utf8 .agents/skills/omics-validation/scripts/run.py build --study-set replication

# 下载 / 复用官方缓存；--refresh 会强制重新下载并改变快照
python -X utf8 .agents/skills/omics-validation/scripts/run.py fetch [--refresh]
python -X utf8 .agents/skills/omics-validation/scripts/run.py fetch --study-set replication [--refresh]
```

`--study-set replication` 依赖已就绪的 baseline 缓存。刷新快照后需要重跑项目根目录的 `evaluate.py`。

### 逐步运行记录（pipeline）

`pipeline` 与 `query` 得到相同的证据，但把查询拆成五个内部步骤分别执行，并保存每步的输入、实际命令、退出码和结果哈希，便于审查：

```powershell
python -X utf8 .agents/skills/omics-validation/scripts/run.py pipeline --input .agents/skills/omics-validation/examples/01_inflammation.json --mode consistency --output-dir outputs/<新目录>
```

| 内部步骤 | 脚本 | 作用 |
| --- | --- | --- |
| study-selection | `scripts/stages/study_selection.py` | 解析疾病 ID，按组织/物种/平台/对照筛选比较 |
| gene-normalization | `scripts/stages/gene_normalization.py` | 符号/Ensembl/版本后缀标准化，记录重复、未映射 |
| expression-query | `scripts/stages/expression_query.py` | 提取 log2FC 和来源校正 P，给出状态 |
| replication-check | `scripts/stages/replication_check.py` | 跨研究方向一致与重复显著判断 |
| evidence-audit | `scripts/stages/evidence_audit.py` | 重新打开官方原始表，逐行核对输出值 |

这些是主 Skill 的内部实现，不是独立的 Skill。结果中的 `data.skill_pipeline` 记录每步的结果文件和 SHA-256。

### 运行记录字段

每个 `result.json` 的 `execution` 字段记录入口脚本、SKILL.md 的 SHA-256、命令行参数、Python 版本和耗时，用于证明结果来自哪次实际调用。

### 测试

```powershell
cd .agents/skills/omics-validation
python -X utf8 -m unittest discover -s tests -v
```
