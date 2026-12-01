PYTHON ?= .venv/bin/python
TYPST ?= typst

.PHONY: help setup check report

help:
	@printf '%s\n' \
	  'make setup — установить зависимости или собрать образ стенда' \
	  'make check — пересчитать кодирование и сохранить результаты в artifacts/generated/' \
	  'make report — собрать report/report.pdf'

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r artifacts/requirements.txt

check:
	$(PYTHON) artifacts/generate.py >/dev/null

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
