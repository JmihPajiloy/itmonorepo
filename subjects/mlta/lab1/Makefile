PYTHON := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — проверить данные и пересобрать схемы в artifacts/diagrams/' \
	  'make report — собрать report/report.pdf'

check:
	$(PYTHON) artifacts/diagrams/generate.py
	@test -f report/report.typ
	@printf '%s\n' 'Разбиения колоды проверены; схемы пересобраны.'

report:
	$(PYTHON) artifacts/diagrams/generate.py
	typst compile --root ../../.. report/report.typ report/report.pdf
