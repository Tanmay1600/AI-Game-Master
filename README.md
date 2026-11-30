# AI Game Master

A deterministic text-adventure game engine paired with a local OpenAI-compatible LLM parser and narrator, plus a React + Vite + Tailwind web UI. The LLM interprets natural-language commands and narrates outcomes, while Python code strictly enforces every game rule.

## Setup & Run (5 Commands or Fewer)

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
cd frontend && npm install && npm run build && cd ..
.venv\Scripts\python -m uvicorn game_master.main:app --host 0.0.0.0 --port 8000
```

### Linux / macOS / Git Bash (`Makefile`)
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
make build-ui
make run
```

Open **http://localhost:8000** in Chrome or Firefox.

> **No API Key Required:** By default, `MOCK_LLM=1` runs the full app offline with zero external dependencies. For live LLM gameplay, use local **Ollama** (`LLM_API_KEY=none`):
> ```bash
> ollama pull qwen3:4b
> ollama serve
> ```
> Then copy `.env.example` to `.env` and set `MOCK_LLM=0`.

## Configuration (`.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `8000` | FastAPI server bind address |
| `WORLD_CONFIG_PATH` | `config/world.yaml` | Dynamic world, items, shopkeeper, and rules config |
| `DATABASE_PATH` | `data/game_master.db` | SQLite session persistence database |
| `LOG_DIR` | `logs` | Per-turn JSONL observability logs |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible chat-completions endpoint (Ollama) |
| `LLM_MODEL` | `qwen3:4b` | Model name sent to the endpoint |
| `LLM_API_KEY` | `none` | Local Ollama requires no real key |
| `LLM_TIMEOUT_SECONDS` | `25` | Timeout per model request |
| `MOCK_LLM` | `1` | `1` = deterministic offline mode, `0` = live LLM |

## Architecture Overview

```text
Player Input
   │
   ▼
React UI (frontend/) ──► FastAPI (main.py) ──► GameService (service.py)
                                                   │
   ┌───────────────────────────────────────────────┘
   ├──► 1. Parser (parser.py)         [LLM Call 1: natural language -> JSON actions + schema check/retry]
   ├──► 2. RuleEngine (engine.py)     [Pure Python: validates & executes sequentially, stops on 1st invalid]
   ├──► 3. SessionStore (storage.py)  [Atomic SQLite persistence per session_id]
   ├──► 4. Narrator (narrator.py)     [LLM Call 2: in-world story grounded strictly in ActionResults]
   └──► 5. TurnLogger (turn_logger.py)[JSONL trace: inputs, raw outputs, validations, timings]
```

- **Max 2 LLM calls per turn** (Parser + Narrator); the model has zero authority over state.
- **Prompt-injection resistance:** Player text is isolated in the user message and never overrides system rules or schemas.
- **Sequential safety:** Multi-action turns stop at the first invalid action; ambiguous inputs trigger `needs_clarification: true` with no state mutation.

## API Endpoints

- `GET /api/health` → `200 {"ok": true}`
- `POST /api/new` → `{"session_id": "..."}` → `200 {"state": {...}}`
- `POST /api/turn` → `{"session_id": "...", "input": "..."}` → `200 {"narration", "actions", "needs_clarification", "state", "debug"}` (`400` malformed JSON/missing fields, `404` unknown session, `503` LLM unavailable/timeout with no state mutation)
- `GET /api/world`, `GET /api/sessions`, `GET /api/sessions/{session_id}`, `GET /api/sessions/{session_id}/debug`

## Tests, Linting & Evaluation Findings

```powershell
.venv\Scripts\python -m pytest -v                 # or: make test
.venv\Scripts\python -m ruff check src tests eval  # or: make lint
.venv\Scripts\python eval/run_eval.py              # or: make eval
```

### Measured Evaluation Results (`eval_results.json`, `MOCK_LLM=1`)
- **Action accuracy:** `1.0` (100% across sample sessions)
- **Rule violations:** `0`
- **State match:** `1.0` (100%)
- **Walkthrough won:** `true`
- **Latency (incl. 60-turn stability session):** `p50 = 0.0372s`, `p90 = 0.0475s`, `early_avg = 0.0420s`, `late_avg = 0.0434s` (flat latency across 60 turns due to compact state summary rather than full chat history)

### Failure Modes Found & Fixed During Development
1. **Malformed/thinking-wrapped JSON from small models:** Fixed via `<think>...</think>` stripping, JSON fence extraction, Pydantic schema validation, and a 1-shot repair retry.
2. **FastAPI `422` vs `400` contract mismatch:** Added custom `RequestValidationError` handler returning HTTP `400` with `{"error": "..."}`.
3. **Windows `TemporaryDirectory` file-lock error in `eval/run_eval.py`:** Fixed with `ignore_cleanup_errors=True` so SQLite handle release never crashes cleanup.

## Known Limitations
- `config/world.yaml`, `eval/sample_sessions.jsonl`, and `eval/walkthrough.txt` were authored from the Candidate Brief PDF excerpt because no separate starter-kit ZIP was provided; any compliant `world.yaml` can be swapped in via `WORLD_CONFIG_PATH`.
- `eval_results.json` reflects `MOCK_LLM=1` on Windows; live `qwen3:4b` accuracy and latency depend on local Ollama hardware.
- Streaming narration (FR-16) and `/hint` (FR-17) were scoped out to prioritize rock-solid rule enforcement, schema validation, and debug observability.

## Screenshots & Demo Video
- **Demo Video (<= 3 min):** _[Add unlisted YouTube or Google Drive link before final upload]_
- **UI Screenshots:** _[Capture 2–3 screenshots of Play screen, Shopkeeper/Debug panel, and Win state when recording the demo]_
