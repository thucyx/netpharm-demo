"""Render one omics-validation result as an offline interactive page plus static figures.

    python -X utf8 <skill>/scripts/run.py --input <omics-validation 输出目录> --output-dir <新目录> [--skip-figures]

The page puts the queried genes on top of the study's complete published statistics (every gene with
an effect and adjusted P), so the reader sees where each candidate sits genome-wide.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
import math
from pathlib import Path
import platform
import sys
import time

SKILL = Path(__file__).resolve().parents[1]
ENGINE_DATA = SKILL.parent / "omics-validation" / "data"
sys.path.insert(0, str(ENGINE_DATA.parent))
from omics_baseline.provenance import portable_path, portable_argv, path_convention
UP, DOWN, LIGHT, INK, MUTED, SAME, OPPOSITE = "#e34948", "#2a78d6", "#e1e0d9", "#0b0b0b", "#898781", "#6250d6", "#eb6834"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def num(value):
    text = "" if value is None else str(value).strip()
    return None if text.casefold() in {"", "na", "nan", "none", "null"} else float(text)


def nlp(p):
    return 320.0 if p == 0 else round(min(320.0, -math.log10(p)), 3)


def load_full_table(comparison, alpha=0.05):
    """Complete published table for one comparison, from the sibling omics-validation data folder."""
    path = ENGINE_DATA / comparison["results_file"]
    if not path.is_file():
        raise FileNotFoundError(f"找不到 {path}；需要同级的 omics-validation Skill。")
    if comparison.get("results_sha256") and sha(path) != comparison["results_sha256"]:
        raise ValueError(f"{path.name} 的哈希与查询结果记录不一致")
    symbols, fcs, ys, significant = [], [], [], []
    with path.open(encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        col = {name: i for i, name in enumerate(header)}
        for line in handle:
            cells = line.rstrip("\n").split("\t")
            fc, p = num(cells[col["log2fc"]]), num(cells[col["adjusted_p"]])
            if fc is None or p is None:
                continue
            symbols.append(cells[col["gene_symbol"]]); fcs.append(fc); ys.append(nlp(p))
            significant.append(p < alpha)
    return {"symbol": symbols, "fc": fcs, "nlp": ys, "significant": significant}


def collect(result):
    data = result["data"]
    comparisons = data.get("candidates") or ([data["selected"]] if data.get("selected") else [])
    used = {r["comparison_id"] for r in data.get("validation", [])}
    comparisons = [c for c in comparisons if c["id"] in used]
    rows = data.get("validation", [])
    genes = {}
    for row in rows:
        key = row.get("gene_id") or "input:" + row["input_target"]
        gene = genes.setdefault(key, {"label": row.get("gene_symbol") or row["input_target"].strip(),
                                      "gene_id": row.get("gene_id"), "inputs": [], "studies": {}})
        if row["input_target"] not in gene["inputs"]:
            gene["inputs"].append(row["input_target"])
        gene["studies"][row["comparison_id"]] = {k: row.get(k) for k in (
            "log2fc", "adjusted_p", "direction", "status", "source_row", "design_element")}
    for summary in data.get("consistency", []) or []:
        key = summary.get("gene_id") or "input:" + summary["input_target"]
        if key in genes:
            genes[key].update(classification=summary["classification"],
                              replicated=summary["replicated_significance"],
                              conflict=summary["significant_direction_conflict"])
    return comparisons, list(genes.values())


def static_figures(comparisons, tables, genes, out, alpha):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib import font_manager
    installed = {f.name for f in font_manager.fontManager.ttflist}
    cjk = [f for f in ("Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "WenQuanYi Zen Hei") if f in installed]
    plt.rcParams.update({"font.family": cjk + ["DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none"})
    artifacts = {}
    fig, axes = plt.subplots(1, len(comparisons), figsize=(5 * len(comparisons), 4.2), squeeze=False)
    for ax, comp in zip(axes[0], comparisons):
        t = tables[comp["id"]]
        fc, y = np.array(t["fc"]), np.array(t["nlp"])
        sig = np.asarray(t["significant"], dtype=bool)
        ax.scatter(fc[~sig], y[~sig], s=2, c=LIGHT, linewidths=0, rasterized=True)
        ax.scatter(fc[sig & (fc > 0)], y[sig & (fc > 0)], s=2, c=UP, alpha=.45, linewidths=0, rasterized=True)
        ax.scatter(fc[sig & (fc < 0)], y[sig & (fc < 0)], s=2, c=DOWN, alpha=.45, linewidths=0, rasterized=True)
        for g in genes:
            s = g["studies"].get(comp["id"], {})
            if s.get("log2fc") is None or s.get("adjusted_p") is None:
                continue
            gx, gy = s["log2fc"], nlp(s["adjusted_p"])
            ax.scatter([gx], [gy], s=36, facecolors="none", edgecolors=INK, linewidths=1.1, zorder=3)
            ax.annotate(g["label"], (gx, gy), xytext=(6 if gx >= 0 else -6, 3), textcoords="offset points",
                        ha="left" if gx >= 0 else "right", fontsize=8)
        ax.axhline(-math.log10(alpha), color=MUTED, lw=.7, ls="--")
        ax.set_yscale("function", functions=(lambda v: np.sqrt(np.clip(v, 0, None)), lambda v: v ** 2))
        ax.set_title(f"{comp['dataset_id']}（{comp.get('disease_n')} vs {comp.get('control_n')}）", loc="left", fontsize=9.5)
        ax.set_xlabel("log$_2$FC（疾病 / 对照）"); ax.set_ylabel("−log$_{10}$ 校正 P（平方根刻度）")
    for ext in ("png", "svg"):
        fig.savefig(out / f"volcano.{ext}", dpi=200, bbox_inches="tight")
        artifacts[f"volcano_{ext}"] = f"volcano.{ext}"
    plt.close(fig)
    # effect matrix
    fig, ax = plt.subplots(figsize=(1.6 + 1.3 * len(comparisons), .42 * len(genes) + .9))
    for i, g in enumerate(genes):
        for j, comp in enumerate(comparisons):
            s = g["studies"].get(comp["id"], {})
            fc, status = s.get("log2fc"), s.get("status")
            v = 0 if fc is None else max(-3, min(3, fc)) / 3
            color = "#ffffff" if fc is None else (np.array(matplotlib.colors.to_rgb(UP if v > 0 else DOWN)) * abs(v) + np.array([.94, .94, .93]) * (1 - abs(v)))
            ax.add_patch(plt.Rectangle((j, i), .95, .9, color=color, ec="#e1e0d9"))
            text = {"not_in_result": "无记录", "ambiguous_measurement": "多探针", "ambiguous_id": "ID歧义"}.get(status)
            if text is None:
                text = "NA" if fc is None else f"{fc:+.1f}" + ("*" if status == "significant" else "?" if status == "missing_statistics" else "")
            ax.text(j + .47, i + .45, text, ha="center", va="center", fontsize=8)
        ax.text(-.08, i + .45, g["label"], ha="right", va="center", fontsize=8.5)
    for j, comp in enumerate(comparisons):
        ax.text(j + .47, -.3, comp["dataset_id"], ha="center", fontsize=8)
    ax.set_xlim(-1.2, len(comparisons)); ax.set_ylim(len(genes), -.7); ax.axis("off")
    for ext in ("png", "svg"):
        fig.savefig(out / f"effects.{ext}", dpi=200, bbox_inches="tight")
        artifacts[f"effects_{ext}"] = f"effects.{ext}"
    plt.close(fig)
    return artifacts


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="omics-validation 输出目录或其 result.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--skip-figures", action="store_true", help="不生成 PNG/SVG（无 matplotlib 时使用）")
    args = parser.parse_args()
    started, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    source = args.input / "result.json" if args.input.is_dir() else args.input
    out = args.output_dir.resolve()
    if out == source.resolve().parent:
        parser.error("请使用新的图表输出目录；此目录含输入分析结果")
    payload = {"skill": "omics-visualization", "status": "success", "summary": "", "data": {}, "evidence": [],
               "warnings": [], "artifacts": {}}
    try:
        result = json.loads(source.read_text(encoding="utf-8"))
        if result.get("skill") != "omics-validation":
            raise ValueError("输入必须是 omics-validation 的 result.json")
        if result.get("status") == "error":
            raise ValueError("上游查询失败：" + result["summary"])
        comparisons, genes = collect(result)
        out.mkdir(parents=True, exist_ok=True)
        payload["evidence"].append({"type": "input_result", "file": portable_path(source, "input"), "sha256": sha(source)})
        if not comparisons:
            payload.update(status="skipped", summary=f"输入状态为 {result['status']}，没有可展示的比较：{result['summary']}")
        else:
            alpha = result["data"].get("alpha", 0.05)
            tables = {c["id"]: load_full_table(c, alpha) for c in comparisons}
            for c in comparisons:
                payload["evidence"].append({"type": "published_statistics", "comparison_id": c["id"],
                                            "file": c["results_file"], "sha256": c.get("results_sha256")})
            page = {"query": result.get("query", {}), "status": result["status"], "summary": result["summary"],
                    "mode": result["data"].get("mode", "baseline"), "alpha": result["data"].get("alpha", 0.05),
                    "comparisons": [{k: c.get(k) for k in ("id", "dataset_id", "assay", "platform", "test_group",
                                                            "reference_group", "disease_n", "control_n", "source_url")}
                                    for c in comparisons],
                    "tables": tables, "genes": genes}
            template = (SKILL / "assets/page.html").read_text(encoding="utf-8")
            script = (SKILL / "assets/explorer.js").read_text(encoding="utf-8")
            title = f"{result.get('query', {}).get('disease', '')} · 表达证据可视化"
            html_text = (template.replace("/*__EXPLORER__*/", script)
                         .replace("__TITLE__", html.escape(title))
                         .replace("/*__DATA__*/null", json.dumps(page, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")))
            (out / "index.html").write_text(html_text, encoding="utf-8")
            payload["artifacts"]["page"] = "index.html"
            if not args.skip_figures:
                try:
                    payload["artifacts"].update(static_figures(comparisons, tables, genes, out, alpha))
                except ImportError:
                    payload["warnings"].append("未安装 matplotlib，未生成 PNG/SVG；交互页面不受影响。")
            shown = [g["label"] for g in genes]
            payload["summary"] = (f"已生成交互页面：{len(comparisons)} 项研究的全部 "
                                  f"{sum(len(t['fc']) for t in tables.values()):,} 个基因统计，标出 {len(shown)} 个查询基因。")
            payload["data"] = {"comparisons": [c["id"] for c in comparisons], "genes": shown,
                               "background_points": {k: len(v["fc"]) for k, v in tables.items()}}
            payload["warnings"].append("背景点是来源研究发布的全部基因统计，仅用于定位查询基因；页面不重新计算差异表达。")
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        payload.update(status="error", summary=f"可视化失败：{exc}")
        out.mkdir(parents=True, exist_ok=True)
    payload["artifacts"]["result"] = "result.json"
    payload["execution"] = {"skill": "omics-visualization", "started_at": started,
                            "elapsed_seconds": round(time.perf_counter() - clock, 3),
                            "argv": portable_argv([sys.executable, *sys.argv]), "python_version": platform.python_version(),
                            **path_convention()}
    (out / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(payload["summary"])
    return 1 if payload["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
