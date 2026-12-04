"""Generate paper tables and a vector figure from the shared, verified evidence loader."""
from pathlib import Path
import sys


def generate(root, gen, escape):
    sys.path.insert(0, str(root / "tools"))
    from evidence_summary import load_extension
    evidence = load_extension(root)
    tasks = evidence["tasks"]
    by_id = {task["id"]: task for task in tasks}
    macros = [r"% Generated from verified archived evidence; do not edit.", r"\makeatletter"]

    def add(task, key, value):
        macros.append(r"\@namedef{ext@" + task + "@" + key + "}{" + escape(value) + "}")

    def delta(value):
        return f"{value:+.3f}" if value else "0.000"

    for task in tasks:
        key = task["id"]
        values = task["results"]["IL6"][0]["values"]
        add(key, "window", task["window"])
        add(key, "original_il6", f"{task['arms']['A']['il6_log2fc']:+.1f}" if task["arms"]["A"]["il6_log2fc"] is not None else "—")
        if task["mode"] == "severity":
            for field in ("mild_n", "severe_n"):
                add(key, field, values[field])
            for field in ("mild_mean", "severe_mean"):
                add(key, field, f"{values[field]:.3f}")
            add(key, "delta", delta(values["severe_minus_mild"]))
        else:
            weeks = sorted(values, key=lambda value: float(value.split('-')[0]))
            add(key, "pair_sequence", "、".join(str(values[week]["pairs"]) for week in weeks))
            add(key, "delta_sequence", "、".join(delta(values[week]["mean_change"]) for week in weeks))
            if len(weeks) == 1:
                add(key, "pairs", values[weeks[0]]["pairs"])
                add(key, "delta", delta(values[weeks[0]]["mean_change"]))
    macros += [r"\newcommand{\Ext}[2]{\@nameuse{ext@#1@#2}}", r"\makeatother"]
    (gen / "extension_numbers.tex").write_text("\n".join(macros) + "\n", encoding="utf-8")

    def write_table(name, columns, header, rows):
        lines = [r"\begin{tabularx}{\linewidth}{@{}" + columns + r"@{}}\toprule", header + r"\\\midrule"]
        lines += [" & ".join(row) + r" \\" for row in rows]
        lines += [r"\bottomrule\end{tabularx}"]
        (gen / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    rows = []
    for task in tasks[:4]:
        record = next(iter(task["results"]["IL6"][0]["values"].values()))
        rows.append([escape(task["disease"] + "·" + task["tissue"]), escape(task["study"]), escape(task["window"]), str(record["pairs"]), delta(record["mean_change"])])
    write_table("tab_extension_followup.tex", "Ylrrr", "疾病与部位 & 研究 & 随访周数 & 配对人数 & 平均差", rows)

    values = by_id["ps_followup"]["results"]["IL6"][0]["values"]
    rows = [[week, str(values[week]["pairs"]), delta(values[week]["mean_change"])] for week in ("1", "2", "4", "12")]
    write_table("tab_ps_followup.tex", "Yrr", "随访周数 & 配对人数 & 平均差", rows)

    rows = []
    for task in tasks:
        if task["id"] == "ps_severity":
            label, outcome = "银屑病轻重比较", "轻重分组均值差"
        elif task["id"] == "ps_followup":
            label, outcome = "银屑病治疗随访", "四次访视配对均值差"
        else:
            label, outcome = task["disease"] + "·" + task["tissue"], "治疗前后配对均值差"
        row = [escape(label), escape(task["study"])]
        for arm in ("A", "B"):
            record = task["arms"][arm]
            row.append(r"\texttt{" + escape(record["status"]) + "} / " + str(record["rows"]))
        row.append(escape(outcome))
        rows.append(row)
    write_table("tab_original_baseline.tex", "p{32mm}lp{23mm}p{23mm}Y", "任务 & B 与新版研究 & A 状态 / 行数 & B 状态 / 行数 & 新版返回", rows)

    build_figure(root, by_id)
    from build_overview import build_overview
    build_overview(root, by_id)


def build_figure(root, tasks):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    from matplotlib.ticker import MaxNLocator
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 9, "pdf.fonttype": 42})
    ink, purple, teal = "#322D43", "#7F659C", "#45857D"
    fig = plt.figure(figsize=(7.2, 4.6), facecolor="white")
    grid = fig.add_gridspec(2, 3, width_ratios=(1.65, 1, 1), wspace=.42, hspace=1.0)
    ax = fig.add_subplot(grid[:, 0])
    values = tasks["ps_followup"]["results"]["IL6"][0]["values"]
    weeks = [1, 2, 4, 12]
    ys = [values[str(week)]["mean_change"] for week in weeks]
    ax.set_facecolor("#F6F0FA")
    ax.axhline(0, color="#B7ABC4", lw=.8, ls="--")
    ax.plot(weeks, ys, color=purple, marker="o", lw=1.8, ms=5)
    for x, y in zip(weeks, ys):
        offset = (12, -16) if x == 1 else (5, 8) if x == 2 else (0, -16) if x == 4 else (-4, 8)
        ax.annotate(f"{y:+.3f}", (x, y), xytext=offset, textcoords="offset points", fontsize=9, color=ink, ha="right" if x == 12 else "center")
    ax.set_xticks(weeks)
    ax.set_xlim(.4, 13)
    ax.set_ylim(-.115, .01)
    ax.set_title("A  银屑病·皮损\nGSE11903 / 依那西普", loc="left", color=ink, fontsize=10, pad=14)
    ax.set_xlabel("治疗后周数", color=ink)
    ax.set_ylabel("IL6 平均配对差（发布表达单位）", color=ink)
    for index, key in enumerate(("ra", "cd_colon", "cd_ileum", "uc")):
        task = tasks[key]
        record = next(iter(task["results"]["IL6"][0]["values"].values()))
        y = record["mean_change"]
        sub = fig.add_subplot(grid[index//2, index%2+1])
        sub.set_facecolor(("#EDF6F1", "#FFF4E4", "#FCEEF1", "#EEF4FB")[index])
        sub.axvline(0, color="#B8BBC3", lw=.8)
        sub.barh([0], [y], height=.34, color=("#B7D8CC", "#F0CC99", "#EABBCB", "#B9D4EB")[index])
        lim = abs(y) * 1.55
        sub.set_xlim((-lim, lim*.15) if y < 0 else (-lim*.15, lim))
        sub.set_ylim(-.65, .65)
        sub.text(.5, .07, f"{y:+.3f}  ·  n={record['pairs']}", transform=sub.transAxes, ha="center", fontsize=9, color=ink)
        sub.set_yticks([])
        sub.xaxis.set_major_locator(MaxNLocator(3))
        sub.set_title(f"{'BCDE'[index]}  {task['disease']}\n{task['tissue']} · {task['window']} 周\n{task['study']}", loc="left", fontsize=9, color=ink, pad=7)
        sub.tick_params(labelsize=8.5, colors=ink)
    for sub in fig.axes:
        sub.spines[['top','right']].set_visible(False)
        sub.spines[['left','bottom']].set_color('#D5CEDD')
        sub.tick_params(colors=ink)
    fig.subplots_adjust(left=.105, right=.985, top=.79, bottom=.14)
    output = root / "report/figures"
    output.mkdir(exist_ok=True)
    fig.savefig(output / "treatment-followup.pdf", bbox_inches="tight", metadata={"Title": "IL6 treatment follow-up descriptive differences"})
    plt.close(fig)
