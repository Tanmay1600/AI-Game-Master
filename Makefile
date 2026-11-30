.PHONY: run test lint eval

PYTHON ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
	PYTHON := .venv/Scripts/python.exe
endif

run:
	$(PYTHON) -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000

test:
	$(PYTHON) -m pytest -v

lint:
	$(PYTHON) -m ruff check src tests

eval:
	@echo "Evaluation harness will be implemented in Stage 3."
