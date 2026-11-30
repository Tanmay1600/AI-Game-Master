# AI Game Master

A deterministic text-adventure game engine paired with a local OpenAI-compatible LLM parser and narrator, plus a React + Vite + Tailwind web UI. The LLM interprets natural-language commands and narrates outcomes, while Python code strictly enforces every game rule.

- **GitHub Repository:** https://github.com/Tanmay1600/AI-Game-Master
- **Demo Video:** [`demo/AI-Game-Master-Demo.mp4`](demo/AI-Game-Master-Demo.mp4)

## Deliverables & Documentation Index

| File | Description |
|---|---|
| [`BRIEF.md`](BRIEF.md) | Product brief (target users, fun/fairness, scope, next steps) |
| [`DECISIONS.md`](DECISIONS.md) | 9 key architectural decisions, alternatives, and trade-offs |
| [`AI_LOG.md`](AI_LOG.md) | AI tools used, representative prompts, mistakes caught, and time spent |
| [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md) | Architecture map, verified test/eval status, and commands |
| [`eval_results.json`](eval_results.json) | Measured evaluation results from `eval/run_eval.py` |
| [`demo/AI-Game-Master-Demo.mp4`](demo/AI-Game-Master-Demo.mp4) | Screen-recorded walkthrough with voiceover |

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

## Model & Environment Configuration (`.env.example`)

Copy `.env.example` to `.env` (do not commit `.env`). No paid or cloud API key is required.

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `8000` | FastAPI server bind address |
| `WORLD_CONFIG_PATH` | `config/world.yaml` | Dynamic world, items, shopkeeper, and rules YAML |
| `DATABASE_PATH` | `data/game_master.db` | SQLite session persistence database |
| `LOG_DIR` | `logs` | Per-turn JSONL observability logs (`turns.jsonl`) |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible chat-completions endpoint |
| `LLM_MODEL` | `qwen3:4b` | Model name sent to the endpoint |
| `LLM_API_KEY` | `none` | Local Ollama requires no real API key |
| `LLM_TIMEOUT_SECONDS` | `25` | HTTP timeout per model call (raise on CPU-only laptops) |
| `MOCK_LLM` | `1` | `1` = deterministic offline mode, `0` = live LLM |

### Running with Local Ollama
```bash
ollama pull qwen3:4b      # or qwen3:1.7b for CPU-only laptops
ollama serve
```
Set `MOCK_LLM=0` in `.env` (and `LLM_TIMEOUT_SECONDS=90` if running on CPU without GPU).

## Architecture Overview

```text
Player Input
   │
   ▼
React UI (frontend/) ──► FastAPI (main.py) ──► GameService (service.py)
                                                   │
   ├──► 1. TurnParser (parser.py)       [LLM Call 1: JSON mode + Pydantic validation + normalizer]
   ├──► 2. RuleEngine (engine.py)       [Pure Python: sequential execution, stops on 1st invalid]
   ├──► 3. SessionStore (storage.py)    [Atomic SQLite persistence per session_id]
   ├──► 4. TurnNarrator (narrator.py)   [LLM Call 2: in-world narration from ActionResults only]
   └──► 5. TurnLogger (turn_logger.py)  [JSONL trace: inputs, raw outputs, validations, timings]
```

- **Maximum 2 LLM calls per turn** (Parser + Narrator); zero LLM authority over state.
- **Prompt-injection resistance:** Player input is isolated inside `<player_input>` tags in the user message and validated strictly against the 8-action schema and `RuleEngine`.
- **Sequential multi-action safety:** Multi-action turns run in order and stop at the first invalid action without running subsequent actions.
- **Ambiguity & failure safety:** Clarifications (`needs_clarification=true`), `503` model timeouts/errors, and post-game turns never mutate persisted state.

## API Contract

- `GET /api/health` → `200 {"ok": true}`
- `GET /api/world` → World metadata (room names, item names, limits, starting intro, dynamic example commands)
- `POST /api/new` → `{"session_id": "..."}` → `200 {"state": {...}}`
- `POST /api/turn` → `{"session_id": "...", "input": "..."}` → `200 {"narration", "actions", "needs_clarification", "state"}`
  - `400 {"error": "..."}` for malformed JSON or missing required fields
  - `404 {"error": "..."}` for unknown `session_id`
  - `503 {"error": "..."}` for model timeout or unavailability (state unchanged)
  - `200` with `actions: []` for post-game turns (state unchanged)
- `GET /api/sessions` → List saved session IDs
- `GET /api/sessions/{session_id}` → Load session state (`404` if missing)
- `GET /api/sessions/{session_id}/debug` → Per-turn debug trace logs and chat history

## Tests, Linting & Evaluation

```powershell
.venv\Scripts\python -m pytest -v                  # or: make test
.venv\Scripts\python -m ruff check src tests eval   # or: make lint
.venv\Scripts\python eval/run_eval.py               # or: make eval
```

### Measured Evaluation Results (`eval_results.json`, `MOCK_LLM=1`)
- **Action accuracy:** `1.0` (100% across sample sessions)
- **Rule violations:** `0`
- **State match:** `1.0` (100%)
- **Walkthrough won:** `true`
- **Latency (incl. 60-turn stability session):** `p50 = 0.0372s`, `p90 = 0.0475s`, `early_avg = 0.0420s`, `late_avg = 0.0434s`

### Live Local Model Verification (`MOCK_LLM=0`, Ollama `qwen3:1.7b` on CPU)
- Verified end-to-end against `POST /api/turn` from `cellar` through `kitchen`, `hall`, `courtyard`, `shop` (selling `brass_lamp`, buying `iron_key` + `matches`), `tower_stairs`, and `lantern_room` to `status: "won"` (`beacon_lit: true`), with 0 rule violations.

### Failure Modes Found & Fixed
1. **Qwen3 thinking token truncation:** Ollama's `Qwen3 4B Thinking 2507` exhausted `max_tokens=400` in `message.reasoning`, leaving `message.content` empty. Fixed by raising `max_tokens` (`2048` parser / `1500` narrator) and enabling `response_format: {"type": "json_object"}` for parser calls.
2. **Small-model JSON & ID formatting quirks:** `qwen3:1.7b` occasionally produced trailing brackets, display names (`"brass key"` instead of `"brass_key"`), or direction keys (`{"east": ""}`). Fixed with JSON object extraction, GBNF `json_object` mode, and `_normalize_actions()` in `parser.py`.
3. **FastAPI `422` vs `400` contract mismatch:** Overrode `RequestValidationError` in `main.py` to return HTTP `400` with `{"error": "..."}`.
4. **Windows `TemporaryDirectory` file-lock error in `eval/run_eval.py`:** Fixed with `ignore_cleanup_errors=True`.

## Known Limitations
- `config/world.yaml`, `eval/sample_sessions.jsonl`, and `eval/walkthrough.txt` were authored from the Candidate Brief PDF excerpt because no separate starter-kit ZIP was provided; any compliant `world.yaml` can be swapped in via `WORLD_CONFIG_PATH`.
- `eval_results.json` reflects `MOCK_LLM=1` on Windows; live `qwen3:4b` inference on CPU-only laptops is slower than `LLM_TIMEOUT_SECONDS=25` (~60–120s/turn on CPU) and requires `qwen3:1.7b` or a GPU server.
- Optional "Could" items FR-16 (streaming narration) and FR-17 (`/hint` command) were omitted to focus on deterministic rule correctness, schema validation, and observability.

## Demo & UI Overview
- **UI Panels:** Play screen (scrolling story with newest messages at bottom, Enter-to-submit input, wall-clock thinking timer, clarification/rejected-action styling, error/retry banner, win/loss banner), Adventurer State panel (room, inventory capacity, health, coins, status), Save/Load/New Game controls with chat history restoration, and collapsible Debug trace panel.
- **Demo Video (<= 3 min):** Included at [`demo/AI-Game-Master-Demo.mp4`](demo/AI-Game-Master-Demo.mp4).
