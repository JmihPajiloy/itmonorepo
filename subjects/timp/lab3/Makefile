PYTHON ?= .venv/bin/python
TYPST ?= typst
.PHONY: check check-browser report
check:
	$(PYTHON) check.py

check-browser:
	$(PYTHON) check.py --browser

report:
	$(TYPST) compile --root ../../.. report.typ report.pdf
