TYPST ?= typst

.PHONY: help check report

help:
	@printf '%s\n' \
	  'make check — проверить журнал, шифрование и роли, результаты в artifacts/verification/' \
	  'make report — собрать report/report.pdf'

check:
	./artifacts/check.sh

report:
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
