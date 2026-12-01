PYTHON ?= python3
TYPST ?= typst

.PHONY: help check report install uninstall run

help:
	@printf '%s\n' \
	  'make check — проверить пробные лимиты во временной установке' \
	  'make report — собрать report/report.pdf' \
	  'make install — установить пробную программу' \
	  'make uninstall — удалить программу с сохранением регистрации' \
	  'make run — запустить установленную пробную программу'

check:
	$(PYTHON) artifacts/check.py

report: check
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

install:
	$(PYTHON) artifacts/install.py

uninstall:
	$(PYTHON) artifacts/uninstall.py

run:
	@app=$$(PYTHONPATH=artifacts $(PYTHON) -c 'from trial import paths; print(paths()[0])') && exec "$$app"
