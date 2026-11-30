# Project Context

## Current Architecture
Full-stack AI Game Master application:
- `config/world.yaml`: Dynamic 8-room, 12-item world configuration (rooms, exits, 2 locked doors, keys, `use_effect` rules, shopkeeper `marlo`, start state, `beacon_lit` win condition).
- `src/game_master/config.py`: `Settings` (`pydantic-settings`) reading `.env`.
- `src/game_master/models.py`: Typed Pydantic models and API schemas.
- `src/game_master/world_loader.py`: `load_world_config(path)` with startup cross-reference and conservation validation.
- `src/game_master/storage.py`: `SessionStore` (SQLite atomic transactions) and `build_initial_session()`.
- `src/game_master/engine.py`: `RuleEngine` enforcing all 8 actions, sequential execution, stop-on-first-invalid, bounds, conservation, and win/loss detection.
- `src/game_master/llm_client.py`: Async/sync `httpx` OpenAI-compatible chat-completions client + `MOCK_LLM=1` support + `<think>` tag stripping.
- `src/game_master/parser.py`: Natural-language -> structured `ActionRequest` list with strict JSON schema validation, repair retry, and `needs_clarification`.
- `src/game_master/narrator.py`: In-world narration grounded strictly in validated `ActionResult`s.
- `src/game_master/turn_logger.py`: Per-turn JSONL observability logger (no secrets logged).
- `src/game_master/service.py` & `main.py`: Turn orchestration, FastAPI routes, error contracts (`400`, `404`, `503`), and static `frontend/dist` serving.
- `frontend/`: React + Vite + Tailwind UI (`src/App.jsx`).
- `eval/`: `run_eval.py`, `sample_sessions.jsonl`, `walkthrough.txt` -> `eval_results.json`.

## Test, Lint & Eval Status
- `.venv\Scripts\python -m pytest -q`: **34 passed**
- `.venv\Scripts\python -m ruff check src tests eval`: **All checks passed**
- `.venv\Scripts\python eval/run_eval.py` (`MOCK_LLM=1`): `action_accuracy=1.0`, `rule_violations=0`, `state_match=1.0`, `walkthrough_won=true`, `p50=0.0372s`, `p90=0.0475s`

## Commands
- `make run` / `.venv\Scripts\python -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000`
- `make test` / `.venv\Scripts\python -m pytest -v`
- `make lint` / `.venv\Scripts\python -m ruff check src tests eval`
- `make eval` / `.venv\Scripts\python eval/run_eval.py`

## Git Status
- Branch: `main`
- Remote: `origin` → `https://github.com/Tanmay1600/AI-Game-Master.git`
