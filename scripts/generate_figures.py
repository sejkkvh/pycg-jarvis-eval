"""Generate publication-quality vector PDF figures from measured JSON results.

Reads:
  - results/exp1_jarvis_micro.json
  - results/exp2_pycgv2_micro.json
  - results/exp3_macro_and_scale.json
  - results/exp4_diagnostic_and_versions.json

Writes vector PDFs into paper/figures/:
  - fig1_micro_reversal.pdf
  - fig2_macro_perf_accuracy.pdf
  - fig3_scalability_curve.pdf
  - fig4_diagnostic_matrix.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
FIGURES = ROOT / "paper" / "figures"

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8.5,
        "axes.titlesize": 9.3,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.3,
        "xtick.labelsize": 7.6,
        "ytick.labelsize": 7.6,
        "legend.fontsize": 7.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    }
)

COLORS = {
    "pycg_v1": "#7F8C8D",
    "jarvis_default": "#E69F00",
    "jarvis_fs": "#D55E00",
    "pycg_v2": "#0072B2",
}
LABELS = {
    "pycg_v1": "PyCG v1",
    "jarvis_default": "JARVIS (def)",
    "jarvis_fs": "JARVIS-FS (--precision)",
    "pycg_v2": "PyCG v2.0",
}


def make_fig1_micro_reversal(exp1: dict, exp2: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.95), gridspec_kw={"width_ratios": [1.0, 1.22]})

    # --- Panel (a): F1 across 3 micro-benchmark suites ---
    suites = ["Legacy PyCG\n(112 cases)", "JARVIS Ext.\n(26 cases)", "Modern PyCG v2\n(696 cases)"]
    tools = ["pycg_v1", "jarvis_default", "jarvis_fs", "pycg_v2"]
    x = np.arange(len(suites))
    width = 0.195

    bar_handles = []
    for idx, t in enumerate(tools):
        vals = [
            exp1["summary_norm"][t]["by_group"]["legacy_pycg"]["f1"],
            exp1["summary_norm"][t]["by_group"]["jarvis_extension"]["f1"],
            exp2["summary"][t]["total"]["f1_finished"],
        ]
        offset = (idx - 1.5) * width
        bars = ax1.bar(
            x + offset,
            vals,
            width=width * 0.90,
            color=COLORS[t],
            label=LABELS[t],
            edgecolor="black",
            linewidth=0.45,
            zorder=3,
        )
        bar_handles.append(bars[0])
        for b, v in zip(bars, vals):
            ax1.text(
                b.get_x() + b.get_width() / 2,
                v + 0.015,
                f"{v:.2f}",
                ha="center",
                va="bottom",
                fontsize=5.8,
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels(suites, fontsize=7.4)
    ax1.set_ylabel("F1 Score (Normalized)")
    ax1.set_ylim(0.0, 1.12)
    ax1.set_title("(a) Benchmark-Era F1 Reversal")

    # --- Panel (b): Top-14 Category F1 Gaps on Modern 696 Micro-Benchmark ---
    cat_v2 = exp2["summary"]["pycg_v2"]["by_category"]
    cat_jfs = exp2["summary"]["jarvis_fs"]["by_category"]
    cat_v1 = exp2["summary"]["pycg_v1"]["by_category"]

    diffs = []
    for c in cat_v2:
        f_v2 = cat_v2[c]["f1_finished"]
        f_jf = cat_jfs[c]["f1_finished"]
        f_v1 = cat_v1[c]["f1_finished"]
        diffs.append((f_v2 - f_jf, c, f_v1, f_jf, f_v2, cat_v2[c]["cases"]))
    diffs.sort(key=lambda r: r[0], reverse=True)
    top = diffs[:14][::-1]

    y = np.arange(len(top))
    for i, (gap, c, f_v1, f_jf, f_v2, n) in enumerate(top):
        ax2.hlines(i, min(f_v1, f_jf), f_v2, color="#B0BEC5", linewidth=1.7, zorder=2)
        ax2.scatter(f_v1, i, color=COLORS["pycg_v1"], marker="s", s=22, zorder=3)
        ax2.scatter(f_jf, i, color=COLORS["jarvis_fs"], marker="o", s=26, zorder=4)
        ax2.scatter(f_v2, i, color=COLORS["pycg_v2"], marker="^", s=30, zorder=5)

    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{r[1]} ({r[5]})" for r in top], fontsize=6.9)
    ax2.set_xlabel("Category F1 Score (696 Modern Cases)")
    ax2.set_xlim(0.20, 1.05)
    ax2.set_title("(b) Largest Per-Category F1 Gaps (Modern Suite)")

    # Clean shared horizontal legend at bottom with zero overlap
    fig.legend(
        handles=[
            mpatches.Patch(facecolor=COLORS["pycg_v1"], edgecolor="black", lw=0.45, label="PyCG v1 (square)"),
            mpatches.Patch(facecolor=COLORS["jarvis_default"], edgecolor="black", lw=0.45, label="JARVIS def (panel a)"),
            mpatches.Patch(facecolor=COLORS["jarvis_fs"], edgecolor="black", lw=0.45, label="JARVIS-FS (circle)"),
            mpatches.Patch(facecolor=COLORS["pycg_v2"], edgecolor="black", lw=0.45, label="PyCG v2.0 (triangle)"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.52, -0.04),
        ncol=4,
        frameon=False,
        fontsize=7.3,
        handlelength=1.1,
        columnspacing=1.1,
    )

    fig.tight_layout(rect=[0, 0.05, 1, 1], w_pad=1.5)
    fig.savefig(FIGURES / "fig1_micro_reversal.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig2_macro_perf_accuracy(exp3: dict) -> None:
    macro = exp3["macro"]
    order = ["bpytop", "sqlparse", "furl", "sshtunnel", "rich-cli", "TextRank4ZH"]
    short_names = [
        f"{p}\n({macro[p]['loc']/1000:.1f}k)" if macro[p]["loc"] >= 1000 else f"{p}\n({macro[p]['loc']})"
        for p in order
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.75))
    x = np.arange(len(order))
    width = 0.19

    cfgs = [
        ("pycg_v1_eam", "pycg_v1", "PyCG v1 E.A.(m)"),
        ("jarvis_ea_default", "jarvis_default", "JARVIS E.A. (def)"),
        ("jarvis_ea_fs", "jarvis_fs", "JARVIS-FS E.A."),
        ("pycg_v2_cap1000", "pycg_v2", "PyCG v2.0 (cap=1000)"),
    ]
    handles = []
    for idx, (cfg_key, col_key, lbl) in enumerate(cfgs):
        vals = [macro[p]["runs"][cfg_key]["median_seconds"] for p in order]
        offset = (idx - 1.5) * width
        bars = ax1.bar(
            x + offset,
            vals,
            width=width * 0.90,
            color=COLORS[col_key],
            label=lbl,
            edgecolor="black",
            linewidth=0.45,
            zorder=3,
        )
        handles.append(bars[0])
        if cfg_key == "pycg_v2_cap1000":
            for b, v in zip(bars, vals):
                ax1.text(
                    b.get_x() + 0.015,
                    v + 0.045,
                    f"{v:.2f}s",
                    ha="left",
                    va="bottom",
                    fontsize=5.6,
                    color="#005587",
                    fontweight="bold",
                )

    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, fontsize=7.1)
    ax1.set_xlim(-0.52, len(order) - 0.30)
    ax1.set_ylabel("Median Wall-Clock Time (s)")
    ax1.set_ylim(0, 2.65)
    ax1.set_title("(a) Execution Time on 6 Real-World Projects")

    for idx, (cfg_key, col_key, lbl) in enumerate(cfgs):
        vals = [macro[p]["runs"][cfg_key]["callonly_norm"]["all"]["recall"] for p in order]
        offset = (idx - 1.5) * width
        bars = ax2.bar(
            x + offset,
            vals,
            width=width * 0.90,
            color=COLORS[col_key],
            edgecolor="black",
            linewidth=0.45,
            zorder=3,
        )
        if cfg_key == "pycg_v2_cap1000":
            for b, v in zip(bars, vals):
                ax2.text(
                    b.get_x() + b.get_width() / 2,
                    v + 0.015,
                    f"{v:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=6.0,
                    color="#005587",
                    fontweight="bold",
                )

    ax2.set_xticks(x)
    ax2.set_xticklabels(short_names, fontsize=7.1)
    ax2.set_ylabel("Call-Only Recall vs. EA Ground Truth")
    ax2.set_ylim(0.40, 1.07)
    ax2.set_title("(b) Normalized Call-Only Recall (6 Projects)")

    fig.legend(
        handles=handles,
        labels=[c[2] for c in cfgs],
        loc="lower center",
        bbox_to_anchor=(0.51, -0.04),
        ncol=4,
        frameon=False,
        fontsize=7.3,
        handlelength=1.1,
        columnspacing=1.2,
    )

    fig.tight_layout(rect=[0, 0.06, 1, 1], w_pad=1.4)
    fig.savefig(FIGURES / "fig2_macro_perf_accuracy.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig3_scalability_curve(exp3: dict) -> None:
    scale = exp3["synthetic_scale"]
    locs = [r["actual_loc"] / 1000.0 for r in scale]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.55))

    series = [
        ("pycg_v1_eam", "pycg_v1", "PyCG v1 E.A.(m)", "s", "-"),
        ("jarvis_default", "jarvis_default", "JARVIS (def)", "o", "--"),
        ("jarvis_fs", "jarvis_fs", "JARVIS-FS (--precision)", "D", "-."),
        ("pycg_v2", "pycg_v2", "PyCG v2.0", "^", "-"),
    ]

    handles = []
    for key, col_key, lbl, marker, ls in series:
        times = [r["tools"][key]["median_seconds"] for r in scale]
        mems = [r["tools"][key]["median_peak_rss_mib"] for r in scale]
        (h1,) = ax1.plot(locs, times, marker=marker, linestyle=ls, linewidth=1.7, markersize=5.0, color=COLORS[col_key], label=lbl, zorder=4)
        ax2.plot(locs, mems, marker=marker, linestyle=ls, linewidth=1.7, markersize=5.0, color=COLORS[col_key], zorder=4)
        handles.append(h1)

    v1_t8 = scale[-1]["tools"]["pycg_v1_eam"]["median_seconds"]
    v2_t8 = scale[-1]["tools"]["pycg_v2"]["median_seconds"]
    jf_t8 = scale[-1]["tools"]["jarvis_fs"]["median_seconds"]
    ax1.annotate(
        f"PyCG v1: {v1_t8:.1f}s",
        xy=(locs[-1], v1_t8),
        xytext=(3.65, 52.5),
        arrowprops=dict(arrowstyle="->", color="#555555", lw=0.8),
        fontsize=7.0,
        fontweight="bold",
        color="#444444",
    )
    ax1.annotate(
        f"PyCG v2: {v2_t8:.2f}s ({v1_t8/v2_t8:.0f}x vs. v1)",
        xy=(locs[-1], v2_t8),
        xytext=(4.55, 22.0),
        arrowprops=dict(arrowstyle="->", color=COLORS["pycg_v2"], lw=0.85, connectionstyle="arc3,rad=-0.16"),
        fontsize=6.8,
        fontweight="bold",
        color=COLORS["pycg_v2"],
    )
    ax1.annotate(
        f"JARVIS-FS: {jf_t8:.2f}s",
        xy=(locs[-1], jf_t8),
        xytext=(3.55, 11.2),
        arrowprops=dict(arrowstyle="->", color=COLORS["jarvis_fs"], lw=0.75, connectionstyle="arc3,rad=-0.06"),
        fontsize=6.7,
        color=COLORS["jarvis_fs"],
    )

    ax1.axvline(2.0, color="#888888", linestyle=":", linewidth=1.0)
    ax1.text(2.12, 34.0, "2k LOC\n(homepage)", fontsize=6.5, color="#666666")
    ax1.set_xlabel("Codebase Size (Thousands of LOC)")
    ax1.set_ylabel("Median Analysis Time (s)")
    ax1.set_ylim(-2, 62)
    ax1.set_title("(a) Wall-Clock Scaling (486–7,686 LOC)")

    v1_m8 = scale[-1]["tools"]["pycg_v1_eam"]["median_peak_rss_mib"]
    jf_m8 = scale[-1]["tools"]["jarvis_fs"]["median_peak_rss_mib"]
    v2_m8 = scale[-1]["tools"]["pycg_v2"]["median_peak_rss_mib"]
    ax2.annotate(
        f"PyCG v1: {v1_m8:.0f} MiB",
        xy=(locs[-1], v1_m8),
        xytext=(3.65, 292),
        arrowprops=dict(arrowstyle="->", color="#555555", lw=0.8),
        fontsize=7.0,
        fontweight="bold",
        color="#444444",
    )
    ax2.annotate(
        f"JARVIS-FS: {jf_m8:.0f} MiB",
        xy=(locs[-1], jf_m8),
        xytext=(5.10, 178),
        arrowprops=dict(arrowstyle="->", color=COLORS["jarvis_fs"], lw=0.75, connectionstyle="arc3,rad=-0.10"),
        fontsize=6.8,
        color=COLORS["jarvis_fs"],
    )
    ax2.annotate(
        f"PyCG v2: {v2_m8:.1f} MiB ({v1_m8/v2_m8:.1f}x vs. v1)",
        xy=(locs[-1], v2_m8),
        xytext=(3.35, 106),
        arrowprops=dict(arrowstyle="->", color=COLORS["pycg_v2"], lw=0.85, connectionstyle="arc3,rad=0.14"),
        fontsize=6.7,
        fontweight="bold",
        color=COLORS["pycg_v2"],
    )
    ax2.set_xlabel("Codebase Size (Thousands of LOC)")
    ax2.set_ylabel("Peak RSS Memory (MiB)")
    ax2.set_ylim(0, 340)
    ax2.set_title("(b) Peak Memory Scaling (486–7,686 LOC)")

    fig.legend(
        handles=handles,
        labels=[s[2] for s in series],
        loc="lower center",
        bbox_to_anchor=(0.51, -0.05),
        ncol=4,
        frameon=False,
        fontsize=7.3,
        handlelength=1.8,
        columnspacing=1.2,
    )

    fig.tight_layout(rect=[0, 0.06, 1, 1], w_pad=1.5)
    fig.savefig(FIGURES / "fig3_scalability_curve.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig4_diagnostic_matrix(exp4: dict) -> None:
    cases = exp4["cases"]
    cols = [
        ("pycg_v1_py312_shim", "PyCG v1\n(3.12+shim)"),
        ("jarvis_def_py312_shim", "JARVIS\n(default)"),
        ("jarvis_fs_py312_shim", "JARVIS-FS\n(--precision)"),
        ("pycg_v2", "PyCG v2.0\n(native)"),
    ]

    mat = np.zeros((len(cases), len(cols)), dtype=int)
    text_mat: list[list[str]] = []
    for i, r in enumerate(cases):
        row_txt = []
        for j, (ckey, _) in enumerate(cols):
            tr = r["tools"][ckey]
            if tr["status"] != "ok":
                mat[i, j] = 3
                row_txt.append("ERR")
            else:
                m = tr["inside"]
                if m["exact"]:
                    mat[i, j] = 0
                    row_txt.append("EXACT")
                elif m["fp"] > 0 and m["fn"] == 0:
                    mat[i, j] = 1
                    row_txt.append(f"FP({m['fp']})")
                elif m["fn"] > 0 and m["fp"] == 0:
                    mat[i, j] = 2
                    row_txt.append(f"FN({m['fn']})")
                else:
                    mat[i, j] = 3
                    row_txt.append(f"FP{m['fp']}/FN{m['fn']}")
        text_mat.append(row_txt)

    mat_t = mat.T
    fig, ax = plt.subplots(figsize=(7.1, 2.30))
    cmap = matplotlib.colors.ListedColormap(["#2A9D8F", "#F4C95D", "#E76F51", "#9B2226"])
    ax.imshow(mat_t, cmap=cmap, aspect="auto", vmin=0, vmax=3)

    for i in range(len(cols)):
        for j in range(len(cases)):
            val = mat_t[i, j]
            txt_color = "white" if val in (0, 2, 3) else "#222222"
            lbl = text_mat[j][i]
            short_lbl = "OK" if lbl == "EXACT" else lbl.replace("FP", "+").replace("FN", "-").replace("(", "").replace(")", "")
            ax.text(j, i, short_lbl, ha="center", va="center", fontsize=5.8, fontweight="bold", color=txt_color)

    ax.set_xticks(np.arange(-0.5, len(cases), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(cols), 1), minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=0.8)
    ax.grid(which="major", visible=False)
    for boundary in (3.5, 7.5, 11.5, 15.5, 19.5):
        ax.axvline(boundary, color="black", linewidth=1.4)

    dim_labels = [
        (1.5, "A. Local Flow"),
        (5.5, "B. Heap Flow"),
        (9.5, "C. Soundness"),
        (13.5, "D. Context/Alias"),
        (17.5, "E. Modern Py"),
        (21.5, "F. Implicit/Dyn"),
    ]
    for xpos, dtxt in dim_labels:
        ax.text(xpos, -0.72, dtxt, ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#222222")

    short_ids = [c["id"].split("_")[0] for c in cases]
    ax.set_xticks(np.arange(len(cases)))
    ax.set_xticklabels(short_ids, fontsize=7.0)
    ax.set_yticks(np.arange(len(cols)))
    ax.set_yticklabels([c[1] for c in cols], fontsize=7.4)
    ax.tick_params(which="minor", bottom=False, left=False)

    patches = [
        mpatches.Patch(color="#2A9D8F", label="Exact (OK)"),
        mpatches.Patch(color="#F4C95D", label="Over-approx (+FP, sound)"),
        mpatches.Patch(color="#E76F51", label="Unsound (-FN)"),
        mpatches.Patch(color="#9B2226", label="Misdirected (+FP/-FN)"),
    ]
    ax.legend(
        handles=patches,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=4,
        frameon=False,
        fontsize=7.3,
        handlelength=1.1,
    )

    fig.tight_layout()
    fig.savefig(FIGURES / "fig4_diagnostic_matrix.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    exp1 = json.loads((RESULTS / "exp1_jarvis_micro.json").read_text(encoding="utf-8"))
    exp2 = json.loads((RESULTS / "exp2_pycgv2_micro.json").read_text(encoding="utf-8"))
    exp3 = json.loads((RESULTS / "exp3_macro_and_scale.json").read_text(encoding="utf-8"))
    exp4 = json.loads((RESULTS / "exp4_diagnostic_and_versions.json").read_text(encoding="utf-8"))

    make_fig1_micro_reversal(exp1, exp2)
    make_fig2_macro_perf_accuracy(exp3)
    make_fig3_scalability_curve(exp3)
    make_fig4_diagnostic_matrix(exp4)
    print(f"[Figures] Successfully wrote 4 polished vector PDF figures to {FIGURES}")


if __name__ == "__main__":
    main()
