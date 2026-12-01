NODE ?= node
TYPST ?= typst

.PHONY: check report
check:
	cd vendor/todomvc && shasum -a 256 -c SHA256SUMS
	$(NODE) check.cjs

report:
	$(TYPST) compile --root ../../.. report.typ report.pdf
