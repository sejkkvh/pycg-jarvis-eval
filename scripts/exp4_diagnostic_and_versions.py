"""Experiment 4: Original 24-Case Diagnostic Boundary Suite & Python Runtime Version Matrix.

Constructs 24 surgical micro-programs across 6 program-analysis dimensions:
  A. local_flow     (4 cases): local variable strong updates & constant dead-branch pruning
  B. heap_flow      (4 cases): attribute & container strong updates (local vs. heap boundary)
  C. soundness_bugs (4 cases): branch joins, loop back-edges, JARVIS visited_scope & cycle bugs
  D. context_sens   (4 cases): polymorphic wrapper, allocation-site, closure & alias precision
  E. modern_py      (4 cases): match-case (3.10+), async/await, @dataclass, walrus & TYPE_CHECKING
  F. implicit_dyn   (4 cases): context manager, operator dunder, @property descriptor, getattr

Also evaluates the Python Runtime Version Matrix across:
  - Python 3.9 (raw upstream invocation)
  - Python 3.12 (raw upstream invocation -> demonstrates importlib.abc crash!)
  - Python 3.12 + preload shim (isolates AST/semantic support from importlib breakage)
  - PyCG v2.0.0 (native Rust parser, runtime-independent)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

SUITE_DIR = common.BENCHMARKS / "diagnostic_suite"

DIAGNOSTIC_CASES: list[dict[str, Any]] = [
    # --- Dimension A: Local Flow-Sensitivity ---
    {
        "id": "A1_local_overwrite",
        "dimension": "A_local_flow",
        "min_py": "3.8",
        "desc": "Local variable overwritten before call (strong update)",
        "code": """def a(): pass
def b(): pass

fn = a
fn = b
fn()
""",
        "truth": {"main": ["main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "A2_local_swap",
        "dimension": "A_local_flow",
        "min_py": "3.8",
        "desc": "Tuple swap of local function bindings",
        "code": """def a(): pass
def b(): pass

x, y = a, b
x, y = y, x
x()
""",
        "truth": {"main": ["main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "A3_const_dead_branch",
        "dimension": "A_local_flow",
        "min_py": "3.8",
        "desc": "Constant-false branch pruning (module literal)",
        "code": """DEBUG = False

def a(): pass
def b(): pass

def run():
    if DEBUG:
        a()
    else:
        b()

run()
""",
        "truth": {"main": ["main.run"], "main.run": ["main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "A4_chained_rebind",
        "dimension": "A_local_flow",
        "min_py": "3.8",
        "desc": "Multi-step local rebinding inside function",
        "code": """def a(): pass
def b(): pass
def c(): pass

def run():
    fn = a
    fn = b
    fn = c
    fn()

run()
""",
        "truth": {"main": ["main.run"], "main.run": ["main.c"], "main.a": [], "main.b": [], "main.c": []},
    },
    # --- Dimension B: Heap & Container Flow-Sensitivity ---
    {
        "id": "B1_attr_overwrite",
        "dimension": "B_heap_flow",
        "min_py": "3.8",
        "desc": "Instance attribute overwritten before call",
        "code": """def a(): pass
def b(): pass

class Box:
    def __init__(self):
        self.cb = a

box = Box()
box.cb = b
box.cb()
""",
        "truth": {"main": ["main.Box.__init__", "main.b"], "main.Box.__init__": [], "main.a": [], "main.b": []},
    },
    {
        "id": "B2_dict_key_overwrite",
        "dimension": "B_heap_flow",
        "min_py": "3.8",
        "desc": "Dictionary key overwritten before call",
        "code": """def a(): pass
def b(): pass

d = {}
d["k"] = a
d["k"] = b
d["k"]()
""",
        "truth": {"main": ["main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "B3_list_idx_overwrite",
        "dimension": "B_heap_flow",
        "min_py": "3.8",
        "desc": "List element overwritten at index 0 before call",
        "code": """def a(): pass
def b(): pass

arr = [a]
arr[0] = b
arr[0]()
""",
        "truth": {"main": ["main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "B4_interproc_attr_update",
        "dimension": "B_heap_flow",
        "min_py": "3.8",
        "desc": "Method mutates self.cb before second method invokes it",
        "code": """def a(): pass
def b(): pass

class Holder:
    def __init__(self):
        self.cb = a
    def update(self):
        self.cb = b
    def fire(self):
        self.cb()

h = Holder()
h.update()
h.fire()
""",
        "truth": {
            "main": ["main.Holder.__init__", "main.Holder.update", "main.Holder.fire"],
            "main.Holder.__init__": [],
            "main.Holder.update": [],
            "main.Holder.fire": ["main.b"],
            "main.a": [],
            "main.b": [],
        },
    },
    # --- Dimension C: Soundness Pitfalls & Single-Pass Bugs ---
    {
        "id": "C1_branch_join_soundness",
        "dimension": "C_soundness_bugs",
        "min_py": "3.8",
        "desc": "Unknown condition branch join (must keep BOTH a and b)",
        "code": """def a(): pass
def b(): pass

def run(flag):
    if flag:
        fn = a
    else:
        fn = b
    fn()

run(True)
run(False)
""",
        "truth": {"main": ["main.run"], "main.run": ["main.a", "main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "C2_loop_carried_rebind",
        "dimension": "C_soundness_bugs",
        "min_py": "3.8",
        "desc": "Loop-carried rebinding: iter 1 calls a(), iter 2 calls b()",
        "code": """def a(): pass
def b(): pass

def run():
    fn = a
    for _ in [0, 1]:
        fn()
        fn = b

run()
""",
        "truth": {"main": ["main.run"], "main.run": ["main.a", "main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "C3_visited_scope_hof",
        "dimension": "C_soundness_bugs",
        "min_py": "3.8",
        "desc": "Higher-order function invoked twice with distinct callbacks (tests visited_scope skip)",
        "code": """def a(): pass
def b(): pass

def apply(fn):
    fn()

apply(a)
apply(b)
""",
        "truth": {"main": ["main.apply"], "main.apply": ["main.a", "main.b"], "main.a": [], "main.b": []},
    },
    {
        "id": "C4_mutual_recursion",
        "dimension": "C_soundness_bugs",
        "min_py": "3.8",
        "desc": "Mutual recursion ping <-> pong (tests JARVIS callStack edge drop)",
        "code": """def ping(n):
    if n > 0:
        pong(n - 1)

def pong(n):
    if n > 0:
        ping(n - 1)

ping(2)
""",
        "truth": {"main": ["main.ping"], "main.ping": ["main.pong"], "main.pong": ["main.ping"]},
    },
    # --- Dimension D: Context Sensitivity & Aliasing ---
    {
        "id": "D1_identity_wrapper",
        "dimension": "D_context_sens",
        "min_py": "3.8",
        "desc": "Polymorphic identity function called with a and b; only f1() invoked",
        "code": """def a(): pass
def b(): pass

def idf(x):
    return x

f1 = idf(a)
f2 = idf(b)
f1()
""",
        "truth": {"main": ["main.idf", "main.a"], "main.idf": [], "main.a": [], "main.b": []},
    },
    {
        "id": "D2_alloc_site_instances",
        "dimension": "D_context_sens",
        "min_py": "3.8",
        "desc": "Two distinct instances hold distinct callbacks; only b1.f() invoked",
        "code": """def a(): pass
def b(): pass

class Box:
    def __init__(self, f):
        self.f = f

b1 = Box(a)
b2 = Box(b)
b1.f()
""",
        "truth": {"main": ["main.Box.__init__", "main.a"], "main.Box.__init__": [], "main.a": [], "main.b": []},
    },
    {
        "id": "D3_closure_factory",
        "dimension": "D_context_sens",
        "min_py": "3.8",
        "desc": "Two closures created by factory; only first closure called",
        "code": """def a(): pass
def b(): pass

def make(fn):
    def inner():
        fn()
    return inner

c1 = make(a)
c2 = make(b)
c1()
""",
        "truth": {
            "main": ["main.make", "main.make.inner"],
            "main.make": [],
            "main.make.inner": ["main.a"],
            "main.a": [],
            "main.b": [],
        },
    },
    {
        "id": "D4_aliased_heap_write",
        "dimension": "D_context_sens",
        "min_py": "3.8",
        "desc": "Aliased object reference b2 = b1 mutates b2.f = b; call b1.f()",
        "code": """def a(): pass
def b(): pass

class Box:
    def __init__(self, f):
        self.f = f

b1 = Box(a)
b2 = b1
b2.f = b
b1.f()
""",
        "truth": {"main": ["main.Box.__init__", "main.b"], "main.Box.__init__": [], "main.a": [], "main.b": []},
    },
    # --- Dimension E: Modern Python 3.10-3.12 Constructs ---
    {
        "id": "E1_match_case",
        "dimension": "E_modern_py",
        "min_py": "3.10",
        "desc": "Python 3.10 structural pattern matching binding a callable",
        "code": """def a(): pass
def b(): pass

match [a, b]:
    case [first, _]:
        first()
""",
        "truth": {"main": ["main.a"], "main.a": [], "main.b": []},
    },
    {
        "id": "E2_async_await",
        "dimension": "E_modern_py",
        "min_py": "3.8",
        "desc": "Async coroutine awaiting another async function (static potential-call convention)",
        "gt_note": "Evaluates static potential-call resolution of the coroutine body without driving an event loop.",
        "code": """async def helper():
    return 1

async def worker():
    await helper()

worker()
""",
        "truth": {"main": ["main.worker"], "main.worker": ["main.helper"], "main.helper": []},
    },
    {
        "id": "E3_dataclass_factory",
        "dimension": "E_modern_py",
        "min_py": "3.8",
        "desc": "@dataclass with field(default_factory=...) returning a callable",
        "code": """from dataclasses import dataclass, field

def a(): pass
def make_cb():
    return a

@dataclass
class Cfg:
    cb: object = field(default_factory=make_cb)

c = Cfg()
c.cb()
""",
        "truth": {
            "main": ["dataclasses.dataclass", "dataclasses.field", "main.Cfg.__init__", "main.a"],
            "main.Cfg.__init__": ["main.make_cb"],
            "main.make_cb": [],
            "main.a": [],
        },
    },
    {
        "id": "E4_walrus_type_checking",
        "dimension": "E_modern_py",
        "min_py": "3.8",
        "desc": "Walrus operator := binding callable + TYPE_CHECKING dead guard",
        "code": """from typing import TYPE_CHECKING

def dead(): pass
def live(): pass

if TYPE_CHECKING:
    dead()

if (fn := live):
    fn()
""",
        "truth": {"main": ["main.live"], "main.dead": [], "main.live": []},
    },
    # --- Dimension F: Implicit & Dynamic Protocols ---
    {
        "id": "F1_context_manager",
        "dimension": "F_implicit_dyn",
        "min_py": "3.8",
        "desc": "with-statement implicit __enter__ and __exit__ calls",
        "code": """class Mgr:
    def __enter__(self):
        return self
    def work(self):
        pass
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

with Mgr() as m:
    m.work()
""",
        "truth": {
            "main": ["main.Mgr.__enter__", "main.Mgr.work", "main.Mgr.__exit__"],
            "main.Mgr.__enter__": [],
            "main.Mgr.work": [],
            "main.Mgr.__exit__": [],
        },
    },
    {
        "id": "F2_operator_dunder",
        "dimension": "F_implicit_dyn",
        "min_py": "3.8",
        "desc": "Implicit operator overloading __add__",
        "code": """class Num:
    def __add__(self, other):
        return self

x = Num()
y = Num()
z = x + y
""",
        "truth": {"main": ["main.Num.__add__"], "main.Num.__add__": []},
    },
    {
        "id": "F3_property_descriptor",
        "dimension": "F_implicit_dyn",
        "min_py": "3.8",
        "desc": "@property getter and setter implicit calls (name-colliding accessor pair)",
        "gt_note": "Getter and setter share qualified name main.Item.val; edge-set scoring checks body calls (on_get/on_set) rather than distinguishing getter vs. setter call sites independently.",
        "code": """def on_get(): pass
def on_set(): pass

class Item:
    @property
    def val(self):
        on_get()
        return 1
    @val.setter
    def val(self, v):
        on_set()

it = Item()
_ = it.val
it.val = 2
""",
        "truth": {
            "main": ["<builtin>.property", "<builtin>.property.setter", "main.Item.val"],
            "main.Item.val": ["main.on_get", "main.on_set"],
            "main.on_get": [],
            "main.on_set": [],
        },
    },
    {
        "id": "F4_getattr_static_str",
        "dimension": "F_implicit_dyn",
        "min_py": "3.8",
        "desc": "Constant-string reflective call via getattr(obj, 'target')()",
        "code": """class Service:
    def target(self):
        pass
    def other(self):
        pass

s = Service()
getattr(s, "target")()
""",
        "truth": {
            "main": ["<builtin>.getattr", "main.Service.target"],
            "main.Service.target": [],
            "main.Service.other": [],
        },
    },
]


def materialize_suite() -> None:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    for case in DIAGNOSTIC_CASES:
        cdir = SUITE_DIR / case["dimension"] / case["id"]
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / "main.py").write_text(case["code"], encoding="utf-8")
        (cdir / "callgraph.json").write_text(json.dumps(case["truth"], indent=2), encoding="utf-8")


def run_diagnostic_suite() -> dict[str, Any]:
    common.require_min_scorer_python((3, 12))
    meta = common.get_runtime_metadata(required_versions=["3.9", "3.12"])
    # Verify working configs before launching the suite (intentionally skip raw 3.12 which must crash)
    common.preflight_check_tool("pycg_v1", py_version="3.9", raw_upstream=True, extra_args=["--noclass", "--nodecy"])
    common.preflight_check_tool("pycg_v1", py_version="3.12", use_shim=True, extra_args=["--noclass", "--nodecy"])
    common.preflight_check_tool("jarvis_default", py_version="3.9", raw_upstream=True)
    common.preflight_check_tool("jarvis_default", py_version="3.12", use_shim=True)
    common.preflight_check_tool("jarvis_fs", py_version="3.12", use_shim=True)
    common.preflight_check_tool("pycg_v2")

    materialize_suite()
    # Explicit per-configuration switches:
    # (label, tool_kind, py_version, raw_upstream, use_shim, fix_os_sep, add_pkg_syspath, extra_args)
    configs: list[tuple[str, str, str, bool, bool, bool, bool, list[str]]] = [
        ("pycg_v1_py39", "pycg_v1", "3.9", True, False, False, False, ["--noclass", "--nodecy"]),
        ("pycg_v1_py312_raw", "pycg_v1", "3.12", True, False, False, False, ["--noclass", "--nodecy"]),
        ("pycg_v1_py312_shim", "pycg_v1", "3.12", False, True, True, True, ["--noclass", "--nodecy"]),
        ("jarvis_def_py39", "jarvis_default", "3.9", True, False, False, False, []),
        ("jarvis_def_py312_raw", "jarvis_default", "3.12", True, False, False, False, []),
        ("jarvis_def_py312_shim", "jarvis_default", "3.12", False, True, True, True, []),
        ("jarvis_fs_py39", "jarvis_fs", "3.9", True, False, False, False, []),
        ("jarvis_fs_py312_shim", "jarvis_fs", "3.12", False, True, True, True, []),
        ("pycg_v2", "pycg_v2", "3.12", False, False, False, False, []),
    ]

    case_results: list[dict[str, Any]] = []
    for case in DIAGNOSTIC_CASES:
        cdir = SUITE_DIR / case["dimension"] / case["id"]
        main_py = cdir / "main.py"
        truth_graph = case["truth"]
        ast_errors: list[dict[str, str]] = []
        modules, classes, functions, owners = common.extract_ast_symbols([main_py], cdir, parse_errors=ast_errors)
        pure_classes = classes - modules - functions
        pure_modules = modules - functions
        truth_norm = common.graph_to_edges(
            truth_graph,
            normalize=True,
            class_owners=owners,
            drop_classes=pure_classes,
            drop_modules=pure_modules,
            truth_nodes=set(truth_graph.keys()),
        )

        # Also compute inside-only truth (ignoring builtin/stdlib edges like <builtin>.property)
        truth_inside = {e for e in truth_norm if e[1] == "main" or e[1].startswith("main.")}

        row: dict[str, Any] = {
            "id": case["id"],
            "dimension": case["dimension"],
            "desc": case["desc"],
            "min_py": case["min_py"],
            "ast_parse_errors": ast_errors,
            "truth_edges": sorted([list(e) for e in truth_norm]),
            "truth_inside_edges": sorted([list(e) for e in truth_inside]),
            "tools": {},
        }
        if "gt_note" in case:
            row["gt_note"] = case["gt_note"]
        for label, kind, pyv, is_raw, shim, fix_sep, add_syspath, extra in configs:
            rr = common.run_tool(
                kind,
                [main_py],
                cdir,
                timeout=15.0,
                py_version=pyv,
                use_shim=shim,
                fix_os_sep=fix_sep,
                add_pkg_syspath=add_syspath,
                raw_upstream=is_raw,
                extra_args=extra,
            )
            if rr.status != "ok" or rr.graph is None:
                row["tools"][label] = {"status": rr.status, "error": rr.error}
                continue
            norm_edges = common.graph_to_edges(
                rr.graph,
                normalize=True,
                class_owners=owners,
                drop_classes=pure_classes,
                drop_modules=pure_modules,
                truth_nodes=set(truth_graph.keys()),
            )
            tool_inside = {e for e in norm_edges if e[1] == "main" or e[1].startswith("main.")}
            row["tools"][label] = {
                "status": "ok",
                "all": common.compute_metrics(norm_edges, truth_norm),
                "inside": common.compute_metrics(tool_inside, truth_inside),
                "predicted_inside": sorted([list(e) for e in tool_inside]),
                "fp_inside": sorted([list(e) for e in tool_inside - truth_inside]),
                "fn_inside": sorted([list(e) for e in truth_inside - tool_inside]),
            }
        case_results.append(row)

    # Summarize per tool and per dimension
    summary: dict[str, Any] = {}
    for label, *_ in configs:
        tot = {"cases": 0, "ok": 0, "crash": 0, "exact_inside": 0, "complete_inside": 0, "sound_inside": 0, "tp": 0, "fp": 0, "fn": 0}
        by_dim: dict[str, dict[str, int]] = {}
        for r in case_results:
            dim = r["dimension"]
            db = by_dim.setdefault(
                dim, {"cases": 0, "ok": 0, "exact_inside": 0, "complete_inside": 0, "sound_inside": 0, "tp": 0, "fp": 0, "fn": 0}
            )
            tr = r["tools"][label]
            tot["cases"] += 1
            db["cases"] += 1
            if tr["status"] != "ok":
                tot["crash"] += 1
                continue
            m = tr["inside"]
            for b in (tot, db):
                b["ok"] += 1
                b["exact_inside"] += int(m["exact"])
                b["complete_inside"] += int(m["complete"])
                b["sound_inside"] += int(m["sound"])
                b["tp"] += m["tp"]
                b["fp"] += m["fp"]
                b["fn"] += m["fn"]
        p = tot["tp"] / (tot["tp"] + tot["fp"]) if (tot["tp"] + tot["fp"]) else 0.0
        rec = tot["tp"] / (tot["tp"] + tot["fn"]) if (tot["tp"] + tot["fn"]) else 0.0
        tot["precision_inside"] = round(p, 4)
        tot["recall_inside"] = round(rec, 4)
        summary[label] = {"total": tot, "by_dimension": by_dim}

    return {
        "benchmark": "diagnostic_boundary_24",
        "runtime_metadata": meta,
        "config_flags": {
            label: {
                "tool_kind": kind,
                "py_version": pyv,
                "raw_upstream": is_raw,
                "use_shim": shim,
                "fix_os_sep": fix_sep,
                "add_pkg_syspath": add_syspath,
                "extra_args": extra,
            }
            for label, kind, pyv, is_raw, shim, fix_sep, add_syspath, extra in configs
        },
        "ast_parse_error_cases": [r["id"] for r in case_results if r.get("ast_parse_errors")],
        "summary": summary,
        "cases": case_results,
    }


def main() -> None:
    out = run_diagnostic_suite()
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    out_file = common.RESULTS / "exp4_diagnostic_and_versions.json"
    out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[Exp4] Saved results to {out_file}\n")

    print("=== Exp4 Summary: Runtime Matrix & Inside-Edge Accuracy (24 Diagnostic Cases) ===")
    hdr = f"{'Config':22s} | {'OK':>2s}/24 | {'Crash':>5s} | {'Exact':>5s} | {'Comp':>4s} | {'Snd':>3s} | {'Prec':>6s} | {'Rec':>6s}"
    print(hdr)
    print("-" * len(hdr))
    for cfg, data in out["summary"].items():
        t = data["total"]
        print(
            f"{cfg:22s} | {t['ok']:2d}/24 | {t['crash']:5d} | {t['exact_inside']:5d} | "
            f"{t['complete_inside']:4d} | {t['sound_inside']:3d} | {t['precision_inside']:6.4f} | {t['recall_inside']:6.4f}"
        )

    print("\n=== Per-Case Inside-Edge Verdicts (EXACT / FP / FN / BOTH / ERR) ===")
    cols = ["pycg_v1_py312_shim", "jarvis_def_py312_shim", "jarvis_fs_py312_shim", "pycg_v2"]
    print(f"{'Case':26s} | {'PyCG v1':>9s} | {'JARVIS':>9s} | {'JARVIS-FS':>9s} | {'PyCG v2':>9s}")
    print("-" * 74)
    for r in out["cases"]:
        vals = []
        for c in cols:
            tr = r["tools"][c]
            if tr["status"] != "ok":
                vals.append(tr["status"][:9])
            else:
                m = tr["inside"]
                if m["exact"]:
                    vals.append("EXACT")
                elif m["fp"] > 0 and m["fn"] == 0:
                    vals.append(f"FP({m['fp']})")
                elif m["fn"] > 0 and m["fp"] == 0:
                    vals.append(f"FN({m['fn']})")
                else:
                    vals.append(f"FP{m['fp']}/FN{m['fn']}")
        print(f"{r['id']:26s} | {vals[0]:>9s} | {vals[1]:>9s} | {vals[2]:>9s} | {vals[3]:>9s}")


if __name__ == "__main__":
    main()
