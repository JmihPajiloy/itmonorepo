NODE ?= node
TYPST ?= typst

.PHONY: check report
check:
	$(NODE) check.cjs

report:
	$(TYPST) compile --root ../../.. report.typ report.pdf
