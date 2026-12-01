PYTHON ?= python3
TYPST ?= typst
IMAGE ?= comp-seti-lab3:1
RUN ?= verification/runs/new-run

.PHONY: setup experiments check check-run screenshots report
setup:
	docker build -t "$(IMAGE)" .

experiments:
	mkdir -p "$(dir $(RUN))"
	sh run.sh "$(IMAGE)" "$(RUN)"
	$(PYTHON) verify.py "$(RUN)" --json "$(RUN)/verification/results.json"

check:
	$(PYTHON) verify.py . --compare verification/results.json

check-run:
	$(PYTHON) verify.py "$(RUN)" --compare "$(RUN)/verification/results.json"

screenshots: check
	$(PYTHON) report_assets.py --screenshots

report: check
	$(PYTHON) report_assets.py
	$(TYPST) compile --root ../../.. report.typ report.pdf
