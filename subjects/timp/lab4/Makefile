PYTHON ?= $(or $(wildcard .venv/bin/python),python3)
TYPST ?= typst
OBJDUMP ?= objdump

.PHONY: help check report run disasm

help:
	@printf '%s\n' \
	  'make check — восстановить пароль и обновить artifacts/verification.json' \
	  'make report — собрать report/report.pdf' \
	  'make run — вывести пароль и поэлементное вычисление' \
	  'make disasm — сохранить дизассемблирование в artifacts/disassembly.txt' \
	  'Исходная программа — task/LabReverse.exe'

check:
	$(PYTHON) artifacts/solve.py --json artifacts/verification.json > artifacts/verification.txt
	@cat artifacts/verification.txt

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf

run:
	$(PYTHON) artifacts/solve.py

disasm:
	$(OBJDUMP) -d --x86-asm-syntax=intel --no-show-raw-insn --start-address=0x40304c --stop-address=0x4045cd task/LabReverse.exe > artifacts/disassembly.txt
