.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — пересобрать схему в artifacts/network.svg' \
	  'make report — собрать report/report.pdf'

check:
	python3 artifacts/network.py
	@test -f report/report.typ

report: check
	typst compile --root ../../.. report/report.typ report/report.pdf
