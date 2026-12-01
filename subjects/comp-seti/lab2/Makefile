PYTHON ?= .venv/bin/python
TYPST ?= typst
RUN ?= verification/runs/new-run

.PHONY: help setup experiments check check-stand report stop

help:
	@printf '%s\n' \
	  'make setup — установить зависимости или собрать образ стенда' \
	  'make experiments — выполнить опыты в новый каталог RUN' \
	  'make check — проверить сохранённые трассы, результаты в artifacts/generated/' \
	  'make check-stand — проверить трассы стенда из каталога RUN' \
	  'make report — собрать report/report.pdf' \
	  'make stop — остановить стенд'

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r artifacts/requirements.txt

experiments:
	$(PYTHON) artifacts/run_stand.py --output-root "$(RUN)"

check:
	$(PYTHON) artifacts/analyze.py
	$(PYTHON) artifacts/analyze_media.py

check-stand:
	$(PYTHON) artifacts/analyze.py --run-root "$(RUN)" --stand-only

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

stop:
	docker compose -f artifacts/compose.yaml stop
