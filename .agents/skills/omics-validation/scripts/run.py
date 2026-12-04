"""omics-validation 的唯一入口。

子命令：
  ask       从用户原话运行 query / studies / pipeline，校验组织条件
  query     查询候选基因的表达证据（默认；`--disease ...` 开头时可省略 query）
  studies   只列出符合条件的候选研究/比较，供用户选择（不取基因统计）
  pipeline  与 query 结果相同，但逐步保存五个内部步骤的输入、命令和结果哈希
  fetch / build  下载或离线重建本地数据快照
"""
from pathlib import Path
import sys

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    if argv and argv[0].startswith("--") and argv[0] not in {"--help", "-h"}:
        argv.insert(0, "query")
    if argv[:1] == ["trend"]:
        from trend import main as trend_main
        raise SystemExit(trend_main(argv[1:]))
    conversation = bool(argv and argv[0] == "ask")
    if conversation:
        argv = argv[1:]
        if not argv or argv[0].startswith("-"):
            argv.insert(0, "query")
        if argv[0] not in {"query", "studies", "pipeline"}:
            raise SystemExit("ask 仅支持 query、studies、pipeline")
    # Keep the normalized command in sys.argv so the execution record describes
    # the real script invocation, including shorthand query normalization.
    sys.argv[1:] = (["ask"] if conversation else []) + argv
    if argv and argv[0] == "pipeline":
        from science_tools import main as pipeline_main
        raise SystemExit(pipeline_main("omics-validation", argv[1:], conversation=conversation))
    if argv and argv[0] == "studies":
        from research_workflow import main as workflow_main
        options = argv[1:]
        if "--include-cross-platform" not in options:
            options.append("--include-cross-platform")
        raise SystemExit(workflow_main("omics-validation", task="retrieve", argv=options, conversation=conversation))
    from omics_baseline.cli import main
    raise SystemExit(main(argv, conversation=conversation, script_entry=True))
