"""Verify numerical invariants across results/*.json and generate LaTeX table rows.

Reads:
  - results/exp1_jarvis_micro.json
  - results/exp2_pycgv2_micro.json
  - results/exp3_macro_and_scale.json
  - results/exp4_diagnostic_and_versions.json

Writes LaTeX row fragments into paper/tables/:
  - tab_micro_rows.tex    (Table 3: Tier 1 & Tier 2 micro-benchmark results)
  - tab_macro_rows.tex    (Table 4: 6 real-world macro-benchmark applications)
  - tab_versions_rows.tex (Table 5: Python 3.9 vs. 3.12 diagnostic runtime matrix)
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
TABLES = ROOT / "paper" / "tables"


def _fmt_int(n: int) -> str:
    return f"{n:,}"


def _assert_close(actual: float, expected: float, tol: float, label: str) -> None:
    if abs(actual - expected) > tol:
        raise AssertionError(f"Invariant mismatch for {label}: got {actual}, expected {expected}")


def verify_and_build_micro(exp1: dict[str, Any], exp2: dict[str, Any]) -> str:
    # Verify per-case re-aggregation of Exp1 (138 cases) and Exp2 (696 cases)
    assert exp1["num_cases"] == len(exp1["cases"]) == 138
    assert exp2["num_cases"] == len(exp2["cases"]) == 696

    for mode_key in ("summary_norm", "summary_raw"):
        for t in ("pycg_v1", "pycg_v1_unpatched", "jarvis_default", "jarvis_fs", "jarvis_fs_unpatched", "pycg_v2"):
            b = exp1[mode_key][t]["total"]
            assert b["ok"] == 138, f"Exp1 {mode_key} {t}: ok={b['ok']}"
            assert b["tp"] + b["fn"] == b["truth"] == 344, f"Exp1 {mode_key} {t}: tp+fn != 344"
            p = b["tp"] / (b["tp"] + b["fp"])
            r = b["tp"] / (b["tp"] + b["fn"])
            f1 = 2 * b["tp"] / (2 * b["tp"] + b["fp"] + b["fn"])
            _assert_close(b["precision"], p, 1e-4, f"Exp1 {mode_key} {t} precision")
            _assert_close(b["recall"], r, 1e-4, f"Exp1 {mode_key} {t} recall")
            _assert_close(b["f1"], f1, 1e-4, f"Exp1 {mode_key} {t} f1")

    for t in ("pycg_v1", "jarvis_default", "jarvis_fs", "pycg_v2"):
        b = exp2["summary"][t]["total"]
        # Re-sum directly from per-case records to guarantee summary consistency
        tp = fp = fn_fin = fn_all = ok = exact = truth_fin = truth_all = 0
        for c in exp2["cases"]:
            te = c["truth_edges"]
            truth_all += te
            tr = c["tools"][t]
            if tr["status"] == "ok":
                ok += 1
                m = tr["all"]
                tp += m["tp"]
                fp += m["fp"]
                fn_fin += m["fn"]
                fn_all += m["fn"]
                exact += int(m["exact"])
                truth_fin += m["truth_edges"]
            else:
                fn_all += te
        assert (ok, exact, tp, fp, fn_fin, fn_all, truth_fin, truth_all) == (
            b["ok"],
            b["exact"],
            b["tp"],
            b["fp"],
            b["fn_finished"],
            b["fn_all"],
            b["truth_finished"],
            b["truth_all"],
        ), f"Exp2 per-case sum mismatch for {t}"
        assert tp + fn_fin == truth_fin
        assert tp + fn_all == truth_all == 2142
        p = tp / (tp + fp)
        r_fin = tp / (tp + fn_fin)
        f1_fin = 2 * tp / (2 * tp + fp + fn_fin)
        f1_all = 2 * tp / (2 * tp + fp + fn_all)
        _assert_close(b["precision"], p, 1e-4, f"Exp2 {t} precision")
        _assert_close(b["recall_finished"], r_fin, 1e-4, f"Exp2 {t} recall_finished")
        _assert_close(b["f1_finished"], f1_fin, 1e-4, f"Exp2 {t} f1_finished")
        _assert_close(b["f1_all"], f1_all, 1e-4, f"Exp2 {t} f1_all")

    t1n = exp1["summary_norm"]
    t1r = exp1["summary_raw"]
    t2 = exp2["summary"]

    def row_t1(b: dict[str, Any], label: str, bold_exact: bool = False, bold_p: bool = False, bold_r: bool = False, bold_f1: bool = False) -> str:
        ex = f"\\textbf{{{b['exact']}}}" if bold_exact else str(b["exact"])
        pr = f"\\textbf{{{b['precision']:.4f}}}" if bold_p else f"{b['precision']:.4f}"
        rc = f"\\textbf{{{b['recall']:.4f}}}" if bold_r else f"{b['recall']:.4f}"
        f1 = f"\\textbf{{{b['f1']:.4f}}}" if bold_f1 else f"{b['f1']:.4f}"
        return f" & {label} & {b['ok']}/138 & {ex} & {b['tp']} & {b['fp']} & {b['fn']} & {pr} & {rc} & {f1} & --- & --- & --- \\\\"

    def row_t2(b: dict[str, Any], label: str, ok_suffix: str = "", bold_all: bool = False) -> str:
        def mb(s: str) -> str:
            return f"\\textbf{{{s}}}" if bold_all else s

        ok_str = f"{b['ok']}/696{ok_suffix}"
        p_s = f"{b['precision']:.4f}"
        r_s = f"{b['recall_finished']:.4f}"
        f1_ok_s = f"{b['f1_finished']:.4f}"
        f1_all_s = f"{b['f1_all']:.4f}"
        in_r_s = f"{b['inside_recall']:.4f}"
        out_r_s = f"{b['outside_recall']:.4f}"
        return (
            f" & {label} & {ok_str} & {mb(str(b['exact']))} & {mb(_fmt_int(b['tp']))} & "
            f"{mb(_fmt_int(b['fp']))} & {mb(_fmt_int(b['fn_finished']))} & "
            f"{mb(p_s)} & {mb(r_s)} & {mb(f1_ok_s)} & {mb(f1_all_s)} & "
            f"{mb(in_r_s)} & {mb(out_r_s)} \\\\"
        )

    lines = [
        "% Auto-generated by scripts/generate_tables.py from results/exp1_jarvis_micro.json & results/exp2_pycgv2_micro.json",
        r"\multirow{6}{*}{\shortstack[l]{Tier 1: \jarvis{}\\138 Legacy\\(Normalized)}}",
        row_t1(t1n["pycg_v1"]["total"], r"\pycgone{} (clean, \flag{noclass})"),
        row_t1(t1n["pycg_v1_unpatched"]["total"], r"\pycgone{} (unpatched Win.)"),
        row_t1(t1n["jarvis_default"]["total"], r"\jarvisdef{} (default)", bold_r=True),
        row_t1(t1n["jarvis_fs"]["total"], r"\jarvisfs{} (\flag{precision})", bold_exact=True, bold_p=True, bold_f1=True),
        row_t1(t1n["jarvis_fs_unpatched"]["total"], r"\jarvisfs{} (unpatched Win.)"),
        row_t1(t1n["pycg_v2"]["total"], r"\pycgtwo{} (\texttt{v2.0.0})"),
        r"\midrule",
        r"\multirow{3}{*}{\shortstack[l]{Tier 1 (Raw\\Unnormalized)}}",
        row_t1(t1r["jarvis_default"]["total"], r"\jarvisdef{} (raw)"),
        row_t1(t1r["jarvis_fs"]["total"], r"\jarvisfs{} (raw)"),
        row_t1(t1r["pycg_v2"]["total"], r"\pycgtwo{} (raw)"),
        r"\midrule",
        r"\multirow{4}{*}{\shortstack[l]{Tier 2: \pycgtwo{}\\696 Modern\\(34 Categories)}}",
        row_t2(t2["pycg_v1"]["total"], r"\pycgone{} (\flag{noclass} \flag{nodecy})"),
        row_t2(t2["jarvis_default"]["total"], r"\jarvisdef{} (3.12+shim)", ok_suffix=r"$^\dagger$"),
        row_t2(t2["jarvis_fs"]["total"], r"\jarvisfs{} (3.12+shim, \flag{precision})", ok_suffix=r"$^\dagger$"),
        row_t2(t2["pycg_v2"]["total"], r"\pycgtwo{} (\texttt{v2.0.0})", bold_all=True),
        r"\bottomrule",
        r"\multicolumn{13}{@{}l@{}}{\scriptsize $^\dagger$\jarvis{} catches \texttt{SyntaxError} in a bare \texttt{except:} and exits with code~0 emitting 0 edges on all 6 cases where \pycgone{} fails syntax parsing (690/696 parsed).} \\",
        r"\multicolumn{13}{@{}l@{}}{\scriptsize \textbf{F1(All)} scores all 696 cases (2,142 GT edges) treating failed runs as empty graphs (\pycgtwo{}'s 4 failed cases hold 10 GT edges, giving $\text{FN}_{\text{all}}=116$).}",
    ]
    return "\n".join(lines) + "\n"


def verify_and_build_macro(exp3: dict[str, Any]) -> str:
    macro = exp3["macro"]
    order = ["bpytop", "sqlparse", "furl", "sshtunnel", "rich-cli", "TextRank4ZH"]
    assert set(macro.keys()) == set(order), f"Expected 6 macro projects, got {list(macro.keys())}"

    lines = ["% Auto-generated by scripts/generate_tables.py from results/exp3_macro_and_scale.json"]
    tot_loc = tot_gt = 0
    v1_t, v1_m, v1_r = [], [], []
    jd_t, jd_p, jd_r = [], [], []
    jf_t, jf_p, jf_r = [], [], []
    v2_t, v2_m, v2_p, v2_r, v2_ir = [], [], [], [], []

    for pj in order:
        d = macro[pj]
        loc = d["loc"]
        gt = d["gt_ea_callonly_edges"]
        tot_loc += loc
        tot_gt += gt
        r_v1 = d["runs"]["pycg_v1_eam"]
        r_jd = d["runs"]["jarvis_ea_default"]
        r_jf = d["runs"]["jarvis_ea_fs"]
        r_v2 = d["runs"]["pycg_v2_cap1000"]

        v1_t.append(r_v1["median_seconds"])
        v1_m.append(r_v1["median_peak_rss_mib"])
        v1_r.append(r_v1["callonly_norm"]["all"]["recall"])
        jd_t.append(r_jd["median_seconds"])
        jd_p.append(r_jd["native_schema"]["precision"])
        jd_r.append(r_jd["callonly_norm"]["all"]["recall"])
        jf_t.append(r_jf["median_seconds"])
        jf_p.append(r_jf["native_schema"]["precision"])
        jf_r.append(r_jf["callonly_norm"]["all"]["recall"])
        v2_t.append(r_v2["median_seconds"])
        v2_m.append(r_v2["median_peak_rss_mib"])
        v2_p.append(r_v2["callonly_norm"]["all"]["precision"])
        v2_r.append(r_v2["callonly_norm"]["all"]["recall"])
        v2_ir.append(r_v2["callonly_norm"]["inside"]["recall"])

        jd_nat_p_str = f"\\emph{{{jd_p[-1]:.3f}}}" if pj == "rich-cli" else f"{jd_p[-1]:.3f}"
        lines.append(
            f"\\texttt{{{pj}}} & {_fmt_int(loc)} & {gt} & "
            f"{v1_t[-1]:.2f} & {v1_m[-1]:.1f} & {v1_r[-1]:.3f} & "
            f"{jd_t[-1]:.2f} & {jd_nat_p_str} & {jd_r[-1]:.3f} & "
            f"{jf_t[-1]:.2f} & {jf_p[-1]:.3f} & {jf_r[-1]:.3f} & "
            f"\\textbf{{{v2_t[-1]:.2f}}} & \\textbf{{{v2_m[-1]:.1f}}} & {v2_p[-1]:.3f} & "
            f"\\textbf{{{v2_r[-1]:.3f}}} ({v2_ir[-1]:.3f}) \\\\"
        )

    lines.append(r"\midrule")
    lines.append(
        f"\\textbf{{Sum / Mean}} & {tot_loc/1000:.1f}k & {_fmt_int(tot_gt)} & "
        f"{sum(v1_t):.2f} & {statistics.median(v1_m):.1f}$^*$ & {sum(v1_r)/6:.3f} & "
        f"{sum(jd_t):.2f} & {sum(jd_p)/6:.3f} & {sum(jd_r)/6:.3f} & "
        f"{sum(jf_t):.2f} & {sum(jf_p)/6:.3f} & {sum(jf_r)/6:.3f} & "
        f"\\textbf{{{sum(v2_t):.2f}}} & \\textbf{{{statistics.median(v2_m):.1f}}}$^*$ & {sum(v2_p)/6:.3f} & "
        f"\\textbf{{{sum(v2_r)/6:.3f}}} ({sum(v2_ir)/6:.3f}) \\\\"
    )
    lines.append(r"\bottomrule")
    lines.append(
        r"\multicolumn{16}{@{}l@{}}{\scriptsize Mem in MiB ($^*$median across 6 projects). \pycgone{} mean Nat-P is 0.970 (Co-P 0.967); \jarvisdef{} med Mem 31.9\,MiB; \jarvisfs{} med Mem 32.1\,MiB.}"
    )
    return "\n".join(lines) + "\n"


def verify_and_build_versions(exp4: dict[str, Any]) -> str:
    summary = exp4["summary"]
    assert len(exp4["cases"]) == 24
    rows_spec = [
        ("pycg_v1_py39", r"\pycgone{} (Py 3.9 raw)", False, False, False, False),
        ("pycg_v1_py312_raw", r"\pycgone{} (Py 3.12 raw)", True, False, False, False),
        ("pycg_v1_py312_shim", r"\pycgone{} (Py 3.12+shim)", False, False, False, False),
        ("jarvis_def_py39", r"\jarvisdef{} (Py 3.9 raw)", False, False, False, False),
        ("jarvis_def_py312_raw", r"\jarvisdef{} (Py 3.12 raw)", True, False, False, False),
        ("jarvis_def_py312_shim", r"\jarvisdef{} (Py 3.12+shim)", False, False, False, False),
        ("jarvis_fs_py312_shim", r"\jarvisfs{} (Py 3.12+shim)", False, False, True, False),
        ("pycg_v2", r"\pycgtwo{} (\texttt{v2.0.0}, native)", False, True, False, True),
    ]

    lines = ["% Auto-generated by scripts/generate_tables.py from results/exp4_diagnostic_and_versions.json"]
    for key, label, bold_crash, bold_ok_ex_snd, bold_p, bold_r in rows_spec:
        t = summary[key]["total"]
        assert t["ok"] + t["crash"] == 24, f"Exp4 {key}: ok+crash != 24"
        if t["ok"] > 0:
            p = t["tp"] / (t["tp"] + t["fp"]) if (t["tp"] + t["fp"]) else 0.0
            r = t["tp"] / (t["tp"] + t["fn"]) if (t["tp"] + t["fn"]) else 0.0
            _assert_close(t["precision_inside"], p, 1e-4, f"Exp4 {key} precision")
            _assert_close(t["recall_inside"], r, 1e-4, f"Exp4 {key} recall")

        ok_s = f"{t['ok']}$^\\dagger$" if key == "jarvis_def_py39" else str(t["ok"])
        cr_s = str(t["crash"])
        ex_s = str(t["exact_inside"])
        sn_s = str(t["sound_inside"])
        pr_s = f"{t['precision_inside']:.4f}"
        rc_s = f"{t['recall_inside']:.4f}"

        if bold_crash:
            ok_s = f"\\textbf{{{ok_s}}}"
            cr_s = f"\\textbf{{{cr_s}}}"
        if bold_ok_ex_snd:
            ok_s = f"\\textbf{{{ok_s}}}"
            cr_s = f"\\textbf{{{cr_s}}}"
            ex_s = f"\\textbf{{{ex_s}}}"
            sn_s = f"\\textbf{{{sn_s}}}"
        if bold_p:
            pr_s = f"\\textbf{{{pr_s}}}"
        if bold_r:
            rc_s = f"\\textbf{{{rc_s}}}"

        lines.append(f"{label} & {ok_s} & {cr_s} & {ex_s} & {sn_s} & {pr_s} & {rc_s} \\\\")

    lines.append(r"\bottomrule")
    lines.append(r"\multicolumn{7}{@{}l@{}}{\scriptsize $^\dagger$Silently catches \texttt{SyntaxError} on \code{E1_match_case} and emits empty JSON.}")
    return "\n".join(lines) + "\n"


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    exp1 = json.loads((RESULTS / "exp1_jarvis_micro.json").read_text(encoding="utf-8"))
    exp2 = json.loads((RESULTS / "exp2_pycgv2_micro.json").read_text(encoding="utf-8"))
    exp3 = json.loads((RESULTS / "exp3_macro_and_scale.json").read_text(encoding="utf-8"))
    exp4 = json.loads((RESULTS / "exp4_diagnostic_and_versions.json").read_text(encoding="utf-8"))

    (TABLES / "tab_micro_rows.tex").write_text(verify_and_build_micro(exp1, exp2), encoding="utf-8")
    (TABLES / "tab_macro_rows.tex").write_text(verify_and_build_macro(exp3), encoding="utf-8")
    (TABLES / "tab_versions_rows.tex").write_text(verify_and_build_versions(exp4), encoding="utf-8")
    print(f"[Tables] Verified all JSON invariants and wrote 3 LaTeX table fragments to {TABLES}")


if __name__ == "__main__":
    main()
