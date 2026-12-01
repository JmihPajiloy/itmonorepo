NODE ?= node
TYPST ?= typst

.PHONY: help check report setup

help:
	@printf '%s\n' \
	  'make check — проверить TodoMVC, протокол в artifacts/verification/' \
	  'make report — собрать report/report.pdf' \
	  'make setup — установить Playwright в artifacts/node_modules/'

check:
	cd artifacts/vendor/todomvc && shasum -a 256 -c SHA256SUMS
	$(NODE) artifacts/check.cjs

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

setup:
	npm ci --prefix artifacts
