"""Experiment 2: Cross-Generation Evaluation on PyCG v2's 696 Modern Micro-Benchmarks.

Evaluates all 34 categories (696 cases) of PyCG v2's modern micro-benchmark across:
  - PyCG v1 (Python 3.12 + non-invasive importlib preload shim, --noclass)
  - JARVIS-default (Python 3.12 + shim, no --precision)
  - JARVIS-FS (Python 3.12 + shim, --precision)  [unmeasured in PyCG v2's own comparison!]
  - PyCG v2.0.0 (2026 Rust binary, --cap 1000)

Reports both:
  - Finished-only metrics (matching PyCG v2's comparison methodology)
  - All-cases metrics (penalizing syntax errors / crashes as 0 predicted edges)
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

SNIPPETS_DIR = common.PYCG_V2_REPO / "evaluation" / "micro-benchmark" / "snippets"


def discover_cases() -> list[dict[str, Any]]:
    cases = []
    for cat_dir in sorted(p for p in SNIPPETS_DIR.iterdir() if p.is_dir()):
        for case_dir in sorted(p for p in cat_dir.iterdir() if p.is_dir()):
            main_py = case_dir / "main.py"
            gt_json = case_dir / "callgraph.json"
            if main_py.is_file() and gt_json.is_file():
                cases.append(
                    {
                        "id": f"{cat_dir.name}/{case_dir.name}",
                        "category": cat_dir.name,
                        "case_dir": case_dir,
                        "main_py": main_py,
                        "gt_json": gt_json,
                    }
                )
    return cases


def evaluate_one_case(case: dict[str, Any], py_version: str = "3.12") -> dict[str, Any]:
    case_dir: Path = case["case_dir"]
    main_py: Path = case["main_py"]
    truth_graph = json.loads(case["gt_json"].read_text(encoding="utf-8"))
    py_files = sorted(case_dir.rglob("*.py"))
    ast_errors: list[dict[str, str]] = []
    modules, classes, functions, owners = common.extract_ast_symbols(py_files, case_dir, parse_errors=ast_errors)
    pure_classes = classes - modules - functions
    pure_modules = modules - functions
    packages = tuple(sorted({common.module_name_of(f, case_dir).split(".")[0] for f in py_files}))

    truth_norm = common.graph_to_edges(
        truth_graph,
        normalize=True,
        class_owners=owners,
        drop_classes=pure_classes,
        drop_modules=pure_modules,
        truth_nodes=set(truth_graph.keys()),
    )

    tools = {
        "pycg_v1": ("pycg_v1", ["--noclass", "--nodecy"]),
        "jarvis_default": ("jarvis_default", []),
        "jarvis_fs": ("jarvis_fs", []),
        "pycg_v2": ("pycg_v2", []),
    }

    entry: dict[str, Any] = {
        "id": case["id"],
        "category": case["category"],
        "truth_edges": len(truth_norm),
        "ast_parse_errors": ast_errors,
        "tools": {},
    }

    for label, (kind, extra) in tools.items():
        rr = common.run_tool(
            kind,
            [main_py],
            case_dir,
            timeout=15.0,
            py_version=py_version,
            use_shim=(kind != "pycg_v2"),
            extra_args=extra,
        )
        if rr.status != "ok" or rr.graph is None:
            entry["tools"][label] = {
                "status": rr.status,
                "error": rr.error,
                "seconds": round(rr.seconds, 4),
            }
            continue
        norm_edges = common.graph_to_edges(
            rr.graph,
            normalize=True,
            class_owners=owners,
            drop_classes=pure_classes,
            drop_modules=pure_modules,
            truth_nodes=set(truth_graph.keys()),
        )
        split = common.split_inside_outside(norm_edges, truth_norm, packages)
        entry["tools"][label] = {
            "status": "ok",
            "seconds": round(rr.seconds, 4),
            "all": split["all"],
            "inside": split["inside"],
            "outside": split["outside"],
        }

    return entry


def aggregate(results: list[dict[str, Any]], tool_names: list[str]) -> dict[str, Any]:
    def init_bucket() -> dict[str, Any]:
        return {
            "cases": 0,
            "ok": 0,
            "syntax_error": 0,
            "runtime_error": 0,
            "timeout": 0,
            "complete": 0,
            "sound": 0,
            "exact": 0,
            "tp": 0,
            "fp": 0,
            "fn_finished": 0,
            "fn_all": 0,
            "truth_finished": 0,
            "truth_all": 0,
            "inside_tp": 0,
            "inside_fp": 0,
            "inside_fn": 0,
            "outside_tp": 0,
            "outside_fp": 0,
            "outside_fn": 0,
        }

    def finalize(b: dict[str, Any]) -> dict[str, Any]:
        tp, fp, fn_fin, fn_all = b["tp"], b["fp"], b["fn_finished"], b["fn_all"]
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r_fin = tp / (tp + fn_fin) if (tp + fn_fin) else 0.0
        r_all = tp / (tp + fn_all) if (tp + fn_all) else 0.0
        f1_fin = 2 * p * r_fin / (p + r_fin) if (p + r_fin) else 0.0
        f1_all = 2 * p * r_all / (p + r_all) if (p + r_all) else 0.0
        in_p = b["inside_tp"] / (b["inside_tp"] + b["inside_fp"]) if (b["inside_tp"] + b["inside_fp"]) else 0.0
        in_r = b["inside_tp"] / (b["inside_tp"] + b["inside_fn"]) if (b["inside_tp"] + b["inside_fn"]) else 0.0
        out_p = b["outside_tp"] / (b["outside_tp"] + b["outside_fp"]) if (b["outside_tp"] + b["outside_fp"]) else 0.0
        out_r = b["outside_tp"] / (b["outside_tp"] + b["outside_fn"]) if (b["outside_tp"] + b["outside_fn"]) else 0.0
        return {
            **b,
            "precision": round(p, 4),
            "recall_finished": round(r_fin, 4),
            "f1_finished": round(f1_fin, 4),
            "recall_all": round(r_all, 4),
            "f1_all": round(f1_all, 4),
            "inside_precision": round(in_p, 4),
            "inside_recall": round(in_r, 4),
            "outside_precision": round(out_p, 4),
            "outside_recall": round(out_r, 4),
        }

    out: dict[str, Any] = {}
    for t in tool_names:
        total = init_bucket()
        by_cat: dict[str, dict[str, Any]] = {}
        for r in results:
            cat = r["category"]
            cb = by_cat.setdefault(cat, init_bucket())
            te = r["truth_edges"]
            tr = r["tools"][t]
            st = tr["status"]
            for b in (total, cb):
                b["cases"] += 1
                b["truth_all"] += te
                if st == "ok":
                    b["ok"] += 1
                    m = tr["all"]
                    b["complete"] += int(m["complete"])
                    b["sound"] += int(m["sound"])
                    b["exact"] += int(m["exact"])
                    b["tp"] += m["tp"]
                    b["fp"] += m["fp"]
                    b["fn_finished"] += m["fn"]
                    b["fn_all"] += m["fn"]
                    b["truth_finished"] += m["truth_edges"]
                    b["inside_tp"] += tr["inside"]["tp"]
                    b["inside_fp"] += tr["inside"]["fp"]
                    b["inside_fn"] += tr["inside"]["fn"]
                    b["outside_tp"] += tr["outside"]["tp"]
                    b["outside_fp"] += tr["outside"]["fp"]
                    b["outside_fn"] += tr["outside"]["fn"]
                else:
                    b["fn_all"] += te
                    if st == "syntax_error":
                        b["syntax_error"] += 1
                    elif st == "timeout":
                        b["timeout"] += 1
                    else:
                        b["runtime_error"] += 1
        out[t] = {
            "total": finalize(total),
            "by_category": {k: finalize(v) for k, v in sorted(by_cat.items())},
        }
    return out


def main() -> None:
    common.require_min_scorer_python((3, 12))
    meta = common.get_runtime_metadata(required_versions=["3.12"])
    common.preflight_check_tool("pycg_v1", py_version="3.12", use_shim=True, extra_args=["--noclass", "--nodecy"])
    common.preflight_check_tool("jarvis_default", py_version="3.12", use_shim=True)
    common.preflight_check_tool("jarvis_fs", py_version="3.12", use_shim=True)
    common.preflight_check_tool("pycg_v2")

    cases = discover_cases()
    print(f"[Exp2] Discovered {len(cases)} PyCG v2 modern micro-benchmark cases.")

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(evaluate_one_case, c, "3.12"): c["id"] for c in cases}
        for i, fut in enumerate(as_completed(futs), 1):
            results.append(fut.result())
            if i % 100 == 0 or i == len(cases):
                print(f"  Progress: {i}/{len(cases)}", flush=True)

    results.sort(key=lambda x: x["id"])
    tool_names = ["pycg_v1", "jarvis_default", "jarvis_fs", "pycg_v2"]
    summary = {
        "benchmark": "pycg_v2_micro_696",
        "num_cases": len(results),
        "python_version_legacy_tools": f"{meta['resolved_pythons']['3.12']['version']}+shim",
        "runtime_metadata": meta,
        "ast_parse_error_cases": [
            {"id": r["id"], "errors": r["ast_parse_errors"]} for r in results if r.get("ast_parse_errors")
        ],
        "summary": aggregate(results, tool_names),
        "cases": results,
    }

    common.RESULTS.mkdir(parents=True, exist_ok=True)
    out_file = common.RESULTS / "exp2_pycgv2_micro.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[Exp2] Saved results to {out_file}")

    print("\n=== Exp2 Summary (696 Modern Micro-Benchmark Cases) ===")
    hdr = f"{'Tool':15s} | {'OK':>4s} | {'Syn':>3s} | {'Err':>3s} | {'Exct':>4s} | {'Prec':>6s} | {'Rec(ok)':>7s} | {'F1(ok)':>6s} | {'Rec(all)':>8s} | {'InR':>6s} | {'OutR':>6s}"
    print(hdr)
    print("-" * len(hdr))
    for t in tool_names:
        b = summary["summary"][t]["total"]
        print(
            f"{t:15s} | {b['ok']:4d} | {b['syntax_error']:3d} | {b['runtime_error']:3d} | {b['exact']:4d} | "
            f"{b['precision']:6.4f} | {b['recall_finished']:7.4f} | {b['f1_finished']:6.4f} | "
            f"{b['recall_all']:8.4f} | {b['inside_recall']:6.4f} | {b['outside_recall']:6.4f}"
        )


if __name__ == "__main__":
    main()
