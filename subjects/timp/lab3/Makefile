PYTHON ?= .venv/bin/python
TYPST ?= typst

.PHONY: help check check-browser report run-collector

help:
	@printf '%s\n' \
	  'make check — проверить защиту и сбор, результаты в artifacts/verification/' \
	  'make check-browser — выполнить проверку в браузере через Playwright' \
	  'make report — собрать report/report.pdf' \
	  'make run-collector — запустить локальный сборщик на 127.0.0.1:8763'

check:
	$(PYTHON) artifacts/check.py

check-browser:
	$(PYTHON) artifacts/check.py --browser

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

run-collector:
	$(PYTHON) artifacts/collector.py --storage work/network-share
