PYTHON ?= python3
TYPST ?= typst
COMPOSE = docker compose --env-file .env -f artifacts/docker-compose.yml

.PHONY: help start stop env up down check shots materials report archive run logs

help:
	@printf '%s\n' \
	  'make start — запустить приложение и открыть браузер' \
	  'make stop — остановить стенд' \
	  'make env — создать .env с локальными настройками' \
	  'make up — собрать и запустить контейнеры' \
	  'make down — остановить контейнеры с сохранением данных' \
	  'make check — запустить pytest на PostgreSQL, результаты в artifacts/verification/' \
	  'make shots — сохранить снимки работающего приложения' \
	  'make materials — проверить исходное задание и сохранённые результаты' \
	  'make report — собрать report/report.pdf' \
	  'make archive — создать paszi-lab4-variant2.zip для сдачи' \
	  'make run — запустить приложение' \
	  'make logs — показать журналы приложения'

start:
	./artifacts/start.sh

stop:
	./artifacts/start.sh --stop

env:
	$(PYTHON) artifacts/scripts/init_env.py

up: env
	$(COMPOSE) up --build -d --wait

down:
	$(COMPOSE) down

check: env
	mkdir -p artifacts/verification
	$(COMPOSE) --profile test run --build --rm tests

shots:
	cd artifacts/frontend && npm run shots

materials:
	$(PYTHON) artifacts/scripts/verify_materials.py

report: materials
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

archive:
	$(PYTHON) artifacts/scripts/archive.py

run: start

logs:
	$(COMPOSE) logs backend frontend
