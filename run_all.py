"""One-click end-to-end reproduction runner for the PyCG v1 / JARVIS / PyCG v2 empirical study.

Usage:
  python run_all.py                # Full reproduction (Exp1 + Exp2 + Exp3 + Exp4 + Figures + Tables)
  python run_all.py --quick        # Fast verification (~2 min: skips 696-case Exp2 if cached)
  python run_all.py --figures-only # Regenerate vector PDF figures & verified LaTeX tables from results/*.json
  python run_all.py --build-paper  # Also compile paper/main.tex with pdflatex + bibtex
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
PAPER = ROOT / "paper"
sys.path.insert(0, str(SCRIPTS))
import common  # noqa: E402


def run_step(title: str, cmd: list[str], cwd: Path | None = None) -> None:
    print(f"\n{'=' * 72}\n[STEP] {title}\n[CMD ] {' '.join(cmd)}\n{'=' * 72}", flush=True)
    t0 = time.perf_counter()
    subprocess.run(cmd, cwd=str(cwd or ROOT), check=True)
    print(f"[DONE] {title} finished in {time.perf_counter() - t0:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="One-click reproduction runner.")
    parser.add_argument("--quick", action="store_true", help="Skip Exp2 (696 cases) if results already exist")
    parser.add_argument("--figures-only", action="store_true", help="Only regenerate paper/figures/*.pdf")
    parser.add_argument("--build-paper", action="store_true", help="Compile paper/main.tex after experiments")
    args = parser.parse_args()

    py = sys.executable
    if not args.figures_only:
        py312, py312_ver = common.resolve_python("3.12")
        py39, py39_ver = common.resolve_python("3.9")
        print(f"[ENV] Verified Python 3.9={py39_ver} ({py39}), Python 3.12={py312_ver} ({py312})", flush=True)
        run_step("Experiment 1: JARVIS 138 Micro-Benchmarks", [py312, "-u", str(SCRIPTS / "exp1_jarvis_micro.py")])
        if args.quick and (ROOT / "results" / "exp2_pycgv2_micro.json").is_file():
            print("[SKIP] --quick enabled and results/exp2_pycgv2_micro.json already exists.")
        else:
            run_step("Experiment 2: PyCG v2 696 Modern Micro-Benchmarks", [py312, "-u", str(SCRIPTS / "exp2_pycgv2_micro.py")])
        run_step("Experiment 4: 24 Diagnostic Boundary Cases & Version Matrix", [py312, "-u", str(SCRIPTS / "exp4_diagnostic_and_versions.py")])
        run_step("Experiment 3: 6 Macro Projects & Synthetic Scalability (Sequential)", [py312, "-u", str(SCRIPTS / "exp3_macro_and_scale.py")])

    run_step("Verify Results & Generate LaTeX Table Rows", [py, "-u", str(SCRIPTS / "generate_tables.py")])
    run_step("Generate Publication Vector Figures", [py, "-u", str(SCRIPTS / "generate_figures.py")])

    if args.build_paper:
        if not shutil.which("pdflatex"):
            print("[WARN] pdflatex not found on PATH; skipping paper compilation.")
        else:
            run_step("LaTeX Pass 1", ["pdflatex", "-interaction=nonstopmode", "main.tex"], cwd=PAPER)
            if shutil.which("bibtex"):
                run_step("BibTeX", ["bibtex", "main"], cwd=PAPER)
            run_step("LaTeX Pass 2", ["pdflatex", "-interaction=nonstopmode", "main.tex"], cwd=PAPER)
            run_step("LaTeX Pass 3", ["pdflatex", "-interaction=nonstopmode", "main.tex"], cwd=PAPER)

    print("\nAll requested steps completed successfully!")


if __name__ == "__main__":
    main()
