TYPST ?= typst

REPORT_INPUTS := artifacts/main.c \
	report/assets/figures/ss/success.png \
	report/assets/figures/ss/no_file.png \
	report/assets/figures/bs/main.png \
	report/assets/figures/bs/pod_lyapunov.png \
	report/assets/figures/bs/care.png \
	report/assets/figures/bs/matrix_math.png \
	report/assets/figures/bs/hz.png \
	report/assets/figures/ss/6x6.png \
	report/assets/figures/ss/10x10.png \
	report/assets/figures/ss/40x40.png \
	report/assets/figures/ss/60x60.png \
	report/assets/figures/ss/100x100.png

.PHONY: help report

help:
	@printf '%s\n' 'make report — собрать report/report.pdf при наличии исходника C и иллюстраций'

report:
	@missing=0; for file in $(REPORT_INPUTS); do \
		if [ ! -f "$$file" ]; then printf 'Отсутствует %s\n' "$$file" >&2; missing=1; fi; \
	done; test "$$missing" -eq 0
	$(TYPST) compile --root ../../.. report/report.typ report/report.pdf
