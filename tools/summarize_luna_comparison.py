"""Rebuild the four-pair display summary from frozen scores and Codex run metrics."""
import json
from collections import Counter
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1] / "outputs" / "luna-skill-comparison"
ARMS = ("with_skill", "without_skill")
FIELDS = ("correct", "omitted", "incorrect", "input_tokens", "cached_input_tokens",
          "output_tokens", "total_tokens", "tool_calls", "failed_calls", "custom_code")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    rubric = read(ARCHIVE / "rubric.json")
    scores = read(ARCHIVE / "scores.json")
    cases = []
    for letter, question in rubric["cases"].items():
        case = {"case": letter, "question": question["question"]}
        for arm in ARMS:
            folder = ARCHIVE / letter / arm
            metrics = read(folder / "metrics.json")
            review = scores["cases"][letter][arm]
            counts = Counter(item["status"] for item in review["items"])
            assert {item["id"] for item in review["items"]} == set(question["items"])
            assert len(review["items"]) == len(question["items"])
            assert all(counts[key] == review[key] for key in ("correct", "omitted", "incorrect"))
            assert metrics["total_tokens"] == metrics["input_tokens"] + metrics["output_tokens"]
            assert all((folder / filename).is_file() for filename in metrics["files"])
            assert len(read(folder / "commands.json")) == metrics["tool_calls"]
            case[arm] = {**metrics, **review}
        cases.append(case)

    totals = {}
    for arm in ARMS:
        records = [c[arm] for c in cases]
        sums = {key: sum(r[key] for r in records) for key in FIELDS}
        sums["seconds"] = sum(r["duration_ms"] for r in records) / 1000
        sums["uncached_input_tokens"] = sums["input_tokens"] - sums["cached_input_tokens"]
        sums["structured_runs"] = sum(any(Path(n).suffix in (".tsv", ".json", ".csv") for n in r["files"]) for r in records)
        totals[arm] = sums
    summary = {"model": "gpt-5.6-luna", "reasoning_effort": "medium",
               "protocol": "protocol.md", "cases": cases, "totals": totals}
    (ARCHIVE / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
