.PHONY: help check report

help:
	@printf '%s\n' 'make check — проверить шесть формализаций' 'make report — собрать report/report.pdf'

check:
	python3 artifacts/check.py

report: check
	typst compile --root ../../.. report/report.typ report/report.pdf
