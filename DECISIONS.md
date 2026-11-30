# Architectural Decisions Log

## 1. Strict Separation of Rule Engine from LLM
- **Choice:** Implement `RuleEngine` (`src/game_master/engine.py`) as a pure, synchronous Python module with zero LLM dependencies, orchestrated through `GameService` (`src/game_master/service.py`).
- **Alternatives Considered:** Using an LLM agent framework with tool-calling to mutate state directly, or validating state post-hoc after narration.
- **Why:** Guarantees 0 rule violations regardless of model output or prompt-injection attempts, and keeps every game invariant unit-testable in milliseconds without a running model.
- **Trade-offs:** Natural-language intents must first be mapped into the exact 8 `ActionType` schemas before `RuleEngine.execute_actions()` runs.

## 2. Dynamic World Configuration & Starter-Kit Assumptions
- **Choice:** Load all rooms, exits, locked doors, keys, items, `use_effect` rules, shopkeeper stock/prices, rule boundaries, starting state, and win conditions from `WORLD_CONFIG_PATH` (`config/world.yaml`) with startup validation in `world_loader.py`.
- **Alternatives Considered:** Hardcoding the PDF's excerpt rooms in Python or waiting for an external `world.yaml`.
- **Why:** No separate starter-kit ZIP or `RULES.md` was supplied alongside the Candidate Brief PDF. Authoring a complete 8-room, 12-item `config/world.yaml` around the PDF's excerpt allows full end-to-end testing while letting any compliant `world.yaml` be swapped in via `.env`.
- **Assumptions Documented:** Added a second locked door (`tower_stairs` -> `lantern_room` via `brass_key`) and two rooms (`pantry`, `courtyard`) to match the brief's "8 rooms, 12 items, 2 locked doors" spec, and modeled item consumption and health effects declaratively via `use_effect`.

## 3. SQLite Persistence via Standard-Library `sqlite3`
- **Choice:** Use Python's built-in `sqlite3` with JSON-serialized `GameSession` rows and explicit transaction context managers (`storage.py`).
- **Alternatives Considered:** SQLAlchemy ORM with normalized relational tables, or flat JSON files per session.
- **Why:** Requires zero external dependencies, guarantees atomic per-turn commits, and keeps the persistence layer simple to inspect and maintain.
- **Trade-offs:** Cross-session queries on nested fields are less direct than normalized SQL columns, which is unnecessary for single-session `session_id` lookups.

## 4. Per-Session Mutable World State Isolation
- **Choice:** Persist `SessionWorldState` (`room_items`, `unlocked_exits`, `shop_stock`) alongside `PlayerState` inside each `GameSession`, while exposing only `PlayerState` in the public API `state` field.
- **Alternatives Considered:** Mutating an in-memory `WorldConfig` singleton or persisting only `PlayerState`.
- **Why:** Prevents concurrent sessions from leaking picked-up items, unlocked doors, or shop inventory to one another, and ensures all world mutations survive server restarts.
- **Trade-offs:** Slightly larger JSON payload per session row, negligible for an 8-room, 12-item world.

## 5. Custom `RequestValidationError` Handler Returning HTTP 400
- **Choice:** Override FastAPI's default `422 Unprocessable Entity` validation response with `400 Bad Request` returning `{"error": "..."}` in `src/game_master/main.py`.
- **Alternatives Considered:** Leaving FastAPI's default `422` response.
- **Why:** Section 8 of the Candidate Brief explicitly requires `400 with { "error": "..." }` for malformed JSON or missing fields.

## 6. Two-Call Pipeline (Parser -> RuleEngine -> Narrator), JSON Mode & Normalization
- **Choice:** Limit each turn to at most two LLM calls: `TurnParser` (`parser.py`) uses `response_format: {"type": "json_object"}`, Pydantic `ParserOutputSchema` validation (with one repair retry), and data-driven `_normalize_actions()`; `TurnNarrator` (`narrator.py`) receives only validated `ActionResult`s.
- **Alternatives Considered:** Single-prompt parse-and-narrate, or unconstrained text generation parsed with regex.
- **Why:** Keeps narration strictly grounded in validated outcomes (rejected actions are never narrated as successes), eliminates JSON syntax errors on small models, normalizes minor display-name quirks (`"brass key"` -> `"brass_key"`) against `WorldConfig`, and isolates untrusted `<player_input>` from system rules.

## 7. Qwen3 Thinking Mode Handling (`max_tokens` Headroom + `<think>` Stripping)
- **Choice:** Configure `max_tokens=2048` (parser) and `1500` (narrator) and strip `<think>...</think>` blocks from `message.content` in `llm_client.py`.
- **Alternatives Considered:** Sending `reasoning_effort: "none"` or keeping `max_tokens=400`.
- **Why:** Verified against Ollama `v0.40.19` (`Qwen3 4B Thinking 2507`): `max_tokens=400` truncated mid-thought leaving `message.content` empty, and `reasoning_effort: "none"` leaked reasoning text into `message.content`. Default thinking with sufficient `max_tokens` lets Ollama isolate reasoning into `message.reasoning` and emit clean output in `message.content` (with `<think>` stripping as a fallback for other servers).

## 8. Compact State Summary Over Full Chat History
- **Choice:** Pass a compact current-room/inventory/exits/shopkeeper summary plus at most the last 2 player inputs to the parser instead of appending full turn-by-turn narration history.
- **Alternatives Considered:** Sending the entire conversation history on every turn.
- **Why:** Keeps prompt size and latency flat across 60+ turn sessions (`early_avg = 0.0420s`, `late_avg = 0.0434s` in mock eval) and prevents small 1.7B/4B models from drifting on stale context.

## 9. `MOCK_LLM=1` Mode & Data-Driven React + Vite + Tailwind UI
- **Choice:** Provide deterministic rule-based `MOCK_LLM=1` parsing/narration and serve a React + Vite + Tailwind SPA from FastAPI at `/`, fetching initial room intros and dynamic example commands from `/api/world` and restoring saved session chat history from `/api/sessions/{id}/debug`.
- **Alternatives Considered:** Server-rendered HTML templates or requiring a running Ollama instance for UI and eval checks.
- **Why:** Enables instant offline testing and evaluation while keeping every UI label, intro, example command, and state value driven by backend APIs.
