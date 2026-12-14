.PHONY: help check report

help:
	@printf '%s\n' 'make check — проверить правила вывода и все 8 наборов истинности' 'make report — собрать report/report.pdf'

check:
	python3 artifacts/check.py

report: check
	typst compile --root ../../.. report/report.typ report/report.pdf
