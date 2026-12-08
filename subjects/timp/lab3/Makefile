PYTHON ?= .venv/bin/python
TYPST ?= typst
BIND ?= 172.28.133.101

.PHONY: help check check-browser check-network report run run-collector

help:
	@printf '%s\n' \
	  'make check — проверить защиту и сбор, результаты в artifacts/verification/current/' \
	  'make check-browser — выполнить проверку в браузере через Playwright' \
	  'make check-network — проверить HTTPS и хранилище с четырьмя клиентами Docker' \
	  'make report — собрать report/report.pdf' \
	  'make run — запустить HTTP-сборщик на $(BIND):8763'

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
	$(PYTHON) artifacts/collector.py --storage work/network-share --bind "$(BIND)" --port 8763
