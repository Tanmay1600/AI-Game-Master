# Architectural Decisions Log

## 1. Strict Separation of Rule Engine from LLM
- **Choice:** Implement `RuleEngine` (`src/game_master/engine.py`) as a pure, synchronous Python module with zero LLM dependencies, orchestrated via `GameService`.
- **Alternatives Considered:** Letting an LLM agent framework manage state via tool-calling, or validating state post-hoc after narration.
- **Why:** Guarantees 0 rule violations regardless of model output and allows every game invariant to be unit-tested in milliseconds without a running model.

## 2. Dynamic World Configuration & Missing Starter-Kit Assumptions
- **Choice:** Load all rooms, items, `use_effect` rules, shopkeeper stock/prices, rule bounds, and win conditions from `WORLD_CONFIG_PATH` (`config/world.yaml`) with startup cross-reference validation in `world_loader.py`.
- **Alternatives Considered:** Hardcoding the PDF's excerpt rooms or waiting for an external `world.yaml`.
- **Why:** No separate starter-kit ZIP or `RULES.md` was supplied with the Candidate Brief PDF. Authoring a complete 8-room, 12-item `config/world.yaml` around the PDF's excerpt enables full end-to-end testing while allowing any compliant `world.yaml` to be swapped in via `.env`.
- **Assumptions Documented:** Added a 2nd locked door (`tower_stairs` -> `lantern_room` via `brass_key`) and 2 rooms (`pantry`, `courtyard`) to match the PDF's "8 rooms, 12 items, 2 locked doors" specification, and modeled item consumption/health effects declaratively via `use_effect`.

## 3. SQLite Persistence via Standard-Library `sqlite3`
- **Choice:** Use Python's built-in `sqlite3` with JSON-serialized `GameSession` rows and explicit transaction context managers.
- **Alternatives Considered:** SQLAlchemy ORM with normalized relational tables, or flat JSON files per session.
- **Why:** Zero extra dependencies, atomic per-turn commits, and straightforward inspection.

## 4. Per-Session Mutable World State Isolation
- **Choice:** Persist `SessionWorldState` (`room_items`, `unlocked_exits`, `shop_stock`) alongside `PlayerState` in each `GameSession`, while returning only `PlayerState` in the public API `state` field.
- **Alternatives Considered:** Mutating an in-memory `WorldConfig` singleton or storing only `PlayerState`.
- **Why:** Prevents independent sessions from leaking picked-up items, unlocked doors, or shop stock to each other and preserves all mutations across restarts.

## 5. Custom `RequestValidationError` Handler Returning HTTP 400
- **Choice:** Override FastAPI's default `422 Unprocessable Entity` validation response with `400 Bad Request` returning `{"error": "..."}`.
- **Alternatives Considered:** Leaving FastAPI's default `422` response.
- **Why:** Section 8 of the Candidate Brief explicitly specifies `400 with { "error": "..." }` for malformed JSON or missing fields.

## 6. Two-Call Pipeline (Parser -> RuleEngine -> Narrator), JSON Mode & Normalization
- **Choice:** Cap turns at two LLM calls: `TurnParser` (`parser.py`) uses `response_format: {"type": "json_object"}` and Pydantic validation (with one repair retry and data-driven `_normalize_actions()`), and `TurnNarrator` (`narrator.py`) receives only validated `ActionResult`s.
- **Alternatives Considered:** Single-prompt parse+narrate, or unconstrained text output with regex parsing.
- **Why:** Keeps narration strictly truthful to engine results, eliminates JSON syntax errors on small models, normalizes display names (`"brass key"` -> `"brass_key"`) without hardcoding, and isolates untrusted `<player_input>` from system instructions.

## 7. Qwen3 Thinking Mode Handling (`max_tokens` Headroom + `<think>` Stripping)
- **Choice:** Provide `max_tokens=2048` (parser) and `1500` (narrator) and strip `<think>...</think>` blocks from `message.content` in `llm_client.py`.
- **Alternatives Considered:** Passing `reasoning_effort: "none"` or keeping `max_tokens=400`.
- **Why:** On Ollama `v0.40.19` (`Qwen3 4B Thinking 2507`), `max_tokens=400` truncated mid-thought leaving `message.content` empty, while `reasoning_effort: "none"` leaked reasoning text into `message.content`. Default thinking with sufficient `max_tokens` isolates reasoning into `message.reasoning` and outputs clean content in `message.content` (with `<think>` stripping as a fallback for other servers).

## 8. Compact State Summary Over Full Chat History
- **Choice:** Send a compact current-room/inventory/exits/shopkeeper summary plus at most the last 2 player inputs to the parser instead of growing full conversation history.
- **Alternatives Considered:** Appending full turn-by-turn narration history to every prompt.
- **Why:** Keeps prompt size and turn latency flat over 60+ turn sessions (`early_avg = 0.0420s`, `late_avg = 0.0434s` in eval) and avoids confusing small 1.7B/4B models with stale context.

## 9. `MOCK_LLM=1` Mode & Data-Driven React + Vite + Tailwind UI
- **Choice:** Implement deterministic `MOCK_LLM=1` parsing/narration and serve a React + Vite + Tailwind SPA from FastAPI at `/`, fetching initial room intros and example commands from `/api/world` and restoring saved session chat history from `/api/sessions/{id}/debug`.
- **Alternatives Considered:** Server-rendered HTML templates or requiring a live Ollama instance for all runs.
- **Why:** Allows instant offline testing and evaluation while keeping every UI label, intro, example command, and state value driven by backend APIs.
