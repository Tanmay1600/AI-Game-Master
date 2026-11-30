# Architectural Decisions Log

## 1. Strict Separation of Rule Engine from LLM
- **Choice:** Implement `RuleEngine` (`src/game_master/engine.py`) as a pure, synchronous Python module with zero LLM dependencies, orchestrated via `GameService`.
- **Alternatives Considered:** Letting an LLM agent framework manage state via tool-calling, or validating state post-hoc after narration.
- **Why:** The brief requires 0 rule violations regardless of model output. Isolating rules in pure Python makes every invariant unit-testable in milliseconds without a running model.

## 2. Dynamic World Configuration & Missing Starter-Kit Assumptions
- **Choice:** Load all rooms, items, `use_effect` rules, shopkeeper stock/prices, rule bounds, and win conditions from `WORLD_CONFIG_PATH` (`config/world.yaml`) with strict startup validation in `world_loader.py`.
- **Alternatives Considered:** Hardcoding the PDF's excerpt rooms or waiting for an external `world.yaml`.
- **Why:** No separate starter-kit ZIP or `RULES.md` was provided alongside the Candidate Brief PDF. Building a complete 8-room, 12-item `config/world.yaml` around the PDF's excerpt lets us test the full game end-to-end while allowing any official `world.yaml` to be swapped in via `.env`.
- **Assumptions Documented:** Added a 2nd locked door (`tower_stairs` -> `lantern_room` via `brass_key`) and 2 rooms (`pantry`, `courtyard`) to match the PDF's "8 rooms, 12 items, 2 locked doors" spec, and modeled item consumption/health effects declaratively via `use_effect`.

## 3. SQLite Persistence via Standard-Library `sqlite3`
- **Choice:** Use Python's built-in `sqlite3` with JSON-serialized `GameSession` rows and explicit transaction context managers.
- **Alternatives Considered:** SQLAlchemy ORM with normalized tables, or flat JSON files per session.
- **Why:** Zero external dependencies, atomic per-turn commits, and easy to inspect and explain.

## 4. Per-Session Mutable World State Isolation
- **Choice:** Persist `SessionWorldState` (`room_items`, `unlocked_exits`, `shop_stock`) alongside `PlayerState` in each `GameSession`, while returning only `PlayerState` in the public API `state` field.
- **Alternatives Considered:** Mutating an in-memory `WorldConfig` singleton or storing only `PlayerState`.
- **Why:** Independent sessions (`g1`, `g2`) must never leak picked-up items, unlocked doors, or shop stock to one another, and all mutations survive server restarts.

## 5. Custom `RequestValidationError` Handler Returning HTTP 400
- **Choice:** Override FastAPI's default `422 Unprocessable Entity` validation response with `400 Bad Request` returning `{"error": "..."}`.
- **Alternatives Considered:** Leaving FastAPI's default `422` response.
- **Why:** Section 8 of the Candidate Brief explicitly specifies `400 with { "error": "..." }` for malformed JSON or missing fields.

## 6. Two-Call Pipeline (Parser -> RuleEngine -> Narrator) & Schema Repair
- **Choice:** Use at most two LLM calls per turn: `Parser` (`parser.py`) outputs strict JSON (`actions` + `needs_clarification`), validated by Pydantic with one repair retry on malformed JSON; `Narrator` (`narrator.py`) receives only the validated `ActionResult` list.
- **Alternatives Considered:** Single-prompt parse+narrate, or multi-step agent loops.
- **Why:** Keeps latency bounded (max 2 calls), prevents the narrator from hallucinating rejected actions as successes, and isolates prompt injection inside the parser's user message.

## 7. Qwen3 `<think>` Tag Stripping
- **Choice:** Strip `<think>...</think>` blocks from raw model responses in `llm_client.py` before JSON extraction and narration, rather than relying solely on model-specific disable flags.
- **Alternatives Considered:** Passing Ollama-specific `think: false` parameters or `/no_think` prompt suffixes alone.
- **Why:** Stripping `<think>` blocks works uniformly across Ollama, llama.cpp, and any OpenAI-compatible server without depending on provider-specific API extensions.

## 8. Compact State Summary Over Full Chat History
- **Choice:** Send a compact current-room/inventory/exits/shopkeeper state summary (plus only the immediate turn context) to the parser and narrator instead of growing chat history.
- **Alternatives Considered:** Appending every prior turn's full narration and user input to the prompt.
- **Why:** Keeps prompt size and latency flat over 60+ turn sessions (`early_avg = 0.0420s`, `late_avg = 0.0434s` in eval) and prevents small 4B models from getting confused by stale history.

## 9. Deterministic `MOCK_LLM=1` Mode & React + Vite + Tailwind UI
- **Choice:** Provide a rule-based mock parser/narrator when `MOCK_LLM=1` and serve a built React + Vite + Tailwind SPA directly from FastAPI at `/`.
- **Alternatives Considered:** Requiring a live Ollama server for all UI/eval runs, or server-rendered HTML templates.
- **Why:** Reviewers can test the full UI and `make eval` immediately with zero model setup, while all UI state remains 100% driven by real `/api/*` backend responses.
