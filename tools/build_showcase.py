"""Build the offline showcase page outputs/showcase/index.html from real outputs only.

Embeds: Claude and Luna replays (outputs/agent-runs and outputs/tissue-grounding), files, the internal pipeline
steps of one real run, genome-wide explorer data and every number from outputs/analysis/summary.json.

    python -X utf8 tools/build_showcase.py
"""
import csv
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

from evidence_summary import load_extension, normalize_display

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/showcase"
SKILLS = ROOT / ".agents/skills"
PIPELINE_RUN = ROOT / "outputs/consistency/01_inflammation"
MAX_ROWS = 40


def read(path):
    return path.read_text(encoding="utf-8")


def tsv_preview(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle, delimiter="\t"))
    return {"header": rows[0] if rows else [], "rows": rows[1:MAX_ROWS + 1], "total": max(0, len(rows) - 1)}


def run_files(folder):
    """Files written by the Skill in one agent run, as shown in the replay's file panel."""
    files = []
    for path in sorted(folder.iterdir()):
        if path.suffix == ".tsv":
            files.append({"name": path.name, "kind": "tsv", **tsv_preview(path)})
        elif path.name == "result.json":
            result = json.loads(read(path))
            brief = {k: result.get(k) for k in ("skill", "status", "summary", "warnings", "artifacts")}
            brief["data_keys"] = sorted(result.get("data", {}).keys())
            brief["counts"] = result.get("data", {}).get("counts")
            files.append({"name": path.name, "kind": "json", "text": json.dumps(brief, ensure_ascii=False, indent=2)})
        elif path.suffix == ".md":
            files.append({"name": path.name, "kind": "md", "text": read(path)})
    return files


def pipeline_steps():
    result = json.loads(read(PIPELINE_RUN / "result.json"))
    steps = []
    for stage in result["data"]["skill_pipeline"]:
        folder = PIPELINE_RUN / "stages" / stage["skill"]
        stage_result = json.loads(read(folder / "result.json"))
        files = [p.name for p in sorted(folder.iterdir()) if p.name != "result.json"]
        preview = None
        for name in ("gene_mapping.tsv", "audit.tsv", "consistency.tsv", "expression_evidence.tsv", "comparisons.tsv"):
            if name in files:
                preview = {"name": name, **tsv_preview(folder / name)}
                break
        steps.append({"id": stage["skill"].replace("omics-", ""), "status": stage_result["status"],
                      "summary": stage_result["summary"], "seconds": stage_result["execution"]["elapsed_seconds"],
                      "files": files, "preview": preview})
    return {"query": result["query"], "summary": result["summary"], "steps": steps}


def luna_replays():
    archive = ROOT / "outputs/tissue-grounding"
    session = read(archive / "session.md")
    model = json.loads(read(archive / "verification.json"))["model"]
    cases = {
        "A": "四个基因的双研究复核",
        "B": "银屑病牙龈组织查询",
        "C": "指定微阵列研究查询 IL6",
        "D": "列出研究供选择",
    }
    replays = []
    for case, title in cases.items():
        folder = archive / case
        result = json.loads(read(folder / "result.json"))
        question = result["request_context"]["question"]
        section = re.search(rf"^## {case}$\n(.*?)(?=^## |\Z)", session, re.MULTILINE | re.DOTALL)
        command = re.search(r"^实际命令：`(.+)`$", section[1], re.MULTILINE) if section else None
        if not command or question not in command[1]:
            raise ValueError(f"Luna 用例 {case} 的会话命令与归档问题不匹配")
        replays.append({
            "case": case, "title": title, "model": model, "request": question,
            "steps": [{"kind": "tool", "tool": "PowerShell", "input": {"command": command[1]},
                       "output": f"result.json · {result['status']}\n{result['summary']}"}],
            "run_dir": folder.relative_to(ROOT).as_posix(), "files": run_files(folder),
            "answer": read(folder / "answer.md"),
        })
    return replays


def luna_example():
    """Render the recorded question and four answers from the final tissue-grounding run."""
    result = json.loads(read(ROOT / "outputs/tissue-grounding/A/result.json"))
    data = result["data"]
    study_ids = data["independent_studies"]
    assay_names = {"bulk_rna_seq": "RNA-seq", "bulk_microarray": "微阵列"}
    by_id = {study["independent_study_id"]: study for study in data["candidates"]}
    headings = []
    for study_id in study_ids:
        study = by_id[study_id]
        headings.append(f'<th scope="col">{escape(study_id)} · {assay_names[study["assay"]]}'
                        f'<small>皮损 {study["disease_n"]} / 对照 {study["control_n"]}</small></th>')
    body = []
    for gene in data["consistency"]:
        evidence = {row["independent_study_id"]: row for row in gene["study_evidence"]}
        cells = []
        for study_id in study_ids:
            row = evidence[study_id]
            if row["status"] == "not_in_result":
                cells.append("<td>无记录</td>")
            else:
                fc, p = row["log2fc"], row["adjusted_p"]
                effect = "缺效应量" if fc is None else ("0.0" if fc == 0 else f"{fc:+.1f}")
                significance = "缺校正 P" if p is None else f"校正 P = {p:.3g}"
                cells.append(f"<td><b>{effect}</b><small>{significance}</small></td>")
        if gene["replicated_significance"]:
            verdict = "两项均显著" + ("上调" if gene["classification"] == "concordant_up" else "下调")
        elif gene["significant_direction_conflict"]:
            verdict = "两项均显著，方向相反"
        elif gene["studies_with_gene"] == 0:
            verdict = "两项均无记录，变化未知"
        else:
            verdict = "统计不完整，重复支持未定"
        body.append(f'<tr><th scope="row">{escape(gene["input_target"])}</th>{"".join(cells)}<td>{verdict}</td></tr>')
    return {
        "<!--__QUESTION__-->": escape(result["request_context"]["question"]),
        "<!--__STATUS__-->": escape(result["status"]),
        "<!--__STUDIES__-->": "".join(headings),
        "<!--__ROWS__-->": "".join(body),
    }


def course_comparison():
    archive = ROOT / "outputs/luna-course-comparison"
    result = json.loads(read(archive / "summary.json"))
    for run in result["runs"]:
        folder = (archive / run["id"]).resolve()

        def archive_link(relative):
            path = (ROOT / relative).resolve()
            path.relative_to(folder)
            if not path.is_file():
                raise FileNotFoundError(path)
            return "../luna-course-comparison/" + quote(path.relative_to(archive).as_posix())

        run["answer_text"] = read(ROOT / run["answer"])
        run["answer"] = archive_link(run["answer"])
        run["files"] = {name: archive_link(path) for name, path in run["files"].items()}
        run["extra_files"] = [archive_link(path) for path in run.get("extra_files", [])]
        for key in ("metrics_path", "usage_path"):
            run["usage"][key] = archive_link(run["usage"][key])
    return result


def main():
    summary = json.loads(read(ROOT / "outputs/analysis/summary.json"))
    final = ROOT / "outputs/verification/latest/reproduction.json"
    if not final.is_file():
        final = ROOT / "outputs/verification/reproduction.json"
    if final.is_file():  # the analysis step only saw a mid-run snapshot
        summary["reproduction"] = json.loads(read(final))
    explorer = json.loads(read(ROOT / "outputs/analysis/explorer.json"))
    replays = []
    for folder in sorted((ROOT / "outputs/agent-runs").iterdir()):
        if not (folder / "replay.json").is_file():
            continue
        replay = json.loads(read(folder / "replay.json"))
        runs = [p for p in sorted(folder.iterdir()) if p.is_dir()]
        replay["run_dir"] = runs[0].relative_to(ROOT).as_posix() if runs else None
        replay["files"] = run_files(runs[0]) if runs else []
        replay.pop("convention", None)
        replays.append(replay)
    payload = {"summary": summary, "explorer": explorer, "replays": replays,
               "lunaReplays": luna_replays(), "pipeline": pipeline_steps()}
    payload["courseComparison"] = course_comparison()
    payload["extension"] = load_extension(ROOT)
    # Only the display copy is normalized; all source archives remain byte-identical.
    payload = normalize_display(payload)
    template = read(Path(__file__).with_name("showcase_template.html"))
    for marker, fragment in luna_example().items():
        template = template.replace(marker, fragment)
    script = read(SKILLS / "omics-visualization/assets/explorer.js")
    page = (template.replace("/*__EXPLORER__*/", script)
            .replace("/*__DATA__*/null", json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")))
    if re.search(r"(?<![A-Za-z])[A-Za-z]:[\\\\/]", page):
        raise ValueError("展示页仍含本机绝对路径；请修正展示层路径转换。")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"showcase: {OUT / 'index.html'} ({len(page) / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
