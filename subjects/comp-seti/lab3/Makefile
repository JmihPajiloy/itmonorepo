PYTHON ?= python3
TYPST ?= typst
IMAGE ?= comp-seti-lab3:1
RUN ?= artifacts/verification/runs/new-run

.PHONY: help setup experiments check check-run screenshots report

help:
	@printf '%s\n' \
	  'make setup — установить зависимости или собрать образ стенда' \
	  'make experiments — выполнить опыты в новый каталог RUN' \
	  'make check — сверить сохранённые трассы с artifacts/verification/results.json' \
	  'make check-run — сверить результаты из каталога RUN' \
	  'make screenshots — подготовить иллюстрации для отчёта' \
	  'make report — собрать report/report.pdf'

setup:
	docker build -t "$(IMAGE)" artifacts

experiments:
	mkdir -p "$(dir $(RUN))"
	sh artifacts/run.sh "$(IMAGE)" "$(RUN)"
	$(PYTHON) artifacts/verify.py "$(RUN)" --json "$(RUN)/verification/results.json"

check:
	$(PYTHON) artifacts/verify.py artifacts --compare artifacts/verification/results.json

check-run:
	$(PYTHON) artifacts/verify.py "$(RUN)" --compare "$(RUN)/verification/results.json"

screenshots: check
	$(PYTHON) artifacts/report_assets.py --screenshots

report: check
	$(PYTHON) artifacts/report_assets.py
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
