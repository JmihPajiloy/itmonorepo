TYPST ?= typst
PY := .venv/bin/python

.PHONY: help venv check shots run report

help:
	@printf '%s\n' \
	  'make venv — создать .venv и установить зависимости' \
	  'make check — пересобрать учебную БД и проверить сервис, результаты в artifacts/verification/' \
	  'make shots — сохранить снимки работающего приложения' \
	  'make run — запустить Flask на 127.0.0.1:5000' \
	  'make report — собрать report/report.pdf'

venv:
	python3 -m venv .venv
	$(PY) -m pip install -r artifacts/requirements.txt

check:
	./artifacts/check.sh

shots:
	$(PY) artifacts/shots.py artifacts/shots

run:
	cd artifacts && $(abspath $(PY)) -m webapp

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
