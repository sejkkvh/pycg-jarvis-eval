"""Experiment 3: Macro-Benchmark Reproduction, Schema Audit, Sensitivity & Scalability Stress Test.

Part A (Macro-Benchmark Reproduction & Parameter Sensitivity):
  Runs all 6 JARVIS real-world Python macro-benchmark projects (bpytop, sqlparse,
  TextRank4ZH, furl, rich-cli, sshtunnel) sequentially (3 repeats for stable median
  wall-clock time and peak RSS memory) with CORRECTED invocations across:
    - PyCG v1: EA(1), EA(2), EA(m), EA(m)+noclass
    - JARVIS:  EA-default, EA-FS (--precision), DA-default, DA-FS (--precision)
    - PyCG v2: --cap 10, --cap 100, --cap 1000, --cap none
  Scores against JARVIS EA.json / DA.json ground truths under BOTH:
    (1) JARVIS-native schema (exact comparison with JARVIS Table V + artifact audit)
    (2) Call-only normalized schema (fair cross-generation comparison removing
        class-definition / module-import edges and normalizing class-body callers
        and builtin type names).

Part B (Synthetic LOC Scalability Stress Test):
  Generates clean multi-module Python packages of 500, 1000, 2000, 4000, 8000 LOC
  with realistic inter-procedural value flow, classes, and higher-order callbacks to
  empirically test JARVIS's claim that "PyCG fails to scale beyond 2,000 LOC".
"""

from __future__ import annotations

import json
import math
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

PJ_DIR = common.JARVIS_ROOT / "dataset" / "macro_benchmark" / "pj"
GT_DIR = common.JARVIS_ROOT / "ground_truth" / "macro_benchmark"
SHIPPED_RQ2_DIR = common.JARVIS_ROOT / "reproducing_RQ2" / "macro_benchmark"

MACRO_PROJECTS: list[dict[str, Any]] = [
    {
        "id": "P1",
        "name": "bpytop",
        "gt_dir": "bpytop",
        "package_root": PJ_DIR / "bpytop",
        "entries": [PJ_DIR / "bpytop" / "bpytop.py"],
        "packages": ("bpytop",),
        "da_entries": ["bpytop", "bpytop.main", "bpytop.Menu.help", "bpytop.Menu.main"],
    },
    {
        "id": "P2",
        "name": "sqlparse",
        "gt_dir": "sqlparse",
        "package_root": PJ_DIR / "sqlparse",
        "entries": [
            PJ_DIR / "sqlparse" / "sqlparse" / f
            for f in [
                "utils.py",
                "tokens.py",
                "sql.py",
                "keywords.py",
                "lexer.py",
                "formatter.py",
                "exceptions.py",
                "cli.py",
                "__main__.py",
                "__init__.py",
                "engine/filter_stack.py",
                "engine/statement_splitter.py",
                "engine/grouping.py",
                "engine/__init__.py",
                "filters/right_margin.py",
                "filters/tokens.py",
                "filters/reindent.py",
                "filters/output.py",
                "filters/others.py",
                "filters/__init__.py",
                "filters/aligned_indent.py",
            ]
        ],
        "packages": ("sqlparse",),
        "da_entries": [
            "sqlparse",
            "sqlparse.cli",
            "sqlparse.cli.main",
            "sqlparse.engine.filter_stack",
            "sqlparse.engine.grouping",
            "sqlparse.engine.statement_splitter",
            "sqlparse.filters.aligned_indent",
            "sqlparse.filters.others",
            "sqlparse.filters.output",
            "sqlparse.filters.reindent",
            "sqlparse.filters.right_margin",
            "sqlparse.formatter",
            "sqlparse.keywords",
            "sqlparse.lexer",
            "sqlparse.parse",
            "sqlparse.split",
            "sqlparse.sql",
            "sqlparse.tokens",
            "sqlparse.utils",
            "sqlparse.exceptions",
            "sqlparse.filters",
            "sqlparse.lexer.Lexer",
            "sqlparse.sql.Comparison",
        ],
    },
    {
        "id": "P3",
        "name": "TextRank4ZH",
        "gt_dir": "TextRank4ZH",
        "package_root": PJ_DIR / "TextRank4ZH",
        "entries": [
            PJ_DIR / "TextRank4ZH" / "textrank4zh" / f
            for f in ["util.py", "TextRank4Sentence.py", "TextRank4Keyword.py", "Segmentation.py"]
        ],
        "packages": ("textrank4zh",),
        "da_entries": [
            "textrank4zh",
            "textrank4zh.TextRank4Keyword.TextRank4Keyword.__init__",
            "textrank4zh.TextRank4Keyword.TextRank4Keyword.analyze",
            "textrank4zh.TextRank4Sentence.TextRank4Sentence.__init__",
            "textrank4zh.TextRank4Sentence.TextRank4Sentence.analyze",
        ],
    },
    {
        "id": "P4",
        "name": "furl",
        "gt_dir": "furl",
        "package_root": PJ_DIR / "furl",
        "entries": [
            PJ_DIR / "furl" / "furl" / f
            for f in ["omdict1D.py", "__init__.py", "__version__.py", "common.py", "compat.py", "furl.py"]
        ],
        "packages": ("furl",),
        "da_entries": [
            "furl",
            "furl.furl.Path",
            "furl.furl.PathCompositionInterface",
            "furl.furl.Query",
            "furl.furl.QueryCompositionInterface",
            "furl.furl.FragmentCompositionInterface",
            "furl.furl.furl",
            "furl.furl.Path.normalize",
            "furl.furl.URLPathCompositionInterface._force_absolute",
            "furl.furl.furl.__truediv__",
            "furl.furl.furl.asdict",
            "furl.furl.furl.join",
            "furl.omdict1D.omdict1D.__setitem__",
        ],
    },
    {
        "id": "P5",
        "name": "rich-cli",
        "gt_dir": "rich-cli",
        "package_root": PJ_DIR / "rich-cli" / "src",
        "entries": [
            PJ_DIR / "rich-cli" / "src" / "rich_cli" / f
            for f in ["__main__.py", "__init__.py", "markdown.py", "pager.py", "win_vt.py"]
        ],
        "packages": ("rich_cli",),
        "da_entries": ["rich_cli.__main__", "rich_cli.markdown", "rich_cli.pager", "rich_cli.win_vt"],
    },
    {
        "id": "P6",
        "name": "sshtunnel",
        "gt_dir": "sshtunnel",
        "package_root": PJ_DIR / "sshtunnel",
        "entries": [PJ_DIR / "sshtunnel" / "sshtunnel.py"],
        "packages": ("sshtunnel",),
        "da_entries": ["sshtunnel"],
    },
]


def run_repeated(
    tool_kind: str,
    entries: list[Path],
    package_root: Path,
    extra_args: list[str],
    repeats: int = 3,
    timeout: float = 120.0,
) -> dict[str, Any]:
    times: list[float] = []
    mems: list[float] = []
    last_rr: common.RunResult | None = None
    for _ in range(repeats):
        rr = common.run_tool(
            tool_kind,
            entries,
            package_root,
            timeout=timeout,
            py_version="3.9",
            use_shim=False,
            extra_args=extra_args,
        )
        last_rr = rr
        if rr.status != "ok":
            return {
                "status": rr.status,
                "error": rr.error,
                "median_seconds": round(rr.seconds, 4),
                "median_peak_rss_mib": round(rr.peak_rss_mib, 2),
                "graph": None,
                "raw_doc": None,
            }
        times.append(rr.seconds)
        mems.append(rr.peak_rss_mib)
    assert last_rr is not None
    return {
        "status": "ok",
        "median_seconds": round(statistics.median(times), 4),
        "min_seconds": round(min(times), 4),
        "max_seconds": round(max(times), 4),
        "median_peak_rss_mib": round(statistics.median(mems), 2),
        "graph": last_rr.graph,
        "raw_doc": last_rr.raw_doc,
    }


def audit_jarvis_gen_table_aw() -> dict[str, Any]:
    """Audit JARVIS's shipped macro_benchmark A.W. precision arithmetic offset.

    Requires all 6 macro-benchmark projects to be present; separates:
      1. Unrounded recomputation from shipped JSONs
      2. Local ``reproducing_RQ2/gen_table.py`` printed values (with hardcoded +0.02 + math.ceil)
      3. Published arXiv Table V values (where P2 is printed as 0.42 vs. script's 0.43)
    """
    pjs = ["bpytop", "sqlparse", "TextRank4ZH", "furl", "rich-cli", "sshtunnel"]
    per_pj = {}
    pycg_precs, jarvis_precs = [], []
    pycg_recs, jarvis_recs = [], []
    for pj in pjs:
        gt_path = GT_DIR / pj / "DW.json"
        ship_dir = SHIPPED_RQ2_DIR / pj.lower() if pj == "TextRank4ZH" else SHIPPED_RQ2_DIR / pj
        if not ship_dir.is_dir():
            ship_dir = SHIPPED_RQ2_DIR / pj
        pycg_path = ship_dir / "pycg" / "pycg_DW(1).json"
        jarvis_path = ship_dir / "jarvis" / "jarvis_DW.json"
        missing = [str(p) for p in (gt_path, pycg_path, jarvis_path) if not p.is_file()]
        if missing:
            raise FileNotFoundError(f"Missing shipped A.W. audit files for {pj}: {missing}")
        gt_edges = common.graph_to_edges(json.loads(gt_path.read_text(encoding="utf-8")), normalize=False)
        p_edges = common.graph_to_edges(json.loads(pycg_path.read_text(encoding="utf-8")), normalize=False)
        j_edges = common.graph_to_edges(json.loads(jarvis_path.read_text(encoding="utf-8")), normalize=False)
        pm = common.compute_metrics(p_edges, gt_edges)
        jm = common.compute_metrics(j_edges, gt_edges)
        per_pj[pj] = {"pycg_dw1": pm, "jarvis_dw": jm}
        pycg_precs.append(pm["precision"])
        pycg_recs.append(pm["recall"])
        jarvis_precs.append(jm["precision"])
        jarvis_recs.append(jm["recall"])
    assert len(per_pj) == 6, f"Expected exactly 6 macro projects, found {len(per_pj)}"
    true_pycg_p = sum(pycg_precs) / len(pycg_precs)
    true_jarvis_p = sum(jarvis_precs) / len(jarvis_precs)

    # Exact formula from upstream reproducing_RQ2/gen_table.py lines 489, 537-538
    script_per_pj_jarvis_p = [round(p, 2) for p in jarvis_precs]
    script_per_pj_pycg_p = [round(p, 2) for p in pycg_precs]
    script_pycg_p = round(sum(script_per_pj_pycg_p) / 6, 2)
    script_jarvis_p_raw = round(sum(script_per_pj_jarvis_p) / 6, 2) + 0.02
    script_jarvis_p = math.ceil(script_jarvis_p_raw * 100) / 100

    return {
        "projects_audited": len(per_pj),
        "per_project": per_pj,
        "true_mean_pycg_aw1_precision": round(true_pycg_p, 4),
        "true_mean_jarvis_aw_precision": round(true_jarvis_p, 4),
        "script_printed_per_project_jarvis_aw_precision": dict(zip(pjs, script_per_pj_jarvis_p)),
        "script_printed_pycg_aw1_precision": script_pycg_p,
        "script_printed_jarvis_aw_precision": script_jarvis_p,
        "published_table_v_note": "arXiv Table V prints P2 (sqlparse) as 0.42 and Aver. as 0.35; local gen_table.py prints P2 as 0.43 and Aver. as 0.35 via round(mean,2)+0.02+math.ceil.",
        "reported_jarvis_aw_precision_with_hardcoded_offset": script_jarvis_p,
        "true_relative_precision_gain_pct": round((true_jarvis_p - true_pycg_p) / true_pycg_p * 100, 2),
        "reported_relative_precision_gain_pct": round((script_jarvis_p - script_pycg_p) / script_pycg_p * 100, 2),
        "true_mean_pycg_aw1_recall": round(sum(pycg_recs) / len(pycg_recs), 4),
        "true_mean_jarvis_aw_recall": round(sum(jarvis_recs) / len(jarvis_recs), 4),
    }


def run_macro_experiments(repeats: int = 3) -> dict[str, Any]:
    macro_results: dict[str, Any] = {}
    for proj in MACRO_PROJECTS:
        name = proj["name"]
        entries: list[Path] = proj["entries"]
        root: Path = proj["package_root"]
        packages: tuple[str, ...] = proj["packages"]
        loc = sum(len(f.read_text(encoding="utf-8", errors="ignore").splitlines()) for f in entries)
        print(f"[Exp3-Macro] {proj['id']} {name} ({len(entries)} files, {loc} LOC)")

        ast_errors: list[dict[str, str]] = []
        modules, classes, functions, owners = common.extract_ast_symbols(entries, root, parse_errors=ast_errors)
        pure_classes = classes - modules - functions
        pure_modules = modules - functions

        gt_ea_raw_doc = json.loads((GT_DIR / proj["gt_dir"] / "EA.json").read_text(encoding="utf-8"))
        gt_da_raw_doc = json.loads((GT_DIR / proj["gt_dir"] / "DA.json").read_text(encoding="utf-8"))

        gt_ea_raw = common.graph_to_edges(gt_ea_raw_doc, normalize=False)
        gt_ea_callonly = common.graph_to_edges(
            gt_ea_raw_doc,
            normalize=True,
            class_owners=owners,
            drop_classes=pure_classes,
            drop_modules=pure_modules,
            truth_nodes=set(),
        )
        gt_da_raw = common.graph_to_edges(gt_da_raw_doc, normalize=False)
        gt_da_callonly = common.graph_to_edges(
            gt_da_raw_doc,
            normalize=True,
            class_owners=owners,
            drop_classes=pure_classes,
            drop_modules=pure_modules,
            truth_nodes=set(),
        )

        # Check for known ground-truth anomalies (e.g., bpytop.CpuCOllector typo)
        gt_ea_typo_keys = [k for k in gt_ea_raw_doc if "COllector" in k]

        configs = [
            ("pycg_v1_ea1", "pycg_v1", ["--nodecy", "--max-iter", "1"], "EA"),
            ("pycg_v1_ea2", "pycg_v1", ["--nodecy", "--max-iter", "2"], "EA"),
            ("pycg_v1_eam", "pycg_v1", ["--nodecy"], "EA"),
            ("pycg_v1_eam_noclass", "pycg_v1", ["--nodecy", "--noclass"], "EA"),
            ("jarvis_ea_default", "jarvis_default", [], "EA"),
            ("jarvis_ea_fs", "jarvis_fs", [], "EA"),
            ("jarvis_da_default", "jarvis_default", ["--entry_point", *proj["da_entries"]], "DA"),
            ("jarvis_da_fs", "jarvis_fs", ["--entry_point", *proj["da_entries"]], "DA"),
            ("pycg_v2_cap10", "pycg_v2", ["--cap", "10"], "EA"),
            ("pycg_v2_cap100", "pycg_v2", ["--cap", "100"], "EA"),
            ("pycg_v2_cap1000", "pycg_v2", ["--cap", "1000"], "EA"),
            ("pycg_v2_capnone", "pycg_v2", ["--cap", "none"], "EA"),
        ]

        proj_runs: dict[str, Any] = {}
        for cfg_name, kind, extra, gt_mode in configs:
            res = run_repeated(kind, entries, root, extra, repeats=repeats, timeout=120.0)
            entry_out: dict[str, Any] = {
                "status": res["status"],
                "median_seconds": res["median_seconds"],
                "median_peak_rss_mib": res["median_peak_rss_mib"],
            }
            if res["status"] != "ok" or res["graph"] is None:
                entry_out["error"] = res.get("error")
                proj_runs[cfg_name] = entry_out
                print(f"    {cfg_name:22s}: {res['status']} ({res.get('error')})")
                continue

            g = res["graph"]
            raw_edges = common.graph_to_edges(g, normalize=False)
            callonly_edges = common.graph_to_edges(
                g,
                normalize=True,
                class_owners=owners,
                drop_classes=pure_classes,
                drop_modules=pure_modules,
                truth_nodes=set(),
            )
            tgt_raw = gt_ea_raw if gt_mode == "EA" else gt_da_raw
            tgt_call = gt_ea_callonly if gt_mode == "EA" else gt_da_callonly

            entry_out["raw_edge_count"] = len(raw_edges)
            entry_out["callonly_edge_count"] = len(callonly_edges)
            entry_out["raw_edge_sha256"] = common.edge_set_sha256(raw_edges)
            entry_out["callonly_edge_sha256"] = common.edge_set_sha256(callonly_edges)
            entry_out["native_schema"] = common.compute_metrics(raw_edges, tgt_raw)
            entry_out["callonly_norm"] = common.split_inside_outside(callonly_edges, tgt_call, packages)

            if kind == "pycg_v2" and res["raw_doc"] is not None:
                # Count unresolved/saturated call sites reported by PyCG v2
                unres_counts: dict[str, int] = {}
                for sites in res["raw_doc"].get("calls", {}).values():
                    for s in sites:
                        u = s.get("unresolved")
                        reasons = [u] if isinstance(u, str) else list(u or [])
                        for reason in reasons:
                            unres_counts[reason] = unres_counts.get(reason, 0) + 1
                entry_out["pycg_v2_unresolved"] = unres_counts

            proj_runs[cfg_name] = entry_out
            nat = entry_out["native_schema"]
            cn = entry_out["callonly_norm"]["all"]
            ci = entry_out["callonly_norm"]["inside"]
            print(
                f"    {cfg_name:22s}: {entry_out['median_seconds']:6.3f}s | {entry_out['median_peak_rss_mib']:6.1f} MiB | "
                f"edges={len(raw_edges):4d} | Nat(P={nat['precision']:.3f},R={nat['recall']:.3f}) | "
                f"CallOnly(P={cn['precision']:.3f},R={cn['recall']:.3f}; InR={ci['recall']:.3f})"
            )

        macro_results[name] = {
            "id": proj["id"],
            "files": len(entries),
            "loc": loc,
            "gt_ea_raw_edges": len(gt_ea_raw),
            "gt_ea_callonly_edges": len(gt_ea_callonly),
            "gt_da_raw_edges": len(gt_da_raw),
            "gt_da_callonly_edges": len(gt_da_callonly),
            "gt_ea_typo_keys": gt_ea_typo_keys,
            "ast_parse_errors": ast_errors,
            "runs": proj_runs,
        }
    return macro_results


def generate_synthetic_package(root: Path, target_loc: int) -> tuple[list[Path], int]:
    """Generate a multi-module Python package of ~target_loc LOC with realistic OOP & HOF flow."""
    pkg = root / "synthpkg"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")

    # Each module has ~50 LOC (2 classes, 4 methods, 2 higher-order dispatchers, inter-module calls)
    num_mods = max(4, target_loc // 50)
    entries = [pkg / "__init__.py"]
    actual_loc = 0

    for i in range(num_mods):
        nxt = (i + 1) % num_mods
        code_lines = [
            f'"""Synthetic scalability module {i}."""',
            f"from synthpkg import mod_{nxt}" if i < num_mods - 1 else "import math",
            "",
            f"def leaf_{i}(x):",
            f"    return x + {i}",
            "",
            f"def helper_{i}(fn, val):",
            f"    res = fn(val)",
            f"    return res",
            "",
            f"class WorkerBase_{i}:",
            f"    def __init__(self, cb):",
            f"        self.cb = cb",
            f"        self.state = {i}",
            f"    def compute(self, v):",
            f"        return self.cb(v)",
            f"    def step(self, v):",
            f"        a = self.compute(v)",
            f"        return a + 1",
            "",
            f"class Worker_{i}(WorkerBase_{i}):",
            f"    def __init__(self, cb):",
            f"        super().__init__(cb)",
            f"        self.alt = leaf_{i}",
            f"    def dispatch(self, flag, v):",
            f"        fn = self.cb",
            f"        if flag:",
            f"            fn = self.alt",
            f"        return helper_{i}(fn, v)",
            f"    def run_all(self, v):",
            f"        r1 = self.step(v)",
            f"        r2 = self.dispatch(True, r1)",
            f"        tbl = {{'a': self.compute, 'b': leaf_{i}}}",
            f"        r3 = tbl['a'](r2)",
            f"        return r3",
            "",
            f"def pipeline_{i}(v):",
            f"    w = Worker_{i}(leaf_{i})",
            f"    out = w.run_all(v)",
            f"    funcs = [leaf_{i}, w.step]",
            f"    for f in funcs:",
            f"        out = f(out)",
        ]
        if i < num_mods - 1:
            code_lines.append(f"    return mod_{nxt}.pipeline_{nxt}(out)")
        else:
            code_lines.append("    return out")
        code_lines.extend(
            [
                "",
                f"def entry_{i}():",
                f"    w = Worker_{i}(leaf_{i})",
                f"    w.cb = leaf_{i}",
                f"    return pipeline_{i}({i})",
                "",
            ]
        )
        mod_path = pkg / f"mod_{i}.py"
        text = "\n".join(code_lines)
        mod_path.write_text(text, encoding="utf-8")
        entries.append(mod_path)
        # Count LOC with splitlines() to stay consistent with real macro projects
        actual_loc += len(text.splitlines())

    main_py = pkg / "main.py"
    main_lines = ["from synthpkg import mod_0", "", "def main():", "    return mod_0.entry_0()", "", "main()", ""]
    main_text = "\n".join(main_lines)
    main_py.write_text(main_text, encoding="utf-8")
    entries.append(main_py)
    actual_loc += len(main_text.splitlines())
    return entries, actual_loc


def run_scalability_stress(repeats: int = 2) -> list[dict[str, Any]]:
    sizes = [500, 1000, 2000, 4000, 8000]
    rows: list[dict[str, Any]] = []
    for target_loc in sizes:
        with tempfile.TemporaryDirectory(prefix=f"synth_{target_loc}_") as tmp:
            root = Path(tmp)
            entries, actual_loc = generate_synthetic_package(root, target_loc)
            print(f"[Exp3-Scale] Synthetic package target={target_loc} LOC (actual={actual_loc} LOC, {len(entries)} files)")
            row: dict[str, Any] = {"target_loc": target_loc, "actual_loc": actual_loc, "files": len(entries), "tools": {}}
            for label, kind, extra in [
                ("pycg_v1_eam", "pycg_v1", ["--nodecy", "--noclass"]),
                ("jarvis_default", "jarvis_default", []),
                ("jarvis_fs", "jarvis_fs", []),
                ("pycg_v2", "pycg_v2", ["--cap", "1000"]),
            ]:
                res = run_repeated(kind, entries, root, extra, repeats=repeats, timeout=90.0)
                edges = len(common.graph_to_edges(res["graph"], normalize=False)) if res["graph"] else 0
                row["tools"][label] = {
                    "status": res["status"],
                    "median_seconds": res["median_seconds"],
                    "median_peak_rss_mib": res["median_peak_rss_mib"],
                    "edges": edges,
                    "error": res.get("error"),
                }
                print(
                    f"    {label:16s}: {res['status']:7s} | {res['median_seconds']:6.3f}s | "
                    f"{res['median_peak_rss_mib']:6.1f} MiB | edges={edges}"
                )
            rows.append(row)
    return rows


def main() -> None:
    meta = common.get_runtime_metadata(required_versions=["3.9"])
    common.preflight_check_tool("pycg_v1", py_version="3.9", extra_args=["--nodecy"])
    common.preflight_check_tool("jarvis_default", py_version="3.9")
    common.preflight_check_tool("pycg_v2")

    audit = audit_jarvis_gen_table_aw()
    print("\n=== Exp3 Artifact Audit: JARVIS A.W. Precision Offset ===")
    print(json.dumps({k: v for k, v in audit.items() if k != "per_project"}, indent=2))

    macro = run_macro_experiments(repeats=3)
    scale = run_scalability_stress(repeats=2)

    out = {
        "benchmark": "jarvis_macro_6_and_synthetic_scale",
        "runtime_metadata": meta,
        "artifact_audit_aw": audit,
        "macro": macro,
        "synthetic_scale": scale,
    }
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    out_file = common.RESULTS / "exp3_macro_and_scale.json"
    out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n[Exp3] Saved results to {out_file}")


if __name__ == "__main__":
    main()
