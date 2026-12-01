PYTHON ?= python3
NODE ?= node
TYPST ?= typst
PORT ?= 8000

.PHONY: help check check-system report run

help:
	@printf '%s\n' \
	  'make check — проверить файловую и браузерную части' \
	  'make check-system — проверить системную защиту на macOS с правами root' \
	  'make report — собрать report/report.pdf' \
	  'make run — запустить веб-стенд на 127.0.0.1:8000, порт можно задать через PORT'

check:
	$(PYTHON) artifacts/check.py
	$(NODE) artifacts/check_web.mjs

check-system:
	$(PYTHON) artifacts/check.py --system

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

run:
	$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1 --directory artifacts/web
