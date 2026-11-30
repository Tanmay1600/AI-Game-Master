# Project Context & Stage 2 Handoff

## Current Architecture
Stage 1 establishes the deterministic backend foundation:
- `config/world.yaml`: Dynamic 8-room, 12-item world configuration (rooms, exits, 2 locked doors, keys, items, `use_effect` rules, shopkeeper `marlo`, start state, win condition).
- `src/game_master/config.py`: `Settings` (`pydantic-settings`) reading `.env` and environment variables (`WORLD_CONFIG_PATH`, `DATABASE_PATH`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT_SECONDS`, `MOCK_LLM`).
- `src/game_master/models.py`: Typed Pydantic models (`GameStatus`, `ActionType`, `ActionRequest`, `ActionResult`, `PlayerState`, `SessionWorldState`, `GameSession`, API request/response schemas).
- `src/game_master/world_loader.py`: `load_world_config(path)` with startup cross-reference and item conservation validation.
- `src/game_master/storage.py`: `SessionStore` (SQLite atomic transactions) and `build_initial_session(session_id, world)`.
- `src/game_master/engine.py`: `RuleEngine.execute_actions(session, actions)` enforcing all 8 actions, sequential execution, stop-on-first-invalid, bounds, conservation, and win/loss detection.
- `src/game_master/service.py`: `GameService` coordinating `SessionStore` and `RuleEngine`.
- `src/game_master/main.py`: FastAPI `create_app()` with `GET /api/health`, `POST /api/new`, `POST /api/turn` (foundation), and `400` validation error handler.

## Directory Structure
```text
c:\AIGameMaster\
├── .env.example
├── .gitignore
├── Makefile
├── pyproject.toml
├── README.md
├── BRIEF.md
├── DECISIONS.md
├── AI_LOG.md
├── PROJECT_CONTEXT.md
├── config/
│   └── world.yaml
├── src/game_master/
│   ├── __init__.py
│   ├── config.py
│   ├── engine.py
│   ├── main.py
│   ├── models.py
│   ├── service.py
│   ├── storage.py
│   └── world_loader.py
└── tests/
    ├── conftest.py
    ├── test_engine.py
    ├── test_storage_and_api.py
    └── test_world_loader.py
```

## Test & Lint Status
- `pytest -v`: **28 passed** in 0.83s (covers `world_loader`, `engine`, `storage`, and `main` API endpoints).
- `ruff check src tests`: **All checks passed** (0 errors).

## Git Status
- Branch: `feature/backend-foundation`
- Remote: `origin` → `https://github.com/Tanmay1600/AI-Game-Master.git`

## Documented Assumptions
- No separate starter-kit ZIP or `RULES.md` was provided; `config/world.yaml` was authored from the Candidate Brief PDF excerpt with 8 rooms, 12 items, 2 locked doors, 1 shopkeeper, and `beacon_lit` win condition.
- `use_effect` in `world.yaml` declaratively models item consumption, health deltas, and flag setting so business logic remains 100% data-driven.

## Stage 2 Handoff Instructions
1. Implement an OpenAI-compatible LLM client (`httpx`) using `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, and `LLM_TIMEOUT_SECONDS` (plus Qwen3 `<think>` stripping or disabling).
2. Implement `MOCK_LLM=1` rule-based parser/narrator for offline/deterministic testing without a running model.
3. Implement Parser (model call 1 + schema validation/retry + ambiguity detection `needs_clarification`) and Narrator (model call 2 + shopkeeper dialogue).
4. Wire Parser → `GameService.apply_actions(...)` → Narrator into `POST /api/turn`, returning `503` on model timeout/unavailability without mutating state.
5. Add structured per-turn logging (NFR-7) and Stage 2 tests.
