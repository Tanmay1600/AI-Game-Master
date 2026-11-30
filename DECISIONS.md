# Architectural Decisions Log

## 1. Strict Separation of Rule Engine from LLM
- **Decision:** Implement `RuleEngine` (`src/game_master/engine.py`) as a pure, synchronous Python module with zero LLM dependencies, orchestrated via `GameService`.
- **Alternatives Considered:** Letting an LLM agent framework manage state via tool-calling or validating state post-hoc after narration.
- **Why:** The brief requires 0 rule violations regardless of model output. Isolating rules in pure Python makes every invariant unit-testable in milliseconds without a running model.
- **Trade-offs:** Stage 2 must map natural-language intents into the exact 8 `ActionType` schemas before calling `GameService.apply_actions`.

## 2. Dynamic World Configuration & Missing Starter-Kit Assumptions
- **Decision:** Load all rooms, items, `use_effect` rules, shopkeeper stock/prices, rule bounds, and win conditions from `WORLD_CONFIG_PATH` (`config/world.yaml`) with strict startup validation in `world_loader.py`.
- **Alternatives Considered:** Hardcoding the PDF's excerpt rooms or waiting for an external `world.yaml`.
- **Why:** No separate starter-kit ZIP or `RULES.md` was provided alongside the Candidate Brief PDF. Building a complete 8-room, 12-item `config/world.yaml` around the PDF's excerpt (`cellar`, `kitchen`, `hall`, `shop`, `marlo`, `iron_key`, `oil_lamp`, `brass_lamp`, `matches`, `lantern_room`, `beacon_lit`) lets us test the full game end-to-end while allowing any official `world.yaml` to be plugged in via env var.
- **Assumptions Documented:**
  - Added 2nd locked door (`tower_stairs` -> `lantern_room` via `brass_key`) and 2 additional rooms (`pantry`, `courtyard`) to match the PDF's "8 rooms, 12 items, 2 locked doors" specification.
  - Modeled item consumption and health effects (`bread`, `herb_tea`, `bitter_berries`, `matches`) declaratively via `use_effect` in `world.yaml` instead of hardcoding item IDs in Python.
- **Trade-offs:** Any custom `world.yaml` with different rule semantics would extend the declarative `use_effect` schema rather than adding item-specific `if/elif` branches.

## 3. SQLite via Standard-Library `sqlite3`
- **Decision:** Use Python's built-in `sqlite3` module with JSON-serialized `GameSession` rows and explicit transaction context managers (`with self._connect() as conn:`).
- **Alternatives Considered:** SQLAlchemy ORM with normalized relational tables for rooms/inventories, or flat JSON files per session.
- **Why:** `sqlite3` requires zero external dependencies, avoids ORM boilerplate, guarantees atomic per-turn commits, and keeps the codebase small and easy to explain in Round 2.
- **Trade-offs:** Querying across internal fields (e.g., all players in a specific room) would require SQLite JSON1 functions or schema normalization later, which is unnecessary for single-session lookups by `session_id`.

## 4. Per-Session Mutable World State Isolation
- **Decision:** Persist `SessionWorldState` (`room_items`, `unlocked_exits`, `shop_stock`) alongside `PlayerState` inside each `GameSession`, while returning only `PlayerState` in the public API `state` field.
- **Alternatives Considered:** Mutating an in-memory `WorldConfig` singleton or storing only `PlayerState`.
- **Why:** Multiple independent sessions (`g1`, `g2`) must not leak picked-up items, unlocked doors, or bought shop stock to one another, and all world mutations must survive app restarts.
- **Trade-offs:** Slightly larger JSON payload per session in SQLite, negligible for an 8-room, 12-item world.

## 5. Custom `RequestValidationError` Handler Returning HTTP 400
- **Decision:** Override FastAPI's default `422 Unprocessable Entity` validation response with a `400 Bad Request` returning `{"error": "..."}`.
- **Alternatives Considered:** Leaving FastAPI's default `422` response.
- **Why:** Section 8 of the Candidate Brief explicitly specifies `400 with { "error": "..." }` for malformed JSON or missing fields.
- **Trade-offs:** Slightly less verbose field-level Pydantic error detail in the HTTP response body, keeping the error contract clean and compliant.

## 6. Two-Call LLM Pipeline (Parser + Narrator) & Mock Mode
- **Decision:** Split turn processing into two bounded LLM calls (`Parser` -> `RuleEngine` -> `Narrator`) with strict Pydantic validation, `<think>` tag stripping, one repair retry on malformed JSON, and `MOCK_LLM=1` deterministic fallback.
- **Why:** Guarantees at most 2 LLM calls per turn, prevents prompt injection from altering state, and allows full offline testing and evaluation without a running Ollama instance.

## 7. Frontend Architecture (React + Vite + Tailwind)
- **Decision:** Build a single-page React + Vite + Tailwind app in `frontend/` served statically by FastAPI from `frontend/dist` (or via Vite dev server in development).
- **Why:** Zero hardcoded game state on the client—all room names, intros, inventory limits, turns, sessions, and debug traces are fetched from `/api/world`, `/api/new`, `/api/turn`, and `/api/sessions*`.
