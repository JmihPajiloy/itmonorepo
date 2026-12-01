PYTHON ?= python3
TYPST ?= typst
EXTRACT_PYTHON ?= .venv/bin/python

.PHONY: help check report screenshots

help:
	@printf '%s\n' \
	  'make check — сверить PDF, иллюстрации и внутренние ссылки' \
	  'make report — собрать report/report.pdf' \
	  'make screenshots — подготовить иллюстрации для отчёта'

check:
	$(PYTHON) artifacts/scripts/verify.py

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

screenshots:
	$(EXTRACT_PYTHON) artifacts/scripts/extract_screenshots.py
