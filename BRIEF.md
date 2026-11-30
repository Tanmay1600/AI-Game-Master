# Product Brief — AI Game Master

## Who the Player Is
1. **The Player:** Enjoys classic text adventures (such as *Zork*) and wants to type natural, multi-step plain-English commands (*"grab the oil lamp and go up"*, *"buy matches from marlo"*) without memorizing rigid command syntax.
2. **The Developer / Evaluator:** Needs transparent observability into how natural-language commands are parsed, why each action was accepted or rejected, turn-by-turn timings, and guarantees that no game rule can be bypassed by prompt injection or model hallucinations.

## What Makes the Game Fun
- **Natural-language freedom:** Players issue single or multi-step commands in plain English and receive concise, in-world narration.
- **Persistent world state:** An 8-room, 12-item world with locked doors, consumable items, health effects, and a persistent shopkeeper (Marlo) whose stock and coin transactions carry across turns.
- **In-world failure & clarification:** Rejected actions (*door_locked*, *insufficient_coins*, *inventory_full*) are explained in character rather than surfacing raw error codes, and ambiguous inputs trigger clarifying questions instead of silent wrong guesses.

## What Makes the Game Fair
- **Deterministic rule enforcement:** Every move, pickup, drop, key unlock, item effect, trade, health bound (`0–10`), coin bound (`>= 0`), and win/loss check runs exclusively in Python (`RuleEngine`) against `config/world.yaml`.
- **Item conservation:** Every item exists in one place at a time (a room, player inventory, or shopkeeper stock) unless explicitly consumed by a configured `use_effect`.
- **Sequential multi-action safety:** Multi-action turns execute in order and stop immediately at the first invalid action, preserving prior valid steps without executing later ones.
- **No mutation on failure:** Clarifications (`needs_clarification=true`), `503` model timeouts/errors, and post-game turns never alter persisted SQLite state.

## What Was Built
- **Dynamic World & Persistence:** Startup-validated YAML loader (`world_loader.py`) and transactional SQLite `SessionStore` (`storage.py`) supporting independent concurrent sessions.
- **Deterministic Engine & FastAPI API:** `RuleEngine` (`engine.py`) implementing all 8 actions (`move`, `take`, `drop`, `use`, `talk`, `trade`, `look`, `inventory`), plus `GET /api/health`, `GET /api/world`, `POST /api/new`, `POST /api/turn`, and `/api/sessions*`.
- **Two-Call LLM Pipeline:** OpenAI-compatible `LLMClient` (`llm_client.py`) supporting local Ollama (`qwen3:4b` / `qwen3:1.7b`) and `MOCK_LLM=1`, strict JSON `TurnParser` (`parser.py`) with `json_object` mode and data-driven action normalization, grounded `TurnNarrator` (`narrator.py`), and JSONL `TurnLogger` (`turn_logger.py`).
- **React Web UI & Evaluation:** React + Vite + Tailwind SPA (`frontend/src/App.jsx`) with story chat, Enter-to-submit input, live state panel, New/Save/Load session controls (with chat history restoration), wall-clock thinking timer, error/retry UI, win/loss banner, and Debug trace toggle, backed by 34 tests and `eval/run_eval.py`.

## What Was Cut and Why
- **Streaming narration (FR-16) and `/hint` command (FR-17):** Excluded as optional "Could" features to prioritize deterministic rule coverage, strict schema validation, 60-turn prompt stability, and debug observability.
- **Non-goals respected:** No graphics, sound, combat, user accounts, or cloud deployment.

## What to Do Next
- Add Server-Sent Events (SSE) streaming for narrator output to reduce perceived wait time on CPU-only hardware.
- Run `eval/run_eval.py` against GPU-hosted `qwen3:4b` with expanded adversarial prompt-injection and ambiguous-input test suites.
