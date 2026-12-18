PYTHON ?= python3
.PHONY: start setup dev test benchmark reset
start:
	docker compose up --build
setup:
	$(PYTHON) scripts/manage.py setup
dev:
	$(PYTHON) scripts/manage.py dev
test:
	$(PYTHON) scripts/manage.py test
benchmark:
	$(PYTHON) scripts/manage.py benchmark
reset:
	$(PYTHON) scripts/manage.py reset

