PYTHON ?= .venv/bin/python
PYTEST ?= .venv/bin/pytest

.PHONY: setup data test clean-cache

setup:
	uv venv .venv
	uv pip install --python .venv/bin/python -r requirements.txt

data:
	$(PYTHON) -m src.data

test:
	$(PYTEST) -v

clean-cache:
	rm -f data/raw/*.parquet data/processed/*.parquet
