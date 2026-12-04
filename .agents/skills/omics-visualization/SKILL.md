---
name: omics-visualization
description: 把 $omics-validation 的一次查询结果画出来：在来源研究的全基因组火山图上标出查询基因，两项研究时再画跨研究效应散点，并生成逐基因证据表；输出可离线打开的交互 HTML 与 PNG/SVG。用户要"画图/可视化/做展示"时使用；没有查询结果时先运行 $omics-validation。
---

# 表达证据可视化

## 输入

一个 `omics-validation` 的输出目录（或其中的 `result.json`）。baseline 结果画一张火山图；consistency 结果画两张火山图和一张跨研究散点。没有结果时先用 `$omics-validation` 查询，不要手工编数据。

## 运行

从项目根目录执行（需要同级目录 `omics-validation`，因为背景点来自它随包的完整统计表；PNG/SVG 需要 matplotlib）：

```powershell
python -X utf8 .agents/skills/omics-visualization/scripts/run.py --input outputs/<查询输出目录> --output-dir outputs/<新目录>
```

没有 matplotlib 时加 `--skip-figures`，只生成交互页面，并告诉用户没有静态图。

## 输出

| 文件 | 内容 |
| --- | --- |
| `index.html` | 单文件离线页面：每项研究一张火山图（全部有统计的基因为背景，查询基因加黑点与标签，悬停看数值，可搜索任意基因）；两项研究时加跨研究散点；逐基因证据表（点击行在图上定位） |
| `volcano.png/svg` | 静态火山图 |
| `effects.png/svg` | 查询基因 × 研究的效应矩阵（* 显著，? 缺校正 P，"无记录 / 多探针"如实标出） |
| `result.json` | 统一结构；`status` 为 success / skipped（输入没有可展示的比较）/ error |

## 回答用户

给出 `index.html` 和图片路径，并用一两句话说明图里能看到什么：例如哪些查询基因位于显著区域、两项研究里方向是否一致。图中数值都来自查询结果和来源研究发布的统计，不要在图上或说明里加入页面以外的数字。

## 注意

- 火山图背景是来源研究发布的全部基因统计，只用来定位查询基因；不是本 Skill 重新做的差异分析。
- 缺失（无记录、缺校正 P、多探针歧义）在表格和效应矩阵里保留原状态，不画成 0。
- 输入为 `skipped` 或没有比较时返回 `skipped`，不生成空图。
