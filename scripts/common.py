"""Shared tool runners, schema adapters, and scoring utilities for PyCG v1, JARVIS, and PyCG v2."""

from __future__ import annotations

import ast
import hashlib
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import psutil

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
RESULTS = ROOT / "results"
BENCHMARKS = ROOT / "benchmarks"

JARVIS_ROOT = UPSTREAM / "JARVIS" / "Jarvis"
PYCG_V1_DIR = JARVIS_ROOT / "tool" / "pycg"
PYCG_V1_SCRIPT = PYCG_V1_DIR / "__main__.py"
JARVIS_TOOL_DIR = JARVIS_ROOT / "tool" / "Jarvis"
JARVIS_SCRIPT = JARVIS_TOOL_DIR / "jarvis_cli.py"
PY312_SHIM = Path(__file__).resolve().parent / "py312_shim.py"
PYCG_V2_REPO = UPSTREAM / "PyCG-v2"


def find_pycg_v2_bin() -> Path:
    """Locate the PyCG v2.0.0 native binary across Windows and Linux."""
    env_bin = os.environ.get("PYCG_V2_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    candidates = [
        UPSTREAM / "pycg-v2-bin" / "extracted" / "pycg-v2.0.0-x86_64-pc-windows-msvc" / "pycg.exe",
        UPSTREAM / "pycg-v2-bin" / "extracted" / "pycg-v2.0.0-x86_64-unknown-linux-gnu" / "pycg",
        UPSTREAM / "pycg-v2-bin" / "pycg",
        UPSTREAM / "pycg-v2-bin" / "pycg.exe",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    found = shutil.which("pycg")
    if found:
        return Path(found)
    raise FileNotFoundError("Could not locate PyCG v2.0.0 binary.")


_PYTHON_EXE_CACHE: dict[str, tuple[str, str]] = {}


def _probe_python_version(exe: str) -> str | None:
    """Return full Python version string (e.g. '3.12.4') if executable runs cleanly."""
    try:
        out = subprocess.check_output(
            [exe, "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
        if re.match(r"^\d+\.\d+\.\d+$", out):
            return out
    except Exception:
        return None
    return None


def resolve_python(version: str | None = None) -> tuple[str, str]:
    """Resolve and strictly verify (executable_path, full_version) for requested major.minor.

    Checks explicit env override PYCG_EVAL_PY<MAJOR><MINOR> (e.g. PYCG_EVAL_PY312),
    Windows ``py -<version>`` launcher, ``python<version>`` on PATH, common Anaconda /
    Python install locations, and finally ``sys.executable`` ONLY if its version matches.
    Never silently falls back to a different Python version.
    """
    if version is None:
        ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        return sys.executable, ver
    if version in _PYTHON_EXE_CACHE:
        return _PYTHON_EXE_CACHE[version]

    candidates: list[str] = []
    env_key = f"PYCG_EVAL_PY{version.replace('.', '')}"
    env_exe = os.environ.get(env_key)
    if env_exe:
        candidates.append(env_exe)

    if platform.system() == "Windows" and shutil.which("py"):
        try:
            resolved = subprocess.check_output(
                ["py", f"-{version}", "-c", "import sys; print(sys.executable)"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            ).strip()
            if resolved:
                candidates.append(resolved)
        except Exception:
            pass

    for name in (f"python{version}", f"python{version.replace('.', '')}"):
        exe = shutil.which(name)
        if exe:
            candidates.append(exe)

    if platform.system() == "Windows":
        ver_nodot = version.replace(".", "")
        for base in (
            os.environ.get("CONDA_PREFIX"),
            str(Path.home() / "anaconda3"),
            str(Path.home() / "miniconda3"),
            r"D:\CodeEnvironment\anaconda3",
            rf"D:\CodeEnvironment\Python{ver_nodot}",
            rf"C:\Python{ver_nodot}",
            str(Path.home() / "AppData" / "Local" / "Programs" / "Python" / f"Python{ver_nodot}"),
        ):
            if base:
                p = Path(base) / "python.exe"
                if p.is_file():
                    candidates.append(str(p))

    candidates.append(sys.executable)

    seen: set[str] = set()
    probed: list[str] = []
    for cand in candidates:
        norm = str(Path(cand).resolve()) if Path(cand).exists() else cand
        if norm in seen:
            continue
        seen.add(norm)
        if not Path(cand).is_file():
            continue
        full_ver = _probe_python_version(cand)
        probed.append(f"{cand} -> {full_ver}")
        if full_ver and full_ver.startswith(version + "."):
            _PYTHON_EXE_CACHE[version] = (str(Path(cand).resolve()), full_ver)
            return _PYTHON_EXE_CACHE[version]

    raise RuntimeError(
        f"Required Python {version} interpreter not found or version mismatch. "
        f"Set {env_key} to a valid Python {version} executable. Probed: {probed}"
    )


def python_cmd(version: str | None = None) -> list[str]:
    """Return command prefix pointing directly to a verified target Python executable."""
    exe, _ = resolve_python(version)
    return [exe]


def require_min_scorer_python(min_version: tuple[int, int] = (3, 12)) -> None:
    """Enforce parent interpreter version for AST normalization on modern syntax."""
    if sys.version_info[:2] < min_version:
        req = ".".join(map(str, min_version))
        cur = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        raise RuntimeError(
            f"Parent scorer requires Python >= {req} to parse modern AST syntax accurately "
            f"(running under Python {cur}: {sys.executable}). Re-run with Python {req}+."
        )


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def edge_set_sha256(edges: set[tuple[str, str]]) -> str:
    """Deterministic SHA-256 digest of a sorted call-edge set."""
    payload = json.dumps(sorted([list(e) for e in edges]), separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _git_head(repo: Path) -> str | None:
    if not (repo / ".git").exists():
        return None
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).strip()
    except Exception:
        return None


def get_runtime_metadata(required_versions: Iterable[str] = ()) -> dict[str, Any]:
    """Collect verified interpreter, encoding, binary, and upstream commit metadata."""
    resolved: dict[str, dict[str, str]] = {}
    for v in required_versions:
        exe, full_ver = resolve_python(v)
        resolved[v] = {"executable": exe, "version": full_ver}
    v2_bin = find_pycg_v2_bin()
    return {
        "scorer_python": {
            "executable": sys.executable,
            "version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        },
        "resolved_pythons": resolved,
        "encoding_env": {
            "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"),
            "PYTHONIOENCODING": os.environ.get("PYTHONIOENCODING"),
            "PYTHONUTF8": os.environ.get("PYTHONUTF8"),
            "preferred_encoding": locale.getpreferredencoding(False),
        },
        "pycg_v2_binary": {
            "path": str(v2_bin),
            "sha256": file_sha256(v2_bin),
        },
        "upstream_commits": {
            "JARVIS": _git_head(UPSTREAM / "JARVIS"),
            "PyCG-v2": _git_head(PYCG_V2_REPO),
        },
    }


def preflight_check_tool(
    tool_kind: str,
    py_version: str = "3.9",
    use_shim: bool = False,
    raw_upstream: bool = False,
    extra_args: list[str] | None = None,
) -> None:
    """Verify a tool configuration works on a trivial 3-line snippet before running a suite."""
    with tempfile.TemporaryDirectory(prefix="cg_preflight_") as tmp:
        root = Path(tmp)
        main_py = root / "main.py"
        main_py.write_text("def a():\n    pass\n\na()\n", encoding="utf-8")
        rr = run_tool(
            tool_kind,
            [main_py],
            root,
            timeout=15.0,
            py_version=py_version,
            use_shim=use_shim,
            raw_upstream=raw_upstream,
            extra_args=extra_args,
        )
        if rr.status != "ok" or not rr.graph or "main.a" not in rr.graph.get("main", []):
            raise RuntimeError(
                f"Preflight failed for {tool_kind} (py={py_version}, shim={use_shim}, raw={raw_upstream}): "
                f"status={rr.status}, error={rr.error}, graph={rr.graph}"
            )


@dataclass
class RunResult:
    status: str  # ok, timeout, syntax_error, importlib_crash, runtime_error, missing_output
    seconds: float
    peak_rss_mib: float
    graph: dict[str, list[str]] | None = None
    raw_doc: dict[str, Any] | None = None
    error: str | None = None
    returncode: int | None = None


def _classify_error(stderr: str) -> str:
    if "AttributeError: module 'importlib' has no attribute 'abc'" in stderr:
        return "importlib_crash"
    if "importlib.metadata" in stderr or "custom_loader" in stderr:
        return "importlib_crash"
    if "SyntaxError" in stderr or "IndentationError" in stderr:
        return "syntax_error"
    return "runtime_error"


def _run_subprocess_monitored(
    cmd: list[str],
    timeout: float,
    env: dict[str, str] | None = None,
    cwd: str | Path | None = None,
) -> tuple[int | None, str, str, float, float, bool]:
    """Run subprocess with wall-clock timing and peak RSS memory sampling."""
    run_env = os.environ.copy()
    run_env["PYTHONHASHSEED"] = "0"
    if env:
        run_env.update(env)

    start = time.perf_counter()
    with tempfile.TemporaryFile(mode="w+b") as out_f, tempfile.TemporaryFile(mode="w+b") as err_f:
        proc = subprocess.Popen(
            cmd,
            stdout=out_f,
            stderr=err_f,
            env=run_env,
            cwd=str(cwd) if cwd else None,
        )
        peak_bytes = 0
        timed_out = False
        try:
            ps_proc = psutil.Process(proc.pid)
        except psutil.Error:
            ps_proc = None

        while True:
            if ps_proc is not None:
                try:
                    procs = [ps_proc] + ps_proc.children(recursive=True)
                    total_rss = 0
                    for p in procs:
                        try:
                            mi = p.memory_info()
                            total_rss += max(getattr(mi, "peak_wset", 0), getattr(mi, "rss", 0))
                        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                            pass
                    if total_rss > peak_bytes:
                        peak_bytes = total_rss
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    pass
            ret = proc.poll()
            if ret is not None:
                break
            if time.perf_counter() - start > timeout:
                timed_out = True
                try:
                    ps = psutil.Process(proc.pid)
                    for child in ps.children(recursive=True):
                        child.kill()
                    ps.kill()
                except psutil.Error:
                    proc.kill()
                break
            time.sleep(0.005)

        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

        elapsed = time.perf_counter() - start
        out_f.seek(0)
        err_f.seek(0)
        stdout = out_f.read().decode("utf-8", errors="replace")
        stderr = err_f.read().decode("utf-8", errors="replace")

    peak_mib = peak_bytes / (1024 * 1024)
    return proc.returncode, stdout, stderr, elapsed, peak_mib, timed_out


def extract_pycg_v2_graph(doc: dict[str, Any]) -> dict[str, list[str]]:
    """Convert PyCG v2 ``pycg/1`` JSON document to caller -> sorted callees map."""
    if doc.get("format") != "pycg/1":
        raise ValueError(f"Unexpected PyCG v2 format: {doc.get('format')!r}")
    graph: dict[str, set[str]] = {
        name: set()
        for name, defn in doc.get("definitions", {}).items()
        if defn.get("kind") != "class"
    }
    for name in doc.get("outside", {}):
        graph.setdefault(name, set())
    for caller, sites in doc.get("calls", {}).items():
        bucket = graph.setdefault(caller, set())
        for site in sites:
            bucket.update(site.get("callees", []))
    return {k: sorted(v) for k, v in sorted(graph.items())}


def run_tool(
    tool_kind: str,
    entry_points: list[Path],
    package_root: Path,
    timeout: float = 60.0,
    py_version: str = "3.9",
    use_shim: bool = False,
    fix_os_sep: bool = True,
    add_pkg_syspath: bool = True,
    raw_upstream: bool = False,
    extra_args: list[str] | None = None,
) -> RunResult:
    """Invoke one of: 'pycg_v1', 'jarvis_default', 'jarvis_fs', 'pycg_v2'."""
    extra_args = list(extra_args or [])
    with tempfile.TemporaryDirectory(prefix="cg_eval_") as tmpdir:
        out_path = Path(tmpdir) / "out.json"
        entries = [str(p) for p in entry_points]

        launcher_flags: list[str] = []
        if not raw_upstream:
            if use_shim:
                launcher_flags.append("--preload-importlib")
            if fix_os_sep:
                launcher_flags.append("--fix-os-sep")
            if add_pkg_syspath:
                launcher_flags.append("--add-pkg-syspath")

        if tool_kind == "pycg_v2":
            v2bin = find_pycg_v2_bin()
            cmd = [str(v2bin), *entries, "--package", str(package_root), "-o", str(out_path), *extra_args]
        elif tool_kind == "pycg_v1":
            tool_args = [*entries, "--package", str(package_root), "-o", str(out_path), *extra_args]
            if launcher_flags:
                cmd = [*python_cmd(py_version), str(PY312_SHIM), *launcher_flags, str(PYCG_V1_DIR), str(PYCG_V1_SCRIPT), *tool_args]
            else:
                cmd = [*python_cmd(py_version), str(PYCG_V1_SCRIPT), *tool_args]
        elif tool_kind in ("jarvis_default", "jarvis_fs"):
            tool_args = [*entries, "--package", str(package_root), "-o", str(out_path)]
            if tool_kind == "jarvis_fs":
                tool_args.append("--precision")
            tool_args.extend(extra_args)
            if launcher_flags:
                cmd = [*python_cmd(py_version), str(PY312_SHIM), *launcher_flags, str(JARVIS_TOOL_DIR), str(JARVIS_SCRIPT), *tool_args]
            else:
                cmd = [*python_cmd(py_version), str(JARVIS_SCRIPT), *tool_args]
        else:
            raise ValueError(f"Unknown tool_kind: {tool_kind}")

        rc, _stdout, stderr, elapsed, peak_mib, timed_out = _run_subprocess_monitored(cmd, timeout=timeout)
        if timed_out:
            return RunResult("timeout", elapsed, peak_mib, error=f"Exceeded {timeout}s", returncode=rc)
        if rc != 0:
            err_lines = [ln for ln in stderr.strip().splitlines() if ln.strip()]
            err_summary = err_lines[-1] if err_lines else f"exit code {rc}"
            return RunResult(_classify_error(stderr), elapsed, peak_mib, error=err_summary, returncode=rc)
        if not out_path.is_file():
            return RunResult("missing_output", elapsed, peak_mib, error="No output JSON written", returncode=rc)

        try:
            raw_doc = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return RunResult("runtime_error", elapsed, peak_mib, error=f"Invalid JSON: {exc}", returncode=rc)

        if tool_kind == "pycg_v2":
            # Check if PyCG v2 flagged a syntax/parse error on any analysed module
            modules = raw_doc.get("modules", {})
            bad_mods = [
                (m, info.get("error", info.get("status")))
                for m, info in modules.items()
                if info.get("status") not in ("analysed", "partial")
            ]
            if bad_mods:
                return RunResult(
                    "syntax_error",
                    elapsed,
                    peak_mib,
                    raw_doc=raw_doc,
                    error=f"Module error: {bad_mods[0]}",
                    returncode=rc,
                )
            graph = extract_pycg_v2_graph(raw_doc)
            return RunResult("ok", elapsed, peak_mib, graph=graph, raw_doc=raw_doc, returncode=rc)

        # PyCG v1 and JARVIS produce {caller: [callee, ...]} directly
        graph = {str(k): sorted(set(map(str, v))) for k, v in raw_doc.items() if isinstance(v, list)}
        return RunResult("ok", elapsed, peak_mib, graph=graph, raw_doc=raw_doc, returncode=rc)


# ---------------------------------------------------------------------------
# AST Definitions & Schema Normalization
# ---------------------------------------------------------------------------

_JARVIS_BUILTIN_MAP = {"<str>": "str", "<list>": "list", "<int>": "int", "<map>": "dict"}
_JARVIS_BUILTIN_RE = re.compile(r"^(<str>|<list>|<int>|<map>)(?=\.|$)")
_OLD_BUILTIN_MAP = {
    "PyStr": "str",
    "PyChar": "str",
    "PyList": "list",
    "PyDict": "dict",
    "PySet": "set",
    "PyTuple": "tuple",
}
_OLD_BUILTIN_RE = re.compile(r"^<\*\*(\w+)\*\*>(?=\.|$)")
_GENERATOR_RE = re.compile(r"^<builtin>\.generator(?=\.|$)")


def module_name_of(path: Path, root: Path) -> str:
    parts = list(path.resolve().relative_to(root.resolve()).parts)
    if parts[-1].endswith(".py"):
        parts[-1] = parts[-1][:-3]
    if parts[-1] == "__init__" and len(parts) > 1:
        parts.pop()
    return ".".join(parts)


def extract_ast_symbols(
    files: Iterable[Path],
    root: Path,
    parse_errors: list[dict[str, str]] | None = None,
) -> tuple[set[str], set[str], set[str], dict[str, str]]:
    """Return (modules, classes, functions, class_owner_map) for Python source files.

    If ``parse_errors`` is provided, every AST parse failure is appended with its file
    path and error message instead of being silently dropped.
    """
    modules: set[str] = set()
    classes: set[str] = set()
    functions: set[str] = set()
    class_owners: dict[str, str] = {}

    def walk(node: ast.AST, scope: str, owner: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                cname = f"{scope}.{child.name}"
                classes.add(cname)
                class_owners.setdefault(cname, owner)
                walk(child, cname, owner)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fname = f"{scope}.{child.name}"
                functions.add(fname)
                walk(child, fname, fname)
            else:
                walk(child, scope, owner)

    for fpath in files:
        mod = module_name_of(fpath, root)
        modules.add(mod)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(fpath.read_bytes())
        except (SyntaxError, ValueError, OSError) as exc:
            if parse_errors is not None:
                parse_errors.append({"file": str(fpath), "module": mod, "error": f"{type(exc).__name__}: {exc}"})
            continue
        walk(tree, mod, mod)

    return modules, classes, functions, class_owners


def normalize_name(name: str) -> str:
    """Normalize builtin/generator naming across PyCG v1, JARVIS, and PyCG v2."""
    name = _JARVIS_BUILTIN_RE.sub(lambda m: f"<builtin>.{_JARVIS_BUILTIN_MAP[m.group(1)]}", name)
    name = _OLD_BUILTIN_RE.sub(
        lambda m: f"<builtin>.{_OLD_BUILTIN_MAP[m.group(1)]}" if m.group(1) in _OLD_BUILTIN_MAP else m.group(0),
        name,
    )
    name = _GENERATOR_RE.sub("types.GeneratorType", name)
    return name


def graph_to_edges(
    graph: dict[str, list[str]],
    normalize: bool = False,
    class_owners: dict[str, str] | None = None,
    drop_classes: set[str] | None = None,
    drop_modules: set[str] | None = None,
    truth_nodes: set[str] | None = None,
) -> set[tuple[str, str]]:
    """Extract a set of (caller, callee) directed edges under configurable normalization."""
    edges: set[tuple[str, str]] = set()
    owners = class_owners or {}
    d_classes = drop_classes or set()
    d_modules = drop_modules or set()
    t_nodes = truth_nodes or set()

    for caller, callees in graph.items():
        src = caller
        if normalize:
            if src in owners and src not in t_nodes:
                src = owners[src]
            src = normalize_name(src)
        for callee in callees:
            dst = normalize_name(callee) if normalize else callee
            if dst in d_classes or dst in d_modules:
                continue
            edges.add((src, dst))
    return edges


def compute_metrics(tool_edges: set[tuple[str, str]], truth_edges: set[tuple[str, str]]) -> dict[str, Any]:
    tp = len(tool_edges & truth_edges)
    fp = len(tool_edges - truth_edges)
    fn = len(truth_edges - tool_edges)
    prec = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tool_edges": len(tool_edges),
        "truth_edges": len(truth_edges),
        "precision": round(prec, 6),
        "recall": round(rec, 6),
        "f1": round(f1, 6),
        "complete": fp == 0,
        "sound": fn == 0,
        "exact": (fp == 0 and fn == 0),
    }


def split_inside_outside(
    tool_edges: set[tuple[str, str]],
    truth_edges: set[tuple[str, str]],
    packages: tuple[str, ...],
) -> dict[str, dict[str, Any]]:
    def is_inside(edge: tuple[str, str]) -> bool:
        callee = edge[1]
        return any(callee == pkg or callee.startswith(pkg + ".") for pkg in packages)

    return {
        "all": compute_metrics(tool_edges, truth_edges),
        "inside": compute_metrics({e for e in tool_edges if is_inside(e)}, {e for e in truth_edges if is_inside(e)}),
        "outside": compute_metrics(
            {e for e in tool_edges if not is_inside(e)}, {e for e in truth_edges if not is_inside(e)}
        ),
    }
