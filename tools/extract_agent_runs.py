"""Turn raw agent transcripts (Claude Code subagent JSONL) into clean replay files for the showcase.

The raw transcripts also hold host system context, so only the user request, each tool call with its
output, timing and the final answer are kept. Long tool outputs are shortened for display only.

    python -X utf8 tools/extract_agent_runs.py --raw-dir <subagents 目录> A=<agent id> B=<agent id> ...
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "agent-runs"
TITLES = {
    "A": "课程测试用例：演示病 / 牙龈",
    "B": "银屑病皮损：单研究 + 独立研究复核",
    "C": "多个候选研究：先列出来让用户选",
    "D": "ID 标准化与缺失：别名、Ensembl 版本、未知基因",
}
LIMIT = 2400


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return ""


def tidy(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if "<persisted-output>" in text:
        return "（输出超过 50 KB，Agent 只看到了截断提示，随后改为分别读取各文件。）"
    text = re.sub(r"(?m)^\s*\d+\t", "", text) if re.match(r"\s*1\t", text) else text  # strip Read line numbers
    return text if len(text) <= LIMIT else text[:LIMIT] + f"\n…（共 {len(text)} 字符，展示前 {LIMIT}）"


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def convert(case, path):
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    first = next(e for e in events if e.get("type") == "user" and isinstance(e["message"].get("content"), str))
    framing, _, request = first["message"]["content"].partition("用户消息：")
    steps, pending, answer, model = [], {}, None, None
    start = stamp(first.get("timestamp"))
    end = start
    for event in events:
        kind, message = event.get("type"), event.get("message")
        if event.get("timestamp"):
            end = max(end, stamp(event["timestamp"]))
        if kind == "assistant":
            model = model or message.get("model")
            for part in message.get("content", []):
                if part.get("type") == "text" and part["text"].strip():
                    steps.append({"kind": "say", "text": part["text"].strip()})
                elif part.get("type") == "tool_use":
                    if part["name"] == "SubagentHandback":
                        answer = part["input"].get("message", "")
                        continue
                    step = {"kind": "tool", "tool": part["name"], "input": part["input"],
                            "at": round((stamp(event["timestamp"]) - start).total_seconds(), 1)}
                    pending[part["id"]] = step
                    steps.append(step)
        elif kind == "user" and isinstance(message.get("content"), list):
            for part in message["content"]:
                if isinstance(part, dict) and part.get("type") == "tool_result" and part.get("tool_use_id") in pending:
                    pending[part["tool_use_id"]]["output"] = tidy(text_of(part.get("content")))
    replay = {"case": case, "title": TITLES.get(case, case), "request": request.strip(),
              "agent": "Claude Code 子代理（general-purpose，全新上下文）", "model": model,
              "convention": framing.strip(), "seconds": round((end - start).total_seconds(), 1),
              "steps": steps, "answer": answer}
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "replay.json").write_text(json.dumps(replay, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# 用例 {case}：{replay['title']}", "", f"- Agent：{replay['agent']}，模型 `{model}`",
             f"- 用时：{replay['seconds']} 秒", "", "## 用户请求", "", replay["request"], "", "## 调用过程", ""]
    for i, step in enumerate(s for s in steps if s["kind"] == "tool"):
        shown = step["input"].get("command") or step["input"].get("file_path") or json.dumps(step["input"], ensure_ascii=False)
        lines += [f"### 第 {i + 1} 步 · {step['tool']}（第 {step['at']} 秒）", "", "```text", shown, "```", "",
                  "输出：", "", "```text", step.get("output", ""), "```", ""]
    lines += ["## Agent 最终回答", "", answer or "", ""]
    (folder / "transcript.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{case}: {sum(s['kind'] == 'tool' for s in steps)} 次工具调用，{replay['seconds']} 秒")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("pairs", nargs="+", help="CASE=agent-id")
    args = parser.parse_args()
    for pair in args.pairs:
        case, agent = pair.split("=", 1)
        convert(case, args.raw_dir / f"agent-{agent}.jsonl")


if __name__ == "__main__":
    raise SystemExit(main())
