"""Experiment 1: Reproduction & Cross-Generation Evaluation on JARVIS's 138 Micro-Benchmarks.

Evaluates:
  - PyCG v1 (ICSE '21 Python engine, --noclass)
  - JARVIS-default (ICSE '23 without --precision)
  - JARVIS-FS (ICSE '23 with --precision)
  - PyCG v2.0.0 (2026 Rust engine, --cap 1000)

Also audits JARVIS's shipped pre-computed micro-benchmark outputs in
``reproducing_RQ2/micro_benchmark`` and flags dataset discrepancies (e.g., the
whitespace folder name ``new_direct calls`` vs ``new_direct_calls``).
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

DATASET_DIR = common.JARVIS_ROOT / "dataset" / "micro_benchmark"
GT_DIR = common.JARVIS_ROOT / "ground_truth" / "micro_benchmark"
SHIPPED_DIR = common.JARVIS_ROOT / "reproducing_RQ2" / "micro_benchmark"

CATEGORIES = [
    "arguments",
    "assignments",
    "builtins",
    "classes",
    "decorators",
    "dicts",
    "direct_calls",
    "exceptions",
    "functions",
    "generators",
    "imports",
    "kwargs",
    "lambdas",
    "lists",
    "mro",
    "returns",
    "context_managers",
    "new_arguments",
    "new_assignments",
    "new_control_flow",
    "new_direct_calls",
    "new_imports",
]

LEGACY_PYCG_CATS = set(CATEGORIES[:16])
JARVIS_NEW_CATS = set(CATEGORIES[16:])


def discover_cases() -> list[dict[str, Any]]:
    cases = []
    for cat in CATEGORIES:
        ds_cat_dir = DATASET_DIR / cat
        if not ds_cat_dir.is_dir() and cat == "new_direct_calls":
            ds_cat_dir = DATASET_DIR / "new_direct calls"
        gt_cat_dir = GT_DIR / cat
        if not ds_cat_dir.is_dir() or not gt_cat_dir.is_dir():
            raise FileNotFoundError(f"Missing category dir for {cat}: {ds_cat_dir} / {gt_cat_dir}")
        for case_dir in sorted(p for p in ds_cat_dir.iterdir() if p.is_dir()):
            main_py = case_dir / "main.py"
            gt_json = gt_cat_dir / case_dir.name / "callgraph.json"
            if not main_py.is_file() or not gt_json.is_file():
                continue
            cases.append(
                {
                    "id": f"{cat}/{case_dir.name}",
                    "category": cat,
                    "group": "legacy_pycg" if cat in LEGACY_PYCG_CATS else "jarvis_extension",
                    "case_dir": case_dir,
                    "main_py": main_py,
                    "gt_json": gt_json,
                    "shipped_pycg": SHIPPED_DIR / cat / case_dir.name / "pycg.json",
                    "shipped_jarvis": SHIPPED_DIR / cat / case_dir.name / "jarvis.json",
                }
            )
    return cases


def evaluate_one_case(case: dict[str, Any], py_version: str = "3.9") -> dict[str, Any]:
    case_dir: Path = case["case_dir"]
    main_py: Path = case["main_py"]
    truth_graph = json.loads(case["gt_json"].read_text(encoding="utf-8"))
    py_files = sorted(case_dir.rglob("*.py"))
    ast_errors: list[dict[str, str]] = []
    modules, classes, functions, owners = common.extract_ast_symbols(py_files, case_dir, parse_errors=ast_errors)
    pure_classes = classes - modules - functions
    pure_modules = modules - functions

    truth_raw = common.graph_to_edges(truth_graph, normalize=False)
    truth_norm = common.graph_to_edges(
        truth_graph,
        normalize=True,
        class_owners=owners,
        drop_classes=pure_classes,
        drop_modules=pure_modules,
        truth_nodes=set(),
    )

    tools = {
        "pycg_v1": ("pycg_v1", ["--noclass"], False),
        "pycg_v1_unpatched": ("pycg_v1", ["--noclass"], True),
        "jarvis_default": ("jarvis_default", [], False),
        "jarvis_fs": ("jarvis_fs", [], False),
        "jarvis_fs_unpatched": ("jarvis_fs", [], True),
        "pycg_v2": ("pycg_v2", [], False),
    }

    res_entry: dict[str, Any] = {
        "id": case["id"],
        "category": case["category"],
        "group": case["group"],
        "truth_edges_raw": len(truth_raw),
        "truth_edges_norm": len(truth_norm),
        "ast_parse_errors": ast_errors,
        "tools": {},
    }

    use_shim = py_version != "3.9"
    for label, (kind, extra, is_raw) in tools.items():
        rr = common.run_tool(
            kind,
            [main_py],
            case_dir,
            timeout=20.0,
            py_version=py_version,
            use_shim=use_shim,
            raw_upstream=is_raw,
            extra_args=extra,
        )
        if rr.status != "ok" or rr.graph is None:
            res_entry["tools"][label] = {
                "status": rr.status,
                "error": rr.error,
                "seconds": round(rr.seconds, 4),
            }
            continue
        raw_edges = common.graph_to_edges(rr.graph, normalize=False)
        norm_edges = common.graph_to_edges(
            rr.graph,
            normalize=True,
            class_owners=owners,
            drop_classes=pure_classes,
            drop_modules=pure_modules,
            truth_nodes=set(),
        )
        raw_m = common.compute_metrics(raw_edges, truth_raw)
        norm_m = common.compute_metrics(norm_edges, truth_norm)
        res_entry["tools"][label] = {
            "status": "ok",
            "seconds": round(rr.seconds, 4),
            "peak_rss_mib": round(rr.peak_rss_mib, 2),
            "raw_edge_sha256": common.edge_set_sha256(raw_edges),
            "norm_edge_sha256": common.edge_set_sha256(norm_edges),
            "raw": raw_m,
            "norm": norm_m,
            "norm_fp_edges": [list(e) for e in sorted(norm_edges - truth_norm)],
            "norm_fn_edges": [list(e) for e in sorted(truth_norm - norm_edges)],
        }

    # Also score JARVIS's shipped precomputed outputs for audit comparison
    for ship_label, ship_path in (("shipped_pycg", case["shipped_pycg"]), ("shipped_jarvis", case["shipped_jarvis"])):
        if ship_path.is_file():
            sg = json.loads(ship_path.read_text(encoding="utf-8"))
            raw_edges = common.graph_to_edges(sg, normalize=False)
            norm_edges = common.graph_to_edges(
                sg,
                normalize=True,
                class_owners=owners,
                drop_classes=pure_classes,
                drop_modules=pure_modules,
                truth_nodes=set(),
            )
            res_entry["tools"][ship_label] = {
                "status": "ok",
                "raw_edge_sha256": common.edge_set_sha256(raw_edges),
                "norm_edge_sha256": common.edge_set_sha256(norm_edges),
                "raw": common.compute_metrics(raw_edges, truth_raw),
                "norm": common.compute_metrics(norm_edges, truth_norm),
            }

    return res_entry


def aggregate(results: list[dict[str, Any]], tool_names: list[str], mode: str = "norm") -> dict[str, Any]:
    def init_bucket() -> dict[str, int]:
        return {"cases": 0, "ok": 0, "complete": 0, "sound": 0, "exact": 0, "tp": 0, "fp": 0, "fn": 0, "truth": 0}

    def finalize(b: dict[str, int]) -> dict[str, Any]:
        tp, fp, fn = b["tp"], b["fp"], b["fn"]
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * p * r / (p + r) if (p + r) else 0.0
        return {**b, "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}

    by_tool: dict[str, Any] = {}
    for t in tool_names:
        total = init_bucket()
        by_group = {"legacy_pycg": init_bucket(), "jarvis_extension": init_bucket()}
        by_cat: dict[str, dict[str, int]] = {}
        for r in results:
            cat = r["category"]
            grp = r["group"]
            cb = by_cat.setdefault(cat, init_bucket())
            for b in (total, by_group[grp], cb):
                b["cases"] += 1
            tr = r["tools"].get(t)
            if not tr or tr.get("status") != "ok":
                continue
            m = tr[mode]
            for b in (total, by_group[grp], cb):
                b["ok"] += 1
                b["complete"] += int(m["complete"])
                b["sound"] += int(m["sound"])
                b["exact"] += int(m["exact"])
                b["tp"] += m["tp"]
                b["fp"] += m["fp"]
                b["fn"] += m["fn"]
                b["truth"] += m["truth_edges"]
        by_tool[t] = {
            "total": finalize(total),
            "by_group": {k: finalize(v) for k, v in by_group.items()},
            "by_category": {k: finalize(v) for k, v in sorted(by_cat.items())},
        }
    return by_tool


def main() -> None:
    meta = common.get_runtime_metadata(required_versions=["3.9"])
    common.preflight_check_tool("pycg_v1", py_version="3.9", extra_args=["--noclass"])
    common.preflight_check_tool("jarvis_fs", py_version="3.9")
    common.preflight_check_tool("pycg_v2")

    cases = discover_cases()
    print(f"[Exp1] Discovered {len(cases)} JARVIS micro-benchmark cases across {len(CATEGORIES)} categories.")

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(evaluate_one_case, c, "3.9"): c["id"] for c in cases}
        for i, fut in enumerate(as_completed(futs), 1):
            results.append(fut.result())
            if i % 30 == 0 or i == len(cases):
                print(f"  Progress: {i}/{len(cases)}")

    results.sort(key=lambda x: x["id"])
    tool_names = [
        "pycg_v1",
        "pycg_v1_unpatched",
        "jarvis_default",
        "jarvis_fs",
        "jarvis_fs_unpatched",
        "pycg_v2",
        "shipped_pycg",
        "shipped_jarvis",
    ]
    summary = {
        "benchmark": "jarvis_micro_138",
        "num_cases": len(results),
        "python_version_legacy_tools": meta["resolved_pythons"]["3.9"]["version"],
        "runtime_metadata": meta,
        "ast_parse_error_cases": [r["id"] for r in results if r.get("ast_parse_errors")],
        "summary_raw": aggregate(results, tool_names, mode="raw"),
        "summary_norm": aggregate(results, tool_names, mode="norm"),
        "cases": results,
    }

    common.RESULTS.mkdir(parents=True, exist_ok=True)
    out_file = common.RESULTS / "exp1_jarvis_micro.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[Exp1] Saved results to {out_file}")

    print("\n=== Exp1 Summary (Normalized Scoring, 138 JARVIS Micro Cases) ===")
    header = f"{'Tool':16s} | {'OK':>3s} | {'Comp':>4s} | {'Snd':>4s} | {'Exct':>4s} | {'TP':>3s} | {'FP':>3s} | {'FN':>3s} | {'Prec':>6s} | {'Rec':>6s} | {'F1':>6s}"
    print(header)
    print("-" * len(header))
    for t in tool_names:
        b = summary["summary_norm"][t]["total"]
        print(
            f"{t:16s} | {b['ok']:3d} | {b['complete']:4d} | {b['sound']:4d} | {b['exact']:4d} | "
            f"{b['tp']:3d} | {b['fp']:3d} | {b['fn']:3d} | {b['precision']:6.4f} | {b['recall']:6.4f} | {b['f1']:6.4f}"
        )

    print("\n=== Exp1 Summary (Raw Scoring, 138 JARVIS Micro Cases) ===")
    for t in tool_names:
        b = summary["summary_raw"][t]["total"]
        print(
            f"{t:16s} | {b['ok']:3d} | {b['complete']:4d} | {b['sound']:4d} | {b['exact']:4d} | "
            f"{b['tp']:3d} | {b['fp']:3d} | {b['fn']:3d} | {b['precision']:6.4f} | {b['recall']:6.4f} | {b['f1']:6.4f}"
        )

    print("\n=== Exp1 Breakdown by Group (Normalized): Legacy PyCG (112) vs JARVIS Extension (26) ===")
    for grp in ("legacy_pycg", "jarvis_extension"):
        print(f"-- {grp} --")
        for t in ["pycg_v1", "jarvis_default", "jarvis_fs", "pycg_v2"]:
            b = summary["summary_norm"][t]["by_group"][grp]
            print(
                f"  {t:15s}: Comp={b['complete']:3d}/{b['cases']} Snd={b['sound']:3d}/{b['cases']} "
                f"Exct={b['exact']:3d}/{b['cases']} P={b['precision']:.4f} R={b['recall']:.4f} F1={b['f1']:.4f} "
                f"(TP={b['tp']} FP={b['fp']} FN={b['fn']})"
            )


if __name__ == "__main__":
    main()
