PYTHON ?= python3
TYPST ?= typst

.PHONY: check report
check:
	$(PYTHON) check.py

report:
	$(TYPST) compile --root ../../.. report.typ report.pdf
