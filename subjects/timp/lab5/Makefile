PYTHON ?= $(or $(wildcard .venv/bin/python),python3)
TYPST ?= typst

.PHONY: help check report run

help:
	@printf '%s\n' \
	  'make check — проверить контрольные примеры и обратимость шифров' \
	  'make report — собрать report/report.pdf' \
	  'make run — запустить графическое приложение Tkinter'

check:
	$(PYTHON) artifacts/check.py

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

run:
	$(PYTHON) artifacts/app.py
