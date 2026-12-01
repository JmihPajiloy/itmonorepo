PYTHON ?= .venv/bin/python
TYPST ?= typst

.PHONY: help check check-browser check-network report run run-collector

help:
	@printf '%s\n' \
	  'make check — проверить защиту и сбор, результаты в artifacts/verification/' \
	  'make check-browser — выполнить проверку в браузере через Playwright' \
	  'make check-network — проверить HTTPS и хранилище с четырьмя клиентами Docker' \
	  'make report — собрать report/report.pdf' \
	  'make run — запустить локальный сборщик на 127.0.0.1:8763'

check:
	$(PYTHON) artifacts/check.py

check-browser:
	$(PYTHON) artifacts/check.py --browser

check-network:
	$(PYTHON) artifacts/check_network.py

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

run: run-collector

run-collector:
	$(PYTHON) artifacts/collector.py --storage work/network-share
