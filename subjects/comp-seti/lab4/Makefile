PYTHON ?= python3
TYPST ?= typst
IMAGES ?= $(HOME)/Downloads/iol
RUN ?= artifacts/verification

.PHONY: help setup build run check check-configs report stop

help:
	@printf '%s\n' \
	  'make setup — собрать и запустить вычислительный сервер GNS3 в Docker' \
	  'make build IMAGES=... — загрузить образы IOL и создать проект comp-seti-lab4' \
	  'make run — выполнить опыты и сохранить выводы и pcap в новый каталог RUN' \
	  'make check — сверить сохранённые выводы и захваты из RUN' \
	  'make check-configs — сверить текстовые конфигурации с планом' \
	  'make report — собрать report/report.pdf; включить результаты при наличии проверенного прогона' \
	  'make stop — остановить вычислительный сервер'

setup:
	cd artifacts/stand && docker compose up -d --build

build:
	$(PYTHON) artifacts/build.py --images "$(IMAGES)"

run:
	$(PYTHON) artifacts/experiment.py --output "$(RUN)"
	$(PYTHON) artifacts/verify.py "$(RUN)" --json "$(RUN)/summary.json"

check-configs:
	$(PYTHON) artifacts/verify.py --configs artifacts/configs

check: check-configs
	$(PYTHON) artifacts/verify.py "$(RUN)" --compare "$(RUN)/summary.json"

report: check-configs
	$(PYTHON) artifacts/report_assets.py
	@if test -f artifacts/verification/summary.json; then \
	  $(PYTHON) artifacts/verify.py artifacts/verification --compare artifacts/verification/summary.json && \
	  $(TYPST) compile --root ../../.. --input verified=true report/report.typ report/report.pdf; \
	else \
	  $(TYPST) compile --root ../../.. report/report.typ report/report.pdf; \
	fi

stop:
	cd artifacts/stand && docker compose stop
