# AI Game Master

A deterministic text-adventure game engine designed to sit behind a local LLM parser and narrator so game rules can never be broken.

> **Current Status:** Stage 1 Complete (Backend Foundation, Dynamic World Configuration, SQLite Persistence, Deterministic Rule Engine, and API Foundation). LLM integration (Stage 2) and Web UI / Evaluation Harness (Stage 3) are planned next.

## Setup (5 Commands or Fewer)

```bash
git clone https://github.com/Tanmay1600/AI-Game-Master.git
cd AI-Game-Master
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"   # On Linux/macOS: .venv/bin/pip install -e ".[dev]"
make run                                # Or: .venv\Scripts\python -m uvicorn game_master.main:app --port 8000
```

Run tests and lint:

```bash
make test
make lint
```

## Technology Stack

- **Python 3.12+**
- **FastAPI** + **Uvicorn** (HTTP API)
- **Pydantic v2** + **pydantic-settings** (typed schemas and environment-based configuration)
- **PyYAML** (dynamic `world.yaml` loading)
- **SQLite** via Python's built-in `sqlite3` (transactional session persistence)
- **Pytest** + **Ruff** (testing and linting)

## Architecture Overview

```text
config/world.yaml ──► world_loader.py (startup validation)
                              │
                              ▼
API (main.py) ──► GameService (service.py)
                      ├──► RuleEngine (engine.py)      [pure deterministic validation & state transitions]
                      └──► SessionStore (storage.py)   [atomic SQLite persistence per session_id]
```

- **Zero LLM authority over state:** All state transitions pass exclusively through `RuleEngine` and `GameService`.
- **Data-driven world:** Rooms, exits, locked doors, keys, items, item `use_effect` rules, shopkeeper stock/prices, starting state, and win conditions are loaded from `WORLD_CONFIG_PATH` (`config/world.yaml` by default).

## Available Endpoints (Stage 1)

- `GET /api/health` → `200 {"ok": true}`
- `POST /api/new` → `{"session_id": "..."}` → `200 {"state": {...}}` (creates or replaces a session)
- `POST /api/turn` → Foundation route: validates request (`400`), checks session (`404`), handles post-game turns (`200`), and returns `503` for active turns until Stage 2 LLM integration is added.

## Known Limitations (Stage 1)

- Natural-language parsing, AI narration, shopkeeper dialogue, and `MOCK_LLM=1` turn responses are not yet implemented (scheduled for Stage 2).
- Web UI and automated `make eval` harness are not yet implemented (scheduled for Stage 3).
- `config/world.yaml` is an 8-room, 12-item world built from the Candidate Brief PDF excerpt because no separate starter-kit ZIP was provided; any compliant `world.yaml` can be swapped in via `WORLD_CONFIG_PATH`.
