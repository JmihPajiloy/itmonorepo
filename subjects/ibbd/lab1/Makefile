PYTHON ?= python3
TYPST ?= typst

.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — проверить SQLite, обновить lab1.sqlite3 и artifacts/verification/' \
	  'make report — собрать report/report.pdf'

check:
	$(PYTHON) artifacts/verify.py

report:
	$(PYTHON) artifacts/diagrams/generate.py
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
