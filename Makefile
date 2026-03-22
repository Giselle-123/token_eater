PYTHON ?= python3

.PHONY: help test validate-all clean

help:
	@echo "make test         Run unit tests"
	@echo "make validate-all Validate all topics under data/topics"
	@echo "make clean        Remove local Python cache files"

test:
	$(PYTHON) -m unittest tests/test_cli.py

validate-all:
	$(PYTHON) scripts/token_eater.py validate-all

clean:
	find . \( -name "__pycache__" -o -name "*.pyc" -o -name ".DS_Store" -o -name "*.swp" -o -name "*.swo" \) -print0 | xargs -0 rm -rf
