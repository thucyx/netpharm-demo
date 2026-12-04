"""Generate every number and table of the report from the real outputs, then compile report.pdf.

The manuscript uses generated tables and numeric macros from outputs/.
Needs XeLaTeX with ctex; set XELATEX to an existing compiler if not on PATH.
The build never installs missing packages. Use --keep-aux to retain compilation diagnostics.

    python -X utf8 report/build_report.py [--no-compile]
"""
import argparse
import csv
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

from build_extensions import generate as generate_extensions

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "outputs"
GEN = HERE / "generated"
RNA, ARR = "E-GEOD-54456:g2_g1", "E-GEOD-14905:g3_g1"
PANELS = ("01_inflammation", "02_skin_barrier", "03_mapping_and_missing")
STATUS = {"significant": "显著", "not_significant": "未达显著", "missing_statistics": "缺统计",
          "not_in_result": "无记录", "ambiguous_measurement": "多探针", "ambiguous_id": "ID歧义"}
CHECKMARK = r"\checkmark"
DIRN = {"up": "上调", "down": "下调", "zero_reported": "报告为0", "": "—", "NA": "—", None: "—"}


def tex(value):
    escapes = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
               "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
               "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(escapes.get(char, char) for char in str(value if value is not None else ""))


def answer_tex(markdown):
    """Typeset the archived answers' paragraphs, bullet lists and inline code."""
    lines = []
    in_list = False
    for line in markdown.splitlines():
        is_item = line.startswith("- ")
        if is_item and not in_list:
            lines.append(r"\begin{itemize}\setlength{\itemsep}{0pt}")
        if in_list and not is_item:
            lines.append(r"\end{itemize}")
        in_list = is_item
        content = line[2:] if is_item else line
        parts = re.split(r"(`[^`]+`)", content)
        rendered = []
        for part in parts:
            if part.startswith("`") and part.endswith("`"):
                literal = tex(part[1:-1]).replace(r"\_", r"\_\allowbreak{}").replace(".", r".\allowbreak{}")
                rendered.append(r"\texttt{" + literal + "}")
            else:
                rendered.append(tex(part))
        lines.append((r"\item " if is_item else "") + "".join(rendered))
    if in_list:
        lines.append(r"\end{itemize}")
    return "\n".join(lines) + "\n"


def skill_source_tex(markdown):
    """Typeset the complete literal Markdown, including fences, pipes and YAML."""
    lines = [
        r"\begingroup\small\ttfamily\raggedright",
        r"\setlength{\parindent}{0pt}\setlength{\parskip}{0pt}",
        r"\hyphenpenalty=10000\exhyphenpenalty=10000",
    ]
    in_code = False
    for line in markdown.expandtabs(4).splitlines():
        if not line:
            lines.append(r"\vspace{.4\baselineskip}")
            continue
        fence = line.startswith("```")
        heading = not in_code and line.startswith(("# ", "## "))
        # Force literal ASCII glyphs for punctuation which TeX can reinterpret.
        # Keep break points at the separators in long paths and variable names.
        chars = []
        for char in line:
            if char == " ":
                chars.append(r"\ ")
            elif char in '"\'`-#%&_{}\\$~^|<>':
                chars.append(r'\char"' + format(ord(char), '04X') + '{}')
            else:
                chars.append(char)
            if char in "/_.=":
                chars.append(r"\penalty150\relax ")
        style = r"\bfseries" if heading else ""
        if fence:
            style = r"\color{black!62}"
        lines.append(r"{\hangindent=1.2em\hangafter=1 " + style + " " + "".join(chars) + r"\par}")
        if heading or (fence and not in_code):
            lines.append(r"\nopagebreak[4]")
        if fence:
            in_code = not in_code
    lines.append(r"\endgroup")
    return "\n".join(lines) + "\n"


def luna_course_tables(summary):
    group_ids = ("with_skill", "without_skill_checklist")
    groups = {group["id"]: group for group in summary["groups"]}
    if set(groups) != set(group_ids) or len(summary["runs"]) != 20:
        raise ValueError("Expected the two course comparison groups with ten runs each.")
    for group_id in group_ids:
        if sum(run["group"] == group_id for run in summary["runs"]) != 10:
            raise ValueError(f"Expected ten runs for {group_id}")

    labels = [tex(groups[group_id]["label"]) for group_id in group_ids]
    header = r"\toprule 课程核查内容 & 题型 & " + " & ".join(labels) + r" \\\midrule"
    lines = [
        r"{\small\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{0.88}",
        r"\begin{longtable}{@{}p{64mm}p{20mm}rr@{}}",
        r"\caption{两组按课程要求逐项核查。每格为符合该项要求的场数 / 该项适用场数。}\label{tab:luna-course}\\",
        header + r"\endfirsthead",
        r"\multicolumn{4}{@{}l}{续表~\thetable\quad 两组按课程要求逐项核查}\\",
        header + r"\endhead",
        r"\bottomrule\endlastfoot",
    ]
    for metric in summary["metrics"]:
        if metric["kind"] != "course_result":
            continue
        counts = [metric["by_group"][group_id] for group_id in group_ids]
        label = tex(metric["label"]).replace("log₂FC", r"\fc{}")
        row = [label, "、".join(map(tex, metric["cases"]))]
        row.extend(f"{count['met']}/{count['total']}" for count in counts)
        lines.append(" & ".join(row) + r" \\")
    lines.append(r"\end{longtable}}")

    delivery = next(metric for metric in summary["metrics"] if metric["id"] == "quartet")
    counts = [delivery["by_group"][group_id] for group_id in group_ids]
    abstract = (
        "skill消融中，有skill与无skill（附交付清单）交齐四份文件的场次分别为 "
        + " 和 ".join(f"{count['met']}/{count['total']}" for count in counts)
        + "。列候选研究时，后者有一场漏报微阵列研究。"
    )
    observed = summary["status_counts"]
    states = []
    for key in group_ids:
        values = []
        for status in ("partial", "success"):
            n = observed[key]["A"].get(status, 0)
            if n:
                values.append(f"{n} 场 " + r"\code{" + tex(status) + "}")
        states.append("、".join(values))
    status_text = (
        r"在 A 题的 \path{result.json} 中，有skill组记录为 "
        + states[0] + "，无skill（附交付清单）组记录为 " + states[1] + "。"
    )
    usage = summary["usage"]
    paired = usage["pair_counts"]
    n_pairs = len(usage["pairs"])
    abstract += (
        f"按同题同次配对，有skill组的总 token 用量在 {paired['total_tokens']['with_skill']}/{n_pairs} 对中更低。"
    )
    return {"luna_course_abstract.tex": abstract, "luna_course_results.tex": "\n".join(lines),
            "luna_course_status.tex": status_text,
            "luna_course_usage.tex": luna_usage_table(usage, group_ids, labels)}


def luna_usage_table(usage, group_ids, labels):
    groups = [usage["by_group"][key] for key in group_ids]
    lines = [
        r"\begin{table}[H]\centering\small",
        r"\caption{每组十场会话的资源用量。单场中位数取组内排序后中间两场的平均值。}\label{tab:luna-usage}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrr@{}}\toprule",
        r" & \multicolumn{2}{c}{" + labels[0] + r"} & \multicolumn{2}{c}{" + labels[1] + r"} \\",
        r"\cmidrule(lr){2-3}\cmidrule(l){4-5}",
        r"指标 & 十场合计 & 单场中位数 & 十场合计 & 单场中位数 \\\midrule",
    ]
    for key, label in (("total_tokens", "总 token"), ("input_tokens", "输入 token"),
                       ("cached_input_tokens", "其中缓存输入"), ("uncached_input_tokens", "其中未缓存输入"),
                       ("output_tokens", "输出 token"), ("duration_ms", "任务耗时（秒）")):
        row = [label]
        for group in groups:
            for statistic in ("totals", "medians"):
                value = group[statistic][key]
                if key == "duration_ms":
                    row.append(f"{value / 1000:,.4f}".rstrip("0").rstrip("."))
                else:
                    row.append(f"{value:,.1f}".removesuffix(".0"))
        lines.append(" & ".join(row) + r" \\")
    lines.extend([r"\bottomrule\end{tabular*}\end{table}", ""])
    skill, checklist = (group["totals"] for group in groups)
    token_reduction = 100 * (1 - skill["total_tokens"] / checklist["total_tokens"])
    time_reduction = 100 * (1 - skill["duration_ms"] / checklist["duration_ms"])
    extra_uncached = skill["uncached_input_tokens"] - checklist["uncached_input_tokens"]
    paired = usage["pair_counts"]
    n_pairs = len(usage["pairs"])
    lines.append(
        f"以无skill（附交付清单）组的十场合计为基准，有skill组的总 token 少 {token_reduction:.1f}\\%，"
        f"任务耗时少 {time_reduction:.1f}\\%。逐对比较，有skill组在 {paired['total_tokens']['with_skill']}/{n_pairs} "
        f"对中总 token 更少，在 {paired['duration_ms']['with_skill']}/{n_pairs} 对中用时更短。"
        f"总 token 差额主要来自缓存输入。有skill组的未缓存输入反而多 {extra_uncached:,} token。"
        "会话时长包含模型响应和工具执行，现有记录无法将时间差归因到某一步，也无法据此换算实际费用。"
    )
    return "\n".join(lines)


def p_fmt(value):
    if value in (None, "", "NA"):
        return "NA"
    v = float(value)
    if v == 0:
        return "0"
    if v < 1e-3:
        m, e = f"{v:.2e}".split("e")
        return f"${m}\\times10^{{{int(e)}}}$"
    return f"{v:.3f}"


def fc_fmt(value):
    if value in (None, "", "NA"):
        return "NA"
    v = float(value)
    return f"{v:+.1f}" if v else "0.0"


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write(name, text):
    (GEN / name).write_text(text, encoding="utf-8")


def macro_name(key):
    return "".join(ch for ch in key if ch.isalpha())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-compile", action="store_true")
    parser.add_argument("--keep-aux", action="store_true", help="保留 LaTeX 日志和辅助文件供版面核验")
    args = parser.parse_args()
    GEN.mkdir(parents=True, exist_ok=True)
    S = json.loads((OUT / "analysis/summary.json").read_text(encoding="utf-8"))
    repro_path = OUT / "verification/reproduction.json"
    R = json.loads(repro_path.read_text(encoding="utf-8")) if repro_path.is_file() else S.get("reproduction") or {}
    cands = read_tsv(OUT / "analysis/candidates.tsv")
    audit = read_tsv(OUT / "evaluation/audit.tsv")
    studies = {s["id"]: s for s in S["studies"]}
    st = S["study_stats"]

    # ---------- numbers.tex ----------
    n = {}
    for key, sid in (("Rna", RNA), ("Arr", ARR)):
        s, x = studies[sid], st[sid]
        n.update({f"n{key}Disease": s["disease_n"], f"n{key}Control": s["control_n"], f"n{key}Genes": f"{x['genes']:,}",
                  f"n{key}WithP": f"{x['with_effect_and_p']:,}", f"n{key}Sig": f"{x['significant']:,}",
                  f"n{key}SigUp": f"{x['significant_up']:,}", f"n{key}SigDown": f"{x['significant_down']:,}",
                  f"n{key}SigFC": f"{x['significant_abs_fc_ge_1']:,}", f"n{key}Zero": f"{x['zero_reported']:,}"})
    n["nRnaRuns"] = f"{studies[RNA]['disease_runs']}/{studies[RNA]['control_runs']}"
    n["nArrRaw"] = f"{studies[ARR]['raw_measurement_count']:,}"
    n["nArrExcluded"] = S["excluded_measurements"]["genes"]
    n["nTotalGenes"] = f"{st[RNA]['genes'] + st[ARR]['genes']:,}"
    C = S["candidates"]
    n.update(nRawInputs=C["raw_inputs"], nDistinctInputs=C["distinct_input_names"], nCandGenes=C["unique_genes"],
             nUnmapped=len(C["unmapped_inputs"]), nComparable=C["comparable"], nSame=C["same"],
             nOpposite=len(C["opposite"]), nReplicated=C["replicated"],
             nSameNotDual=C["categories"].get("同向·未双显著", 0), nNotComparable=C["categories"].get("不可比较", 0),
             pSame=f"{100 * C['same'] / C['comparable']:.1f}", pReplicated=f"{100 * C['replicated'] / C['comparable']:.1f}")
    T = S["transition"]
    n.update(nBaseSig=T["baseline_significant"], nTrSame=T["by_second_study"].get("同向·双显著", 0),
             nTrConflict=T["by_second_study"].get("反向·双显著", 0), nTrOppNS=T["by_second_study"].get("反向·未双显著", 0),
             nTrSameNS=T["by_second_study"].get("同向·未双显著", 0), nTrMissing=T["by_second_study"].get("第二研究无可用记录", 0),
             nBaseNS=T["baseline_not_significant"].get("not_significant", 0),
             nBaseMissing=T["baseline_not_significant"].get("missing_statistics", 0))
    B = S["background"]
    n.update(nShared=f"{B['shared_genes']:,}", nRnaOnly=f"{B['rna_only']:,}", nArrOnly=B["array_only"],
             nBgComparable=f"{B['main']['comparable']:,}", nBgSame=f"{B['main']['same']:,}", pBgSame=B["main"]["same_pct"],
             nBgDual=f"{B['main']['same_dual_significant']:,}", pBgDual=B["main"]["same_dual_significant_pct"],
             nBgOppDual=f"{B['main']['opposite_dual_significant']:,}",
             pBgOutsideSame=B["outside_candidates"]["same_pct"], pBgRnaSigSame=B["rna_significant_subset"]["same_pct"],
             nBgRnaSigComparable=f"{B['rna_significant_subset']['comparable']:,}",
             pCandDual=S["sensitivity"]["candidates"][0]["same_dual_significant_pct"])
    sc, sb = S["sensitivity"]["candidates"], S["sensitivity"]["background"]
    n.update(nCandDualStrict=sc[2]["same_dual_significant"], pCandDualStrict=sc[2]["same_dual_significant_pct"],
             pBgDualStrict=sb[2]["same_dual_significant_pct"], nCandDualFC=sc[4]["same_dual_significant"],
             pCandDualFC=sc[4]["same_dual_significant_pct"], pBgDualFC=sb[4]["same_dual_significant_pct"])
    ev = S["evaluation"]
    n.update(nAuditRows=ev["audit"]["checked_rows"], nAuditPass=ev["audit_pass"], nAuditBase=ev["audit"]["baseline_rows"],
             nAuditCons=ev["audit"]["consistency_rows"], nEdgeCases=len(S["edge_cases"]),
             reproPython=R.get("python", "—"), reproDate=(R.get("started_at") or "—")[:10])
    for p in PANELS:
        m = S["panels"][p]
        key = {"01_inflammation": "Inf", "02_skin_barrier": "Bar", "03_mapping_and_missing": "Map"}[p]
        n.update({f"n{key}Mapped": m["baseline_mapped_unique_genes"], f"n{key}BaseSig": m["baseline_significant_unique_genes"],
                  f"n{key}Two": m["replication_genes_with_two_directions"], f"n{key}Same": m["replication_concordant_unique_genes"],
                  f"n{key}Opp": m["replication_discordant_unique_genes"], f"n{key}Rep": m["replication_significant_unique_genes"]})
    lines = ["% generated by report/build_report.py — do not edit"]
    lines += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in n.items()]
    lines.append(r"\makeatletter")
    for g in cands:
        for field in ("rna_fc", "array_fc", "rna_p", "array_p", "rna_abs_fc_percentile", "array_probe", "gene_id"):
            value = g[field]
            shown = fc_fmt(value) if field.endswith("_fc") else p_fmt(value) if field.endswith("_p") else tex(value or "NA")
            lines.append(f"\\@namedef{{g@{g['symbol']}@{field.replace('_', '')}}}{{{shown}}}")
    lines += [r"\newcommand{\G}[2]{\@nameuse{g@#1@#2}}", r"\makeatother"]
    write("numbers.tex", "\n".join(lines) + "\n")

    # ---------- tables ----------
    rows = []
    for sid in (RNA, ARR):
        s = studies[sid]
        rows.append(s)
    t = [r"\begin{tabularx}{\linewidth}{@{}p{27mm}YY@{}}\toprule",
         r"项目 & 单研究参照 & 独立复核研究 \\\midrule",
         f"GEO / Atlas & {tex(rows[0]['independent_study_id'])} / {tex(rows[0]['dataset_id'])} & {tex(rows[1]['independent_study_id'])} / {tex(rows[1]['dataset_id'])} \\\\",
         f"比较 ID & \\texttt{{{tex(rows[0]['id'])}}} & \\texttt{{{tex(rows[1]['id'])}}} \\\\",
         f"技术平台 & bulk RNA-seq & 微阵列，{tex(rows[1]['platform'])} \\\\",
         f"疾病组 / 对照组 & {tex(rows[0]['test_group'])} / {tex(rows[0]['reference_group'])} & {tex(rows[1]['test_group'])} / {tex(rows[1]['reference_group'])} \\\\",
         f"样本量 & {rows[0]['disease_n']} / {rows[0]['control_n']}（GSM；测序记录 {rows[0]['disease_runs']} / {rows[0]['control_runs']}） & {rows[1]['disease_n']} / {rows[1]['control_n']}（每样本一张芯片） \\\\",
         f"结果表基因数 & {rows[0]['gene_count']:,} & {rows[1]['gene_count']:,}（另 {rows[1]['excluded_gene_count']} 个多测量歧义基因单列） \\\\",
         f"校正方法 & {tex(rows[0]['adjustment_method'])} & {tex(rows[1]['adjustment_method'])} \\\\",
         f"来源版本 & {tex(rows[0]['source_version'])} & {tex(rows[1]['source_version'])} \\\\",
         f"本地快照时间 & {tex(rows[0]['retrieved_at'][:19].replace('T', ' '))} UTC & {tex(rows[1]['retrieved_at'][:19].replace('T', ' '))} UTC \\\\",
         r"\bottomrule\end{tabularx}"]
    write("tab_studies.tex", "\n".join(t) + "\n")

    t = [r"\begin{tabular}{@{}lrr@{}}\toprule 指标 & RNA-seq（GSE54456） & 微阵列（GSE14905）\\\midrule"]
    for label, key in (("结果表基因（行）数", "genes"), ("同时有效应量与校正 P", "with_effect_and_p"),
                       ("校正 P < 0.05", "significant"), ("\\quad 其中上调", "significant_up"), ("\\quad 其中下调", "significant_down"),
                       ("校正 P < 0.05 且 $|\\log_2\\mathrm{FC}|\\ge1$", "significant_abs_fc_ge_1"), ("效应量报告为 0", "zero_reported")):
        t.append(f"{label} & {st[RNA][key]:,} & {st[ARR][key]:,} \\\\")
    t.append(r"\bottomrule\end{tabular}")
    write("tab_study_stats.tex", "\n".join(t) + "\n")

    t = [r"\begin{tabularx}{\linewidth}{@{}p{22mm}p{50mm}Y@{}}\toprule 查询组 & 输入（共 10 个） & 设计目的 \\\midrule"]
    purpose = {"01_inflammation": "IL-23/IL-17 炎症轴与典型炎症标志物；全部为符号输入，检验常规查询。",
               "02_skin_barrier": "表皮分化与屏障相关基因；通过 \\texttt{comparison\\_id} 显式指定比较，含结果表中缺失的基因。",
               "03_mapping_and_missing": "大小写/空格、带版本号的 Ensembl ID、重复输入、虚构 ID、缺少校正 P 值的记录。"}
    for p in PANELS:
        q = json.loads((ROOT / f".agents/skills/omics-validation/examples/{p}.json").read_text(encoding="utf-8"))
        t.append(f"{S['panels'][p]['name']} & \\small\\texttt{{{tex(', '.join(x.strip() if x.strip() == x else repr(x) for x in q['targets']))}}} & {purpose[p]} \\\\")
    t.append(r"\bottomrule\end{tabularx}")
    write("tab_panels_input.tex", "\n".join(t) + "\n")

    for p in PANELS:
        t = [r"\begin{tabular}{@{}rllrrllrc@{}}\toprule \# & 输入 & Ensembl ID & $\log_2$FC & 校正 P & 方向 & 状态 & 源行 & 核对 \\\midrule"]
        subset = [r for r in audit if r["case"] == p and r["method"] == "baseline"][:10]
        for i, r in enumerate(subset, 1):
            t.append(f"{i} & \\texttt{{{tex(r['input_target'].strip())}}} & \\footnotesize\\texttt{{{tex(r['gene_id'] or '—')}}} & {fc_fmt(r['log2fc'])} & {p_fmt(r['adjusted_p'])} & "
                     f"{DIRN.get(r['direction'], r['direction'])} & {STATUS.get(r['status'], r['status'])} & {tex(r['source_row'] or '—')} & {CHECKMARK if r['check'] == 'PASS' else '×'} \\\\")
        t.append(r"\bottomrule\end{tabular}")
        write(f"tab_audit_{p}.tex", "\n".join(t) + "\n")

    audit_header = r"\toprule 查询组 & 输入 & $\log_2$FC & 校正 P & 方向 & 状态 & 探针 / 源行 & 核对 \\\midrule"
    t = [
        r"\begin{longtable}{@{}llrrlllc@{}}",
        r"\caption{三组查询在 GSE14905（微阵列）中的输出与核对结果（RNA-seq 一侧见表~\ref{tab:audit1}--\ref{tab:audit3}）。}\label{tab:auditarr}\\",
        audit_header + r"\endfirsthead",
        r"\multicolumn{8}{@{}l}{续表~\thetable\quad GSE14905（微阵列）}\\",
        audit_header + r"\endhead",
    ]
    for p in PANELS:
        for r in [r for r in audit if r["case"] == p and r["method"] != "baseline" and r["comparison_id"] == ARR]:
            probe = next((c["array_probe"] for c in cands if c["gene_id"] == r["gene_id"]), "")
            t.append(f"{S['panels'][p]['name']} & \\texttt{{{tex(r['input_target'].strip())}}} & {fc_fmt(r['log2fc'])} & {p_fmt(r['adjusted_p'])} & "
                     f"{DIRN.get(r['direction'], r['direction'])} & {STATUS.get(r['status'], r['status'])} & \\footnotesize {tex(probe if probe not in ('', 'NA') else '—')} / {tex(r['source_row'] or '—')} & {CHECKMARK if r['check'] == 'PASS' else '×'} \\\\")
    t.append(r"\bottomrule\end{longtable}")
    write("tab_audit_array.tex", "\n".join(t) + "\n")

    t = [r"\begin{tabular}{@{}lrrrrrrrll@{}}\toprule 查询组 & 输入 & 映射 & 单研究显著 & 可比 & 同向 & 反向 & 重复显著 & 状态（单研究） & 状态（双研究）\\\midrule"]
    for p in PANELS:
        m = S["panels"][p]
        t.append(f"{m['name']} & {m['input_targets']} & {m['baseline_mapped_unique_genes']} & {m['baseline_significant_unique_genes']} & "
                 f"{m['replication_genes_with_two_directions']} & {m['replication_concordant_unique_genes']} & {m['replication_discordant_unique_genes']} & "
                 f"{m['replication_significant_unique_genes']} & \\texttt{{{m['baseline_status']}}} & \\texttt{{{m['replication_status']}}} \\\\")
    t.append(r"\bottomrule\end{tabular}")
    write("tab_panel_metrics.tex", "\n".join(t) + "\n")

    t = [r"\begin{tabularx}{\linewidth}{@{}lrY@{}}\toprule 加入第二研究后的分类 & 基因数 & 基因 \\\midrule"]
    for key in ("同向·双显著", "同向·未双显著", "反向·双显著", "反向·未双显著", "第二研究无可用记录"):
        if T["by_second_study"].get(key):
            t.append(f"{key} & {T['by_second_study'][key]} & {tex('、'.join(T['examples'][key]))} \\\\")
    t.append(f"\\midrule 合计（单研究显著） & {T['baseline_significant']} & \\\\ \\bottomrule\\end{{tabularx}}")
    write("tab_transition.tex", "\n".join(t) + "\n")

    t = [r"\begingroup\small\renewcommand{\arraystretch}{1.25}\setlength{\tabcolsep}{6pt}",
         r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}ccrrrrr@{}}\specialrule{.6pt}{0pt}{4pt}",
         r"\multicolumn{2}{c}{筛选条件} & \multicolumn{2}{c}{候选基因} & \multicolumn{2}{c}{全基因组背景} & 候选基因 \\",
         r"\cmidrule(lr){1-2}\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(l){7-7}",
         r"$P_{\mathrm{adj}}<$ & $|\log_2\mathrm{FC}|\ge$ & 同向双显著 & 比例 (\%) & 同向双显著 & 比例 (\%) & 反向双显著 \\\midrule"]
    for a, b in zip(sc, sb):
        threshold = f"{a['min_abs_log2fc']:g}" if a['min_abs_log2fc'] else "—"
        t.append(" & ".join([f"{a['alpha']:g}", threshold, str(a['same_dual_significant']), str(a['same_dual_significant_pct']), f"{b['same_dual_significant']:,}", str(b['same_dual_significant_pct']), str(a['opposite_dual_significant'])]) + r" \\")
    t.append(r"\bottomrule\end{tabular*}\par\vspace{4pt}\raggedright\footnotesize 注：候选分母为 " + str(sc[0]['comparable']) + "，背景分母为 " + f"{sb[0]['comparable']:,}" + r"；均限于两项研究效应非零的基因。— 表示不另设最小绝对效应阈值。\par\endgroup")
    write("tab_sensitivity.tex", "\n".join(t) + "\n")

    title = {"01_course_example": "课程示例（演示病 / gingiva）", "02_tissue_not_covered": "疾病有数据、组织无数据",
             "03_multiple_candidates": "多个候选比较（studies）", "04_user_selected": "用户选定一项研究",
             "05_missing_genes": "别名、版本号、未知基因、缺 P", "06_ambiguous_probe": "微阵列多探针歧义",
             "07_disease_by_id": "用疾病标准 ID 查询", "08_invalid_input": "空靶点列表", "09_wrong_option": "baseline 误用 comparison\\_ids"}
    t = [r"\begin{longtable}{@{}p{4mm}p{23mm}p{14mm}p{19mm}p{77mm}@{}}\caption{边界用例的实际返回（\texttt{outputs/edge-cases/summary.json}）。}\label{tab:edge}\\\toprule \# & 用例 & 课程情形 & 状态 / 退出码 & Skill 返回的 summary \\\midrule\endhead"]
    for i, e in enumerate(S["edge_cases"], 1):
        t.append(f"{i} & {title[e['case']]} & \\footnotesize {tex(e['category'])} & \\texttt{{{e['status']}}} / {e['exit_code']} & \\footnotesize {tex(e['summary'])} \\\\")
    t.append(r"\bottomrule\end{longtable}")
    write("tab_edge_cases.tex", "\n".join(t) + "\n")

    codex_cases = (
        ("D", "候选研究检索", "列出 RNA-seq 和微阵列两项比较，供用户选择。"),
        ("C", "单研究查询", r"IL6 在皮损相对健康皮肤下调，\fc{} 为 $-1.3$。"),
        ("A", "跨研究复核", "两项研究共返回 8 条记录。IL17A 在两项研究中均显著上调，IL6 的显著方向相反。"),
        ("B", "无适用数据", "当前研究均使用皮肤样本，没有符合牙龈条件的比较。"),
    )
    t = [r"\begin{tabularx}{\linewidth}{@{}p{24mm}YY@{}}\toprule 查询任务 & 用户原话 & 核对结果 \\\midrule"]
    for case, task, finding in codex_cases:
        result = json.loads((OUT / "tissue-grounding" / case / "result.json").read_text(encoding="utf-8"))
        question = result["request_context"]["question"]
        t.append(f"{task} & {tex(question)} & {finding}" + r" \\")
    t.append(r"\bottomrule\end{tabularx}")
    write("tab_agent_runs.tex", "\n".join(t) + "\n")

    names = {"build_baseline_catalog": "离线重建 baseline 数据目录", "build_replication_catalog": "离线重建扩展数据目录",
             "skill_tests": "主 Skill 单元测试", "paired_evaluation": "三组配对评测 + 90 行源表核对",
             "edge_cases": "9 个边界用例", "visualization_example": "可视化 Skill 示例",
             "analysis_and_figures": "全基因组背景、敏感性与作图", "showcase": "生成展示页", "report": "生成报告"}
    t = [r"\begin{tabular}{@{}rllr@{}}\toprule \# & 步骤 & 说明 & 用时 (s) \\\midrule"]
    for i, s in enumerate(R.get("steps", []), 1):
        t.append(f"{i} & \\texttt{{{tex(s['step'])}}} & {names.get(s['step'], '')} & {s['seconds']:.2f} \\\\")
    t.append(r"\bottomrule\end{tabular}")
    write("tab_reproduction.tex", "\n".join(t) + "\n")

    order = ["同向·双显著", "同向·未双显著", "反向·双显著", "反向·未双显著", "不可比较"]
    t = [r"\begin{longtable}{@{}llrrlrrll@{}}\caption{成功映射的候选基因在两项研究中的证据。}\label{tab:cands}\\\toprule 基因 & 分类 & \multicolumn{3}{c}{RNA-seq} & \multicolumn{3}{c}{微阵列} & 探针 \\ \cmidrule(lr){3-5}\cmidrule(lr){6-8}"
         r" & & $\log_2$FC & 校正 P & 状态 & $\log_2$FC & 校正 P & 状态 & \\\midrule\endfirsthead"
         r"\multicolumn{9}{@{}l}{续表~\thetable\quad 候选基因证据}\\\toprule 基因 & 分类 & \multicolumn{3}{c}{RNA-seq} & \multicolumn{3}{c}{微阵列} & 探针 \\"
         r" & & $\log_2$FC & 校正 P & 状态 & $\log_2$FC & 校正 P & 状态 & \\\midrule\endhead"]
    for g in sorted(cands, key=lambda g: (order.index(g["category"]), g["symbol"])):
        t.append(f"{tex(g['symbol'])} & \\footnotesize {g['category']} & {fc_fmt(g['rna_fc'])} & {p_fmt(g['rna_p'])} & \\footnotesize {STATUS.get(g['rna_status'], '—')} & "
                 f"{fc_fmt(g['array_fc'])} & {p_fmt(g['array_p'])} & \\footnotesize {STATUS.get(g['array_status'], '—')} & \\footnotesize {tex(g['array_probe'] if g['array_probe'] != 'NA' else '—')} \\\\")
    t.append(r"\bottomrule\end{longtable}")
    write("tab_candidates.tex", "\n".join(t) + "\n")

    skill_md = (ROOT / ".agents/skills/omics-validation/SKILL.md").read_text(encoding="utf-8")
    write("skill_md.txt", skill_md)
    write("skill_full.tex", skill_source_tex(skill_md))
    for case in ("A", "B"):
        answer = (OUT / "tissue-grounding" / case / "answer.md").read_text(encoding="utf-8")
        body = answer.removeprefix(f"# {case} 答复\n").strip()
        write(f"answer_{case}.tex", answer_tex(body))

    comparison = json.loads((OUT / "luna-course-comparison/summary.json").read_text(encoding="utf-8"))
    for filename, fragment in luna_course_tables(comparison).items():
        for term in (comparison["title"], *(group["label"] for group in comparison["groups"])):
            fragment = fragment.replace(term, r"\ablationterm{" + tex(term) + "}")
        if filename == "luna_course_usage.tex":
            fragment = fragment.replace(r"\begin{table}[H]", r"\begin{table*}[t]").replace(r"\end{table}", r"\end{table*}")
        write(filename, fragment + "\n")

    generate_extensions(ROOT, GEN, tex)

    if args.no_compile:
        return 0
    xelatex = os.environ.get("XELATEX") or shutil.which("xelatex")
    if not xelatex or not (Path(xelatex).is_file() or shutil.which(xelatex)):
        print("未找到 XeLaTeX。请将已有安装加入 PATH，或设置 XELATEX 为其可执行文件路径；构建不会自动下载依赖。")
        return 1
    help_text = subprocess.run([xelatex, "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    flags = ["-disable-installer"] if "-disable-installer" in help_text else []
    overview = subprocess.run([xelatex, *flags, "-interaction=nonstopmode", "-halt-on-error", "integrated-main.tex"], cwd=HERE / "figures", capture_output=True, encoding="utf-8", errors="replace")
    if overview.returncode:
        print(overview.stdout[-4000:])
        return 1
    previous_references = None
    for _ in range(5):
        process = subprocess.run([xelatex, *flags, "-interaction=nonstopmode", "-halt-on-error", "report.tex"], cwd=HERE,
                                 capture_output=True, encoding="utf-8", errors="replace")
        if process.returncode:
            print(process.stdout[-4000:])
            return 1
        references = (HERE / "report.aux").read_bytes()
        if references == previous_references:
            break
        previous_references = references
    else:
        print("交叉引用尚未稳定，请检查排版日志。")
        return 1
    if not args.keep_aux:
        for extension in (".aux", ".log", ".out", ".toc", ".lof", ".lot"):
            (HERE / ("report" + extension)).unlink(missing_ok=True)
    print("report/report.pdf 已生成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
