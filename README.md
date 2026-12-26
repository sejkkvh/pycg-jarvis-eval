# Re-evaluating Static Call Graph Construction for Python: PyCG v1, JARVIS, and PyCG v2

This repository is the complete, self-contained **experimental artifact and instruction manual** accompanying our Program Analysis final report:

> **Re-evaluating Static Call Graph Construction for Python: A Multi-Generation Empirical Study of PyCG v1, JARVIS, and PyCG v2**

It evaluates three generations of static Python call graph generators—**PyCG v1** (Salis et al., ICSE '21), **JARVIS** (Huang et al., arXiv:2305.05949, 2023, evaluated in both default and `--precision` flow-sensitive modes), and **PyCG v2.0.0** (the December 2026 Rust-engine rewrite)—across **858 micro-benchmarks**, **6 real-world macro-benchmark applications**, **5 synthetic scalability stress-test packages (486–7,686 LOC)**, and a **Python 3.9 vs. 3.12 runtime compatibility matrix**.

---

## 1. Repository Structure

```text
pycg-jarvis-eval/
├── run_all.py                  # Cross-platform one-click reproduction orchestrator
├── run_all.sh                  # POSIX shell one-click wrapper
├── Makefile                    # `make all`, `make quick`, `make figures`
├── Dockerfile                  # Self-contained Ubuntu 24.04 + Python 3.9/3.12 + PyCG v2 image
├── requirements.txt            # Python dependencies (psutil, matplotlib, numpy)
├── scripts/
│   ├── common.py               # Unified tool runners, Peak RSS monitor, schema normalizer
│   ├── py312_shim.py           # Non-invasive compatibility launcher (leaves upstream untouched)
│   ├── exp1_jarvis_micro.py    # Exp 1: 138 JARVIS micro-benchmarks + artifact audit
│   ├── exp2_pycgv2_micro.py    # Exp 2: 696 modern PyCG v2 micro-benchmarks (34 categories)
│   ├── exp3_macro_and_scale.py # Exp 3: 6 macro projects + sensitivity + 486–7,686 LOC scaling
│   ├── exp4_diagnostic_and_versions.py # Exp 4: 24 diagnostic boundary cases + Python 3.9/3.12 matrix
│   ├── generate_tables.py      # Verifies JSON invariants & exports LaTeX table row fragments
│   └── generate_figures.py     # Generates all 4 publication vector PDF figures
├── benchmarks/
│   └── diagnostic_suite/       # Original 24-case Diagnostic Boundary Suite (6 dimensions x 4 cases)
├── results/                    # Measured raw JSON outputs for every experiment
└── upstream/                   # Pinned upstream tools & benchmark suites (see Section 2)
```

---

## 2. One-Click Reproduction Instructions

### Option A: One-Click Local Run (Windows / Linux / macOS)

**Prerequisites**:
- Python 3.9 **and** Python 3.12 (with `pip install -r requirements.txt` installed in Python 3.12; Exp 2 and Exp 4 require a Python 3.12+ parent scorer so `ast.parse` accurately recognizes `match`/`case` and modern syntax).
- Interpreter resolution is strictly verified before running; if auto-detection cannot locate either interpreter (e.g., inside isolated shells or Conda setups), set `PYCG_EVAL_PY39=/path/to/python3.9` and `PYCG_EVAL_PY312=/path/to/python3.12` explicitly.
- Git (with `git config core.longpaths true` on Windows)

If `upstream/` is not already populated, fetch the **exact pinned** upstream artifacts first:
```bash
mkdir -p upstream/JARVIS
git -C upstream/JARVIS init
git -C upstream/JARVIS remote add origin https://github.com/pythonJaRvis/pythonJaRvis.github.io.git
git -C upstream/JARVIS fetch --depth 1 origin 8871b86494a1aec0095686ffa543994a7361af88
git -C upstream/JARVIS checkout FETCH_HEAD
git clone --depth 1 --branch v2.0.0 https://github.com/vitsalis/PyCG.git upstream/PyCG-v2
# Download the official PyCG v2.0.0 binary for your OS from:
# https://github.com/vitsalis/PyCG/releases/tag/v2.0.0
# and point PYCG_V2_BIN to the extracted `pycg` / `pycg.exe` binary.
```

**Pinned Provenance**:
- **JARVIS & bundled PyCG v1**: `pythonJaRvis/pythonJaRvis.github.io`, commit `8871b86494a1aec0095686ffa543994a7361af88`
- **PyCG v2 benchmark repository**: `vitsalis/PyCG`, tag `v2.0.0` (HEAD `a159b6d8ee83542bef260c18472f47ff386268e4`; upstream README CI table was measured at `f30b608a`)
- **PyCG v2.0.0 binary (Windows x86_64)**: official release `pycg-v2.0.0-x86_64-pc-windows-msvc` (`pycg.exe`, SHA-256 `d3b5466e840f5c61f192dd8cdd27e65ed45c4b169a8026579e468a7b85615426`; embedded JSON metadata `tool.version = "2.0.0"`, `tool.typeshed = "98ab14707e0d52deabd05161328f4cfce3869d34"`)

Then run everything with **one command**:
```bash
# Full end-to-end reproduction (~10 minutes on an 8-core CPU):
python run_all.py

# Quick verification (~2 minutes; reuses cached Exp2 696-case JSON if present):
python run_all.py --quick

# Regenerate vector PDF figures & verified table fragments only (~3 seconds):
python run_all.py --figures-only
```

### Option B: One-Click Docker Container (Zero Local Setup)

The included `Dockerfile` builds an isolated Ubuntu 24.04 environment containing Python 3.9, Python 3.12, the pinned JARVIS & PyCG v1 artifact, the pinned PyCG v2.0.0 Linux binary, and all benchmark suites:

```bash
docker build -t pycg-jarvis-eval .
docker run --rm -v "$(pwd)/results:/workspace/results" pycg-jarvis-eval
```

---

## 3. Mapping Scripts & Raw Data to Paper Tables and Figures

| Paper Element | Generating Script | Raw Data Artifact |
| :--- | :--- | :--- |
| **Table 1** (Architectural Comparison) | Verified manually against upstream source code | `upstream/JARVIS`, `upstream/PyCG-v2` |
| **Table 2** (Artifact & Methodology Audit) | `scripts/exp1_jarvis_micro.py`, `scripts/exp3_macro_and_scale.py` | `results/exp1_jarvis_micro.json`, `results/exp3_macro_and_scale.json` |
| **Table 3 & Fig. 1** (Micro-Benchmark Reversal: 138 Legacy vs. 696 Modern) | `scripts/exp1_jarvis_micro.py`, `scripts/exp2_pycgv2_micro.py`, `scripts/generate_tables.py`, `scripts/generate_figures.py` | `results/exp1_jarvis_micro.json`, `results/exp2_pycgv2_micro.json` |
| **Table 4 & Fig. 2** (6 Real-World Macro Projects: Time, RSS, Native vs. Call-Only Accuracy) | `scripts/exp3_macro_and_scale.py`, `scripts/generate_tables.py`, `scripts/generate_figures.py` | `results/exp3_macro_and_scale.json` |
| **Fig. 3** (Synthetic 486–7,686 LOC Wall-Clock & Peak RSS Scaling) | `scripts/exp3_macro_and_scale.py`, `scripts/generate_figures.py` | `results/exp3_macro_and_scale.json` |
| **Table 5 & Fig. 4** (Python 3.9/3.12 Version Matrix & 24-Case Diagnostic Boundary Suite) | `scripts/exp4_diagnostic_and_versions.py`, `scripts/generate_tables.py`, `scripts/generate_figures.py` | `results/exp4_diagnostic_and_versions.json` |

---

## 4. Expected Runtime & Hardware Profile

All numbers reported in the accompanying report were measured on Windows 11 (AMD Ryzen 7 8845, 8C/16T, 32 GiB RAM) with `PYTHONHASHSEED=0`. Macro-benchmark timing (`Exp 3`) runs strictly sequentially with 3 repetitions per configuration and reports median wall-clock time and peak process-tree RSS memory.

- `exp1_jarvis_micro.py` (138 cases × 6 configs): ~45 s
- `exp2_pycgv2_micro.py` (696 cases × 4 configs): ~3 min
- `exp3_macro_and_scale.py` (6 macro projects × 12 configs × 3 repeats + 5 synthetic sizes): ~5.5 min
- `exp4_diagnostic_and_versions.py` (24 diagnostic cases × 9 runtime configs): ~2 min
- `generate_figures.py`: ~2 s
