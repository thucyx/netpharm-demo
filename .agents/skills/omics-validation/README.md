# omics-validation（第四组主 Skill）

Agent 调用规范见 [SKILL.md](SKILL.md)；代码结构与设计取舍见 [DESIGN.md](DESIGN.md)；接口与统计定义见 [references/interface.md](DESIGN.md#interface)；数据维护与逐步运行记录见 [references/maintenance.md](DESIGN.md#maintenance)。

```text
scripts/run.py              唯一入口：query / studies / pipeline / fetch / build
scripts/stages/*.py         pipeline 的五个内部步骤
omics_baseline/             核心实现：atlas 适配、查询、一致性、报告、存储
science_tools.py            五个内部步骤的实现与 pipeline 编排
research_workflow.py        studies（仅列候选研究）
data/                       真实数据快照、目录与原始文件哈希
examples/                   示例输入（00 为课程示例）
tests/                      单元测试（合成夹具 + 真实缓存）
```

本目录可整体复制到其他项目的 `.agents/skills/` 下独立使用，查询只依赖 Python 3.9+ 标准库。
