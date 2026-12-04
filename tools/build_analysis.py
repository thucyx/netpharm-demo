"""Compute every number and figure used by the report and the showcase from the Skill's real outputs.

Inputs (all produced by earlier steps of reproduce.py):
  .agents/skills/omics-validation/data/*.tsv     full published statistics of both studies
  outputs/baseline|consistency/<panel>/result.json   the Skill's paired runs (evaluate.py)
  outputs/evaluation/summary.json, audit.tsv          paired evaluation and 90-row source audit
  outputs/edge-cases/summary.json                     edge-case runs (tools/run_edge_cases.py)
  outputs/agent-runs/*/replay.json                    natural-language agent runs
Outputs:
  outputs/analysis/summary.json        all numbers (single source for report + showcase)
  outputs/analysis/candidates.tsv      24 unique candidate genes with both studies' evidence
  outputs/analysis/explorer.json       genome-wide points for the interactive volcano/scatter
  outputs/analysis/figures/*.pdf|png   report figures

    python -X utf8 tools/build_analysis.py
"""
from collections import Counter
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".agents/skills/omics-validation/data"
OUTPUTS = ROOT / "outputs"
OUT = OUTPUTS / "analysis"
FIG = OUT / "figures"
PANELS = ("01_inflammation", "02_skin_barrier", "03_mapping_and_missing")
PANEL_NAMES = {"01_inflammation": "炎症与免疫", "02_skin_barrier": "皮肤屏障", "03_mapping_and_missing": "映射与缺失"}
RNA_ID, ARRAY_ID = "E-GEOD-54456:g2_g1", "E-GEOD-14905:g3_g1"
ALPHA = 0.05
GRID = [(0.05, 0.0), (0.01, 0.0), (0.001, 0.0), (0.05, 0.5), (0.05, 1.0)]

# Colours (dataviz reference palette): diverging red/blue for direction, gray background,
# violet / orange for "same direction" / "opposite direction" candidate classes.
UP, DOWN, GRAY, LIGHT = "#CE83A1", "#73B6B4", "#B8AEC4", "#ECE7F1"
SAME, OPPOSITE, INK, MUTED = "#A694C7", "#E0AA93", "#342E43", "#726B80"


def num(value):
    if value is None:
        return None
    text = str(value).strip()
    if text.casefold() in {"", "na", "nan", "none", "null"}:
        return None
    return float(text)


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def load_study(name):
    table = {}
    for row in read_tsv(DATA / name):
        table[row["gene_id"]] = {"symbol": row["gene_symbol"], "fc": num(row["log2fc"]), "p": num(row["adjusted_p"]),
                                 "row": row["source_row"], "probe": row.get("design_element")}
    return table


def study_stats(table):
    rows = list(table.values())
    with_fc = [r for r in rows if r["fc"] is not None]
    full = [r for r in with_fc if r["p"] is not None]
    sig = [r for r in full if r["p"] < ALPHA]
    return {"genes": len(rows), "with_effect": len(with_fc), "with_effect_and_p": len(full),
            "significant": len(sig), "significant_up": sum(r["fc"] > 0 for r in sig),
            "significant_down": sum(r["fc"] < 0 for r in sig),
            "significant_abs_fc_ge_1": sum(abs(r["fc"]) >= 1 for r in sig),
            "zero_reported": sum(r["fc"] == 0 for r in with_fc)}


def direction(x, y):
    if x is None or y is None or x == 0 or y == 0:
        return None
    return "same" if (x > 0) == (y > 0) else "opposite"


def tally(pairs, alpha, floor):
    """pairs: (fc1, p1, fc2, p2). Same rule as the Skill: nonzero effects give a direction vote."""
    n = same = same_dual = opp_dual = 0
    for x, px, y, py in pairs:
        d = direction(x, y)
        if d is None:
            continue
        n += 1
        same += d == "same"
        if px is not None and py is not None and max(px, py) < alpha and min(abs(x), abs(y)) >= floor:
            same_dual += d == "same"
            opp_dual += d == "opposite"
    pct = lambda k: round(100 * k / n, 1) if n else None
    return {"alpha": alpha, "min_abs_log2fc": floor, "comparable": n, "same": same, "same_pct": pct(same),
            "same_dual_significant": same_dual, "same_dual_significant_pct": pct(same_dual),
            "opposite_dual_significant": opp_dual}


def candidate_table():
    """Unique candidate genes across the three panels, from the Skill's consistency results."""
    genes, inputs, unmapped = {}, [], []
    for panel in PANELS:
        result = json.loads((OUTPUTS / "consistency" / panel / "result.json").read_text(encoding="utf-8"))
        for summary in result["data"]["consistency"]:
            inputs.append((panel, summary["input_target"]))
            if not summary["gene_id"]:
                unmapped.append({"panel": panel, "input": summary["input_target"]})
                continue
            evidence = {e["comparison_id"]: e for e in summary["study_evidence"]}
            gene = genes.setdefault(summary["gene_id"], {
                "gene_id": summary["gene_id"], "symbol": summary["gene_symbol"], "panels": [], "inputs": [],
                "classification": summary["classification"],
                "replicated": summary["replicated_significance"],
                "significant_conflict": summary["significant_direction_conflict"]})
            gene["panels"].append(PANEL_NAMES[panel]) if PANEL_NAMES[panel] not in gene["panels"] else None
            gene["inputs"].append(summary["input_target"].strip())
            for prefix, cid in (("rna", RNA_ID), ("array", ARRAY_ID)):
                e = evidence.get(cid)
                status = None if e is None else e["status"]
                values = (None, None, None) if e is None else (e["log2fc"], e["adjusted_p"], e.get("design_element"))
                old = gene.get(prefix + "_status")
                if old is not None and (old, gene[prefix + "_fc"], gene[prefix + "_p"]) != (status, values[0], values[1]):
                    raise ValueError("同一基因在不同面板的证据不一致：" + summary["gene_id"])
                gene.update({prefix + "_status": status, prefix + "_fc": values[0], prefix + "_p": values[1],
                             prefix + "_probe": values[2]})
    for gene in genes.values():
        gene["inputs"] = list(dict.fromkeys(gene["inputs"]))
        d = direction(gene["rna_fc"], gene["array_fc"])
        gene["direction"] = d
        both_sig = gene["rna_status"] == "significant" and gene["array_status"] == "significant"
        gene["category"] = ("不可比较" if d is None else
                            "同向·双显著" if d == "same" and both_sig else
                            "同向·未双显著" if d == "same" else
                            "反向·双显著" if both_sig else "反向·未双显著")
    return genes, inputs, unmapped


def transition(genes):
    """What the second study adds to genes the baseline (RNA-seq only) called significant."""
    base_sig = [g for g in genes.values() if g["rna_status"] == "significant"]
    def second(g):
        if g["array_status"] in (None, "not_in_result", "ambiguous_measurement", "ambiguous_id"):
            return "第二研究无可用记录"
        return g["category"]
    counts = Counter(second(g) for g in base_sig)
    examples = {}
    for g in sorted(base_sig, key=lambda g: g["symbol"]):
        examples.setdefault(second(g), []).append(g["symbol"])
    others = Counter(g["rna_status"] for g in genes.values() if g["rna_status"] != "significant")
    return {"baseline_significant": len(base_sig), "by_second_study": dict(counts), "examples": examples,
            "baseline_not_significant": dict(others)}


def status_counts():
    out = {}
    for method in ("baseline", "consistency"):
        for panel in PANELS:
            result = json.loads((OUTPUTS / method / panel / "result.json").read_text(encoding="utf-8"))
            out.setdefault(method, {})[panel] = dict(Counter(r["status"] for r in result["data"]["validation"]))
    return out


def place_labels(ax, items, min_gap=11, dx=14):
    """Greedy vertical de-overlap of text labels with leader lines. items: (x, y, text)."""
    if not items:
        return
    ax.figure.canvas.draw()
    to_px, to_data = ax.transData.transform, ax.transData.inverted().transform
    for side in (1, -1):
        group = sorted(((to_px((x, y)), t) for x, y, t in items if (x >= 0) == (side == 1)), key=lambda v: v[0][1])
        placed = []
        for (px, py), text in group:
            ty = py if not placed else max(py, placed[-1] + min_gap)
            placed.append(ty)
            lx, ly = to_data((px + side * dx, ty))
            ax.annotate(text, xy=to_data((px, py)), xytext=(lx, ly), textcoords="data", fontsize=7.5, color=INK,
                        ha="left" if side == 1 else "right", va="center", zorder=5,
                        arrowprops=dict(arrowstyle="-", color=MUTED, lw=.5, shrinkA=0, shrinkB=3))


def figures(rna, array, genes, background_pairs, sensitivity, statuses, agent_runs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    plt.rcParams.update({"font.family": ["Microsoft YaHei", "SimHei", "DejaVu Sans"], "axes.unicode_minus": False,
                         "pdf.fonttype": 42, "font.size": 9, "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK,
                         "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececE8", "grid.linewidth": .6})
    FIG.mkdir(parents=True, exist_ok=True)

    def save(fig, name):
        fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
        fig.savefig(FIG / f"{name}.png", dpi=200, bbox_inches="tight")
        plt.close(fig)

    def nlp(p):
        return 320.0 if p == 0 else min(320.0, -math.log10(p))

    key = {"IL17A", "IL6", "FLG", "DEFB4A", "S100A7", "CXCL8", "KRT16", "CLDN1", "S100A9", "IL23A", "CCL20", "TNF"}
    # Figure: volcano plots of both full tables with candidates highlighted
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, table, prefix, title in ((axes[0], rna, "rna", "GSE54456 · RNA-seq（92 皮损 / 82 健康）"),
                                     (axes[1], array, "array", "GSE14905 · 微阵列（33 皮损 / 21 健康）")):
        pts = [(r["fc"], nlp(r["p"])) for r in table.values() if r["fc"] is not None and r["p"] is not None]
        for color, sel in ((LIGHT, lambda f, y: 10 ** -y >= ALPHA), (UP, lambda f, y: 10 ** -y < ALPHA and f > 0),
                           (DOWN, lambda f, y: 10 ** -y < ALPHA and f < 0)):
            xs = [f for f, y in pts if sel(f, y)]
            ys = [y for f, y in pts if sel(f, y)]
            ax.scatter(xs, ys, s=2.5, c=color, alpha=.45 if color != LIGHT else .6, linewidths=0, rasterized=True)
        ax.axhline(-math.log10(ALPHA), color=MUTED, lw=.7, ls="--")
        ax.axvline(0, color="#c3c2b7", lw=.6)
        cand = [g for g in genes.values() if g[prefix + "_fc"] is not None and g[prefix + "_p"] is not None]
        ax.scatter([g[prefix + "_fc"] for g in cand], [nlp(g[prefix + "_p"]) for g in cand], s=26,
                   facecolors="none", edgecolors=INK, linewidths=1.0, zorder=3)
        ax.set_yscale("function", functions=(lambda v: np.sqrt(np.clip(v, 0, None)), lambda v: v ** 2))
        place_labels(ax, [(g[prefix + "_fc"], nlp(g[prefix + "_p"]), g["symbol"]) for g in cand if g["symbol"] in key])
        ax.set_xlabel("log$_2$FC（皮损 / 健康）")
        ax.set_ylabel("−log$_{10}$ 校正 P（平方根刻度）")
        ax.set_title(title, fontsize=9.5, loc="left")
        ax.text(.99, .02, f"{len(pts):,} 个有统计的基因\n黑圈：{len(cand)} 个候选", transform=ax.transAxes,
                ha="right", va="bottom", fontsize=7.5, color="#52514e")
    save(fig, "volcano")

    # Figure: cross-study scatter, genome background + candidates
    fig, ax = plt.subplots(figsize=(5.6, 5))
    xs = [x for x, _, y, _ in background_pairs if direction(x, y)]
    ys = [y for x, _, y, _ in background_pairs if direction(x, y)]
    hb = ax.hexbin(xs, ys, gridsize=70, bins="log", cmap=LinearSegmentedColormap.from_list("g", ["#f4f3ef", "#52514e"]),
                   mincnt=1, linewidths=0)
    ax.axhline(0, color="#c3c2b7", lw=.7)
    ax.axvline(0, color="#c3c2b7", lw=.7)
    for cat, color, marker in (("同向·双显著", SAME, "o"), ("同向·未双显著", SAME, "^"),
                               ("反向·双显著", OPPOSITE, "o"), ("反向·未双显著", OPPOSITE, "^")):
        sel = [g for g in genes.values() if g["category"] == cat]
        ax.scatter([g["rna_fc"] for g in sel], [g["array_fc"] for g in sel], s=34, c=color, marker=marker,
                   edgecolors="white", linewidths=1.2, zorder=3, label=f"{cat}（{len(sel)}）")
    place_labels(ax, [(g["rna_fc"], g["array_fc"], g["symbol"]) for g in genes.values()
                      if g["direction"] and (g["symbol"] in key or g["direction"] == "opposite")])
    ax.set_xlabel("GSE54456 RNA-seq log$_2$FC")
    ax.set_ylabel("GSE14905 微阵列 log$_2$FC")
    ax.legend(loc="upper left", fontsize=7.5, frameon=False)
    fig.colorbar(hb, ax=ax, shrink=.6, label="背景基因数（对数色标）")
    save(fig, "cross_study")

    # Figure: candidate evidence heatmap
    order = sorted(genes.values(), key=lambda g: (["同向·双显著", "同向·未双显著", "反向·双显著", "反向·未双显著", "不可比较"].index(g["category"]), g["symbol"]))
    fig, ax = plt.subplots(figsize=(3.6, 7.4))
    cmap = LinearSegmentedColormap.from_list("d", [DOWN, "#f0efec", UP])
    norm = TwoSlopeNorm(vmin=-3, vcenter=0, vmax=3)
    for i, g in enumerate(order):
        for j, prefix in enumerate(("rna", "array")):
            fc, status = g[prefix + "_fc"], g[prefix + "_status"]
            color = "#ffffff" if fc is None else cmap(norm(max(-3, min(3, fc))))
            ax.add_patch(plt.Rectangle((j, i), .96, .92, color=color, ec="#e1e0d9", lw=.5))
            label = {"not_in_result": "ND", "ambiguous_measurement": "AMB", None: "ND"}.get(status)
            if label is None:
                label = ("0" if fc == 0 else f"{fc:+.1f}") + ("*" if status == "significant" else "?" if status == "missing_statistics" else "")
            ax.text(j + .48, i + .48, label, ha="center", va="center", fontsize=7.5,
                    color=INK)
        ax.text(-.08, i + .48, g["symbol"], ha="right", va="center", fontsize=8)
        ax.text(2.06, i + .48, g["category"], ha="left", va="center", fontsize=7, color="#52514e")
    ax.set_xlim(-.9, 3.4)
    ax.set_ylim(len(order), -.6)
    ax.text(.48, -.35, "RNA-seq", ha="center", fontsize=8)
    ax.text(1.48, -.35, "微阵列", ha="center", fontsize=8)
    ax.axis("off")
    save(fig, "candidate_heatmap")

    # Figure: row-status composition, baseline vs consistency per panel
    labels = [("significant", "显著", "#A9C6E6"), ("not_significant", "未达显著", "#DCE9F6"),
              ("missing_statistics", "缺统计", "#F1DFB4"), ("ambiguous_measurement", "多测量歧义", "#E9C5D6"),
              ("not_in_result", "结果表无记录", "#D1C8DD")]
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    bars = [(f"{PANEL_NAMES[p]}\n{'单研究' if m == 'baseline' else '双研究复核'}", statuses[m][p]) for p in PANELS for m in ("baseline", "consistency")]
    left = [0] * len(bars)
    for status, name, color in labels:
        vals = [b[1].get(status, 0) for b in bars]
        if not any(vals):
            continue
        ax.barh(range(len(bars)), vals, left=left, color=color, edgecolor="white", linewidth=1.5, label=name, height=.7)
        for i, v in enumerate(vals):
            if v:
                ax.text(left[i] + v / 2, i, str(v), ha="center", va="center", fontsize=7.5,
                        color=INK)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(range(len(bars)), [b[0] for b in bars], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlabel("证据行数（输入 × 比较）")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=5, fontsize=7.5, frameon=False, loc="lower center", bbox_to_anchor=(.45, 1.0))
    save(fig, "status_rows")

    # Figure: threshold sensitivity (candidate vs genome background), same denominator
    fig, ax = plt.subplots(figsize=(5.6, 3))
    names = [f"P<{a:g}" + (f"\n|FC|≥{f:g}" if f else "") for a, f in GRID]
    for group, color, label in (("candidates", SAME, "候选基因"), ("background", MUTED, "全基因组共有基因")):
        vals = [r["same_dual_significant_pct"] for r in sensitivity[group]]
        ax.plot(range(len(GRID)), vals, marker="o", color=color, lw=2, ms=6, label=label)
        for i, v in enumerate(vals):
            ax.annotate(f"{v:.1f}%", (i, v), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(GRID)), names, fontsize=7.5)
    ax.set_ylabel("同向且两研究均显著（%）")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "sensitivity")

    # Figure: agent runs timeline
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    for i, run in enumerate(agent_runs):
        ax.plot([0, run["seconds"]], [i, i], color="#e1e0d9", lw=6, solid_capstyle="round")
        for step in run["tools"]:
            color = {"Read": DOWN, "Bash": SAME}.get(step["tool"], MUTED)
            ax.scatter(step["at"], i, s=60, c=color, edgecolors="white", linewidths=1.5, zorder=3)
        ax.text(run["seconds"] + 1, i, f"{run['seconds']:.0f} s · {run['status']}", va="center", fontsize=7.5)
    ax.set_yticks(range(len(agent_runs)), [f"用例 {r['case']}" for r in agent_runs])
    ax.invert_yaxis()
    ax.set_xlabel("自提出请求起的秒数（每个点是一次工具调用；蓝：Read 工具读文件，紫：Bash 工具运行命令）")
    ax.set_xlim(0, max(r["seconds"] for r in agent_runs) + 12)
    ax.grid(axis="y", visible=False)
    save(fig, "agent_timeline")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rna, array = load_study("E-GEOD-54456_g2_g1.tsv"), load_study("E-GEOD-14905_g3_g1.tsv")
    excluded = json.loads((DATA / "E-GEOD-14905_g3_g1_excluded_measurements.json").read_text(encoding="utf-8"))
    catalog = json.loads((DATA / "catalog_replication.json").read_text(encoding="utf-8"))
    genes, inputs, unmapped = candidate_table()

    # Candidate rows must agree with the full source tables (independent re-check of the Skill's extraction)
    for g in genes.values():
        for prefix, table in (("rna", rna), ("array", array)):
            src = table.get(g["gene_id"])
            if g[prefix + "_status"] in ("significant", "not_significant", "missing_statistics"):
                if src is None or (src["fc"], src["p"]) != (g[prefix + "_fc"], g[prefix + "_p"]):
                    raise ValueError(f"候选 {g['symbol']} 与原始表不一致")

    shared = rna.keys() & array.keys()
    background_pairs = [(rna[i]["fc"], rna[i]["p"], array[i]["fc"], array[i]["p"]) for i in shared]
    cand_pairs = [(g["rna_fc"], g["rna_p"], g["array_fc"], g["array_p"]) for g in genes.values()]
    sensitivity = {"candidates": [tally(cand_pairs, a, f) for a, f in GRID],
                   "background": [tally(background_pairs, a, f) for a, f in GRID]}
    outside = [(rna[i]["fc"], rna[i]["p"], array[i]["fc"], array[i]["p"]) for i in shared - genes.keys()]
    rna_sig_bg = [p for p in background_pairs if p[1] is not None and p[1] < ALPHA]

    ranked = sorted(abs(r["fc"]) for r in rna.values() if r["fc"] is not None and r["p"] is not None)
    for g in genes.values():
        if g["rna_fc"] is not None and g["rna_p"] is not None:
            below = sum(1 for v in ranked if v < abs(g["rna_fc"]))
            g["rna_abs_fc_percentile"] = round(100 * below / len(ranked), 1)

    cats = Counter(g["category"] for g in genes.values())
    replays = []
    for folder in sorted((OUTPUTS / "agent-runs").glob("*/replay.json")):
        replay = json.loads(folder.read_text(encoding="utf-8"))
        runs = [p for p in folder.parent.iterdir() if p.is_dir()]
        status = json.loads((runs[0] / "result.json").read_text(encoding="utf-8"))["status"] if runs else None
        tools = [{"tool": s["tool"], "at": s["at"]} for s in replay["steps"] if s["kind"] == "tool"]
        replays.append({"case": replay["case"], "title": replay["title"], "request": replay["request"],
                        "seconds": replay["seconds"], "model": replay["model"], "tools": tools,
                        "tool_calls": len(tools), "status": status,
                        "read_skill": any("SKILL.md" in json.dumps(s.get("input", {}), ensure_ascii=False) for s in replay["steps"]),
                        "commands": [s["input"].get("command") for s in replay["steps"] if s["kind"] == "tool" and s["tool"] == "Bash"]})
    evaluation = json.loads((OUTPUTS / "evaluation/summary.json").read_text(encoding="utf-8"))
    edge = json.loads((OUTPUTS / "edge-cases/summary.json").read_text(encoding="utf-8"))
    statuses = status_counts()
    audit = read_tsv(OUTPUTS / "evaluation/audit.tsv")
    reproduction = OUTPUTS / "verification/reproduction.json"

    summary = {
        "alpha": ALPHA,
        "studies": [{k: c.get(k) for k in ("id", "dataset_id", "assay", "platform", "test_group", "reference_group",
                                           "disease_n", "control_n", "disease_runs", "control_runs", "gene_count",
                                           "excluded_gene_count", "raw_measurement_count", "source_version",
                                           "retrieved_at", "adjustment_method", "source_url", "geo_url",
                                           "publication_url", "independent_study_id")} for c in catalog["comparisons"]],
        "study_stats": {RNA_ID: study_stats(rna), ARRAY_ID: study_stats(array)},
        "excluded_measurements": {"genes": len(excluded), "examples": [e["gene_symbol"] for e in excluded[:6]]},
        "panels": {p: {"name": PANEL_NAMES[p], **next(m for m in evaluation["metrics"] if m["case"] == p)} for p in PANELS},
        "evaluation": {"baseline_preserved": evaluation["baseline_preserved"], "audit": evaluation["audit"],
                       "audit_pass": sum(r["check"] == "PASS" for r in audit)},
        "row_status": statuses,
        "candidates": {"raw_inputs": len(inputs), "distinct_input_names": len({t.strip().casefold() for _, t in inputs}),
                       "unique_genes": len(genes), "unmapped_inputs": unmapped,
                       "comparable": sum(g["direction"] is not None for g in genes.values()),
                       "same": sum(g["direction"] == "same" for g in genes.values()),
                       "categories": dict(cats),
                       "replicated": sum(g["replicated"] for g in genes.values()),
                       "significant_conflict": [g["symbol"] for g in genes.values() if g["significant_conflict"]],
                       "opposite": [g["symbol"] for g in genes.values() if g["direction"] == "opposite"],
                       "not_comparable": {g["symbol"]: (g["rna_status"], g["array_status"], g["rna_fc"], g["array_fc"])
                                          for g in genes.values() if g["direction"] is None}},
        "transition": transition(genes),
        "background": {"shared_genes": len(shared),
                       "rna_only": len(rna.keys() - array.keys()), "array_only": len(array.keys() - rna.keys()),
                       "main": tally(background_pairs, ALPHA, 0.0),
                       "outside_candidates": tally(outside, ALPHA, 0.0),
                       "rna_significant_subset": tally(rna_sig_bg, ALPHA, 0.0)},
        "sensitivity": sensitivity,
        "edge_cases": edge["cases"],
        "agent_runs": replays,
        "reproduction": json.loads(reproduction.read_text(encoding="utf-8")) if reproduction.is_file() else None,
    }
    from evidence_summary import normalize_display
    summary = normalize_display(summary)
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    fields = ["symbol", "gene_id", "panels", "inputs", "rna_fc", "rna_p", "rna_status", "array_fc", "array_p",
              "array_status", "array_probe", "direction", "category", "replicated", "significant_conflict",
              "rna_abs_fc_percentile"]
    with (OUT / "candidates.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for g in sorted(genes.values(), key=lambda g: g["symbol"]):
            writer.writerow({k: "; ".join(v) if isinstance(v, list) else "NA" if v is None else v for k, v in g.items()})

    def points(table):
        rows = [(r["symbol"], r["fc"], r["p"]) for r in table.values() if r["fc"] is not None and r["p"] is not None]
        return {"symbol": [s for s, _, _ in rows], "fc": [f for _, f, _ in rows],
                "nlp": [round(320.0 if p == 0 else min(320.0, -math.log10(p)), 3) for _, _, p in rows]}
    pairs = [(rna[i]["symbol"], rna[i]["fc"], array[i]["fc"]) for i in sorted(shared) if direction(rna[i]["fc"], array[i]["fc"])]
    explorer = {"rna": points(rna), "array": points(array),
                "pairs": {"symbol": [s for s, _, _ in pairs], "x": [x for _, x, _ in pairs], "y": [y for _, _, y in pairs]},
                "candidates": sorted(genes.values(), key=lambda g: g["symbol"])}
    (OUT / "explorer.json").write_text(json.dumps(explorer, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    figures(rna, array, genes, background_pairs, sensitivity, statuses, replays)
    print(json.dumps({"unique_genes": len(genes), "categories": dict(cats), "background": summary["background"]["main"],
                      "transition": summary["transition"]["by_second_study"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
