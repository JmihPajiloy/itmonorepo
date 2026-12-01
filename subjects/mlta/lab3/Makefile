.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — пересобрать схемы, вывод в artifacts/verification/logic.json' \
	  'make report — собрать report/report.pdf'

check:
	python3 artifacts/check.py

report: check
	typst compile --root ../../.. report/report.typ report/report.pdf
