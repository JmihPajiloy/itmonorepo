PYTHON ?= python3
NODE ?= node
TYPST ?= typst
.PHONY: check check-system report
check:
	$(PYTHON) check.py
	$(NODE) check_web.mjs

check-system:
	$(PYTHON) check.py --system

report: check
	$(TYPST) compile --root ../../.. report.typ report.pdf
