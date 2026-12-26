PYTHON ?= python3

.PHONY: all quick figures paper clean

all:
	$(PYTHON) run_all.py

quick:
	$(PYTHON) run_all.py --quick

figures:
	$(PYTHON) run_all.py --figures-only

paper:
	cd paper && pdflatex -interaction=nonstopmode main.tex && bibtex main && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex

clean:
	rm -f paper/*.aux paper/*.bbl paper/*.blg paper/*.log paper/*.out paper/*.toc paper/*.fls paper/*.fdb_latexmk
