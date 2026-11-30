# AI Game Master

A deterministic text-adventure game engine paired with a local OpenAI-compatible LLM parser & narrator and a React + Vite + Tailwind UI, ensuring game rules can never be broken.

> **Status:** Complete (Backend Foundation, LLM Parser & Narrator, React UI, Turn Logging, Evaluation Harness, and Packaging).

## Setup & Run (5 Commands or Fewer)

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
cd frontend && npm install && npm run build && cd ..
.venv\Scripts\python -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000
```

Or with `make` (Linux/macOS/Git Bash):

```bash
make build-ui
make run
```

Open **http://localhost:8000** in Chrome or Firefox.

## Configuration (`.env`)

Copy `.env.example` to `.env` (never commit `.env`):

- `APP_HOST` / `APP_PORT` — Server bind address (`0.0.0.0:8000`)
- `WORLD_CONFIG_PATH` — Path to world YAML (`config/world.yaml`)
- `DATABASE_PATH` — SQLite DB path (`data/game_master.db`)
- `LOG_DIR` — Per-turn JSONL log directory (`logs`)
- `LLM_BASE_URL` — OpenAI-compatible endpoint (`http://localhost:11434/v1` for local Ollama)
- `LLM_MODEL` — Model name (`qwen3:4b`)
- `LLM_API_KEY` — API key (`none` for local Ollama)
- `LLM_TIMEOUT_SECONDS` — Request timeout (`25`)
- `MOCK_LLM` — `1` for offline deterministic mock mode (no model required), `0` for live Ollama/OpenAI-compatible LLM

### Using Local Ollama

```bash
ollama pull qwen3:4b
ollama serve
```

Set `MOCK_LLM=0` in `.env` and start the server.

## Architecture

```text
config/world.yaml ──► world_loader.py (startup validation)
                              │
                              ▼
React UI (frontend/) ──► FastAPI (main.py) ──► GameService (service.py)
                                                 ├──► Parser (parser.py)       [LLM call 1 + schema validation]
                                                 ├──► RuleEngine (engine.py)   [deterministic state & rules]
                                                 ├──► Narrator (narrator.py)   [LLM call 2, grounded in results]
                                                 ├──► SessionStore (storage.py)[atomic SQLite persistence]
                                                 └──► TurnLogger (turn_logger.py) [JSONL observability]
```

- **Max 2 LLM calls per turn** (Parser + Narrator); zero LLM authority over game state.
- **Prompt-injection resistance:** Player input is passed strictly as user content; system prompts and rule validation cannot be overridden.
- **Sequential multi-action safety:** Actions execute in order and stop at the first invalid action without executing subsequent actions.

## API Endpoints

- `GET /api/health` → `200 {"ok": true}`
- `GET /api/world` → World metadata (room names, item names, limits, starting intro)
- `POST /api/new` → `{"session_id": "..."}` → `200 {"state": {...}}`
- `POST /api/turn` → `{"session_id": "...", "input": "..."}` → `200 {"narration", "actions", "state", "needs_clarification", "debug"}` (`400` malformed, `404` unknown session, `503` LLM unavailable/timeout with no state mutation)
- `GET /api/sessions` → List saved session IDs
- `GET /api/sessions/{session_id}` → Load session state (`404` if missing)
- `GET /api/sessions/{session_id}/debug` → Per-turn debug trace logs

## Tests, Linting & Evaluation

```powershell
.venv\Scripts\python -m pytest -v          # or: make test
.venv\Scripts\python -m ruff check src tests eval   # or: make lint
.venv\Scripts\python eval/run_eval.py       # or: make eval
```

Evaluation runs sample sessions, a full winning walkthrough, and a 60-turn stability session, writing metrics to `eval_results.json`.

## Demo Flow (<= 3 Minutes)

1. Start server in `MOCK_LLM=1` (or with Ollama `qwen3:4b` running) and open `http://localhost:8000`.
2. Show first-load intro, example commands, and persistent state panel.
3. Run multi-action command (e.g. `"take oil lamp and go up"`), inspect narration + updated inventory/room.
4. Trigger an invalid action (e.g. `"go up"` at locked door without key) and a clarification (ambiguous input) — verify no invalid state mutation.
5. Visit Marlo's shop, talk, buy `matches` (`trade`), and complete the winning path (`beacon_lit` in `lantern_room`).
6. Toggle **Debug** panel to inspect raw model output, parsed actions, validation reasons, and timings, plus Save/Load session persistence.

## Known Limitations

- `config/world.yaml` was authored from the Candidate Brief PDF excerpt (8 rooms, 12 items, 2 locked doors, 1 shopkeeper) since no separate starter-kit ZIP was provided.
- `eval_results.json` committed in this repo was measured in `MOCK_LLM=1` mode on Windows; live `qwen3:4b` accuracy/latency depends on local Ollama hardware.
