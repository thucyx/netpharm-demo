"""Rebuild aggregate measures from reviewed trial records; never starts inference."""
import itertools
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / "outputs"
ARCHIVE = ROOT / "luna-three-arm-runs"
ARMS = ("with_skill", "without_skill", "without_skill_checklist")
METRICS = ("total_tokens","uncached_input_tokens","cached_input_tokens","output_tokens","seconds","tool_calls")


def read(f):
    return json.loads(f.read_text(encoding="utf-8-sig"))


def group_stats(rows):
    out = {"n": len(rows)}
    for k in ("correct","omitted","incorrect","answer_full","four_files","content_pass","content_unresolved","traceable","four_anywhere"):
        out[k] = sum(r[k] for r in rows)
    out["items"] = sum(out[k] for k in ("correct","omitted","incorrect"))
    for k in METRICS:
        v = [r[k] for r in rows if r[k] is not None]
        out[k] = dict(n=len(v), min=min(v), median=median(v), max=max(v), sum=sum(v)) if v else None
    return out


def main():
    plan = read(ROOT / "luna-three-arm-protocol/schedule-total10.json")
    runs = []
    for row in plan["runs"]:
        d = ARCHIVE / row["run_id"]
        m, score, audit, rev = (read(d / f) for f in ("metrics.json","answer-score.json","file-audit.json","file-review.json"))
        assert all(m[k] == row[k] for k in row)
        four = all(audit["standard_files"].values())
        assert rev["status"] != "pass" or four
        r = {**row, **{k:m.get(k) for k in ("total_tokens","input_tokens","cached_input_tokens","output_tokens","tool_calls","files")},
             **{k:score[k] for k in ("correct","omitted","incorrect")}, "file_review":rev,
             "answer_full":not (score["omitted"] or score["incorrect"]), "four_files":four,
             "content_pass":rev["status"]=="pass","content_unresolved":rev["status"]=="review","traceable":rev["traceable"]}
        r["uncached_input_tokens"] = r["input_tokens"]-r["cached_input_tokens"] if None not in (r["input_tokens"],r["cached_input_tokens"]) else None
        r["seconds"] = m["duration_ms"]/1000 if m["duration_ms"] is not None else None
        r["outside_artifacts"] = m.get("outside_artifacts", [])
        all_names = {Path(f).name for f in r["files"] + r["outside_artifacts"]}
        r["four_anywhere"] = {"comparisons.tsv","expression_evidence.tsv","result.json","report.md"} <= all_names
        runs.append(r)
    groups = {a:[r for r in runs if r["condition"]==a] for a in ARMS}
    assert len(runs)==30 and all(len(v)==10 for v in groups.values())
    by_case = {c:{a:group_stats([r for r in g if r["case"]==c]) for a,g in groups.items()} for c in "ABCD"}
    overall = {a:group_stats(g) for a,g in groups.items()}
    for a in ARMS:
        overall[a]["macro_case_accuracy"]=sum(by_case[c][a]["correct"]/by_case[c][a]["items"] for c in "ABCD")/4
    comparisons = []
    for left,right in itertools.combinations(ARMS,2):
        counters = {}
        for k in ("correct","four_files","content_pass","total_tokens","seconds"):
            pairs = [(a[k],b[k]) for a in groups[left] for b in groups[right] if a["block_id"]==b["block_id"] and None not in (a[k],b[k])]
            counters[k] = {"left_greater":sum(a>b for a,b in pairs),"equal":sum(a==b for a,b in pairs),"right_greater":sum(a<b for a,b in pairs)}
        comparisons.append({"left":left,"right":right,"counts":counters})
    cases = read(ROOT/"luna-skill-comparison/rubric.json")["cases"]
    data = dict(model=plan["model"], effort=plan["reasoning_effort"], n=len(runs),
                questions={c:v["question"] for c,v in cases.items()}, overall=overall,
                by_case=by_case, matched_blocks=comparisons, runs=runs)
    (ARCHIVE/"summary.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()

