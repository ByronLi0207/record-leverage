.DEFAULT_GOAL := test
.PHONY: all sync results figures test browser

export UV_CACHE_DIR := $(CURDIR)/.work/uv-cache
export MPLCONFIGDIR := $(CURDIR)/.work/mpl
export OPENBLAS_NUM_THREADS := 1
export VECLIB_MAXIMUM_THREADS := 1
export MKL_NUM_THREADS := 1
export OMP_NUM_THREADS := 1

all: results
	$(MAKE) test
	$(MAKE) browser

sync:
	uv sync --locked

results: sync
	.venv/bin/python validation/build_case.py
	.venv/bin/python -m validation.external_check
	.venv/bin/python -m validation.interval_study
	.venv/bin/python -m validation.mle_interval_study
	.venv/bin/python -m validation.stress_scope
	.venv/bin/python validation/study.py
	.venv/bin/python -m validation.review_study
	.venv/bin/python -m validation.calibration_scope
	.venv/bin/python validation/export_study.py
	.venv/bin/python validation/render_figures.py

figures: sync
	.venv/bin/python validation/render_figures.py
	.venv/bin/python validation/study.py --figures-only

test: sync
	.venv/bin/python -m pytest --basetemp=.work/pytest -q

browser:
	node validation/browser-check.mjs
