PYTHON ?= python3
TYPST ?= typst

.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — сверить сохранённые журналы и иллюстрации' \
	  'make report — собрать report/report.pdf'

check:
	$(PYTHON) artifacts/verify.py

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
