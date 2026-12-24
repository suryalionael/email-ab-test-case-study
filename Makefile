PYTHON := .venv/bin/python

.PHONY: all setup test
all:
	$(PYTHON) scripts/01_get_data.py
	$(PYTHON) scripts/02_analyse.py
	$(PYTHON) scripts/03_write_up.py
	$(PYTHON) scripts/04_build_powerbi.py

setup:
	uv venv --python 3.12 .venv
	uv pip install --python .venv/bin/python -r requirements.txt

test:
	$(PYTHON) -m pytest -q tests
