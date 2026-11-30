.PHONY: run test lint eval build-ui

PYTHON ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
	PYTHON := .venv/Scripts/python.exe
endif

build-ui:
	cd frontend && npm install && npm run build

run:
	$(PYTHON) -c "import pathlib, subprocess; (pathlib.Path('frontend/dist').exists() or subprocess.run('cd frontend && npm install && npm run build', shell=True, check=True))"
	$(PYTHON) -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000

test:
	$(PYTHON) -m pytest -v

lint:
	$(PYTHON) -m ruff check src tests eval

eval:
	$(PYTHON) eval/run_eval.py
