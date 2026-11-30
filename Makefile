.PHONY: run test lint eval build-ui

PYTHON ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
	PYTHON := .venv/Scripts/python.exe
endif

build-ui:
	cd frontend && npm install && npm run build

run:
	@if [ ! -d frontend/dist ]; then cd frontend && npm install && npm run build; fi
	$(PYTHON) -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000

test:
	$(PYTHON) -m pytest -v

lint:
	$(PYTHON) -m ruff check src tests eval

eval:
	$(PYTHON) eval/run_eval.py
