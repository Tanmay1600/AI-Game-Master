# Product Brief — AI Game Master

## Who the Player Is
1. **The Player:** A fan of classic text adventures (like *Zork*) who wants to type natural, multi-step plain-English commands (*"grab the oil lamp and go upstairs"*, *"buy matches from Marlo"*) without memorizing rigid verb-noun syntax.
2. **The Developer / Evaluator:** Someone verifying an AI system in production who needs transparent observability into how commands were parsed, why each action succeeded or failed, and mathematical confidence that no rule can ever be bypassed.

## What Makes the Game Fun
- **Natural-language freedom:** Players express multi-step intentions in one sentence and receive atmospheric, in-world narration.
- **A reactive, persistent world:** An 8-room, 12-item map with locked doors, consumable items, health hazards, and a cheerful, no-discounts shopkeeper (Marlo) whose stock and coins persist across turns.
- **Immersion on failure:** Invalid moves (*"The iron door is locked"*) and ambiguous commands (*needs_clarification*) are handled naturally in-story rather than with raw errors or silent bad guesses.

## What Makes the Game Fair
- **100% deterministic rule enforcement:** Every move, pickup/drop, key unlock, health delta, trade, and win/loss check runs exclusively in Python (`RuleEngine`) against `config/world.yaml`.
- **Item conservation & strict bounds:** Every item exists in exactly one place (room, player inventory, or shop stock) unless consumed by rule; inventory capacity (`5`), health (`0–10`), and coins (`>= 0`) are strictly enforced.
- **Sequential multi-action safety:** Multi-action turns execute in order and stop immediately at the first invalid action, preserving earlier valid steps without executing later ones.
- **Zero mutation on failure:** Ambiguous clarifications, LLM timeouts/errors (`503`), and post-game inputs never mutate persisted SQLite state.

## What Was Built
- **Dynamic World & Persistence:** Startup-validated YAML loader (`world_loader.py`) and atomic SQLite `SessionStore` (`storage.py`) supporting independent concurrent sessions.
- **Deterministic Engine & FastAPI API:** `RuleEngine` (`engine.py`) for all 8 actions (`move`, `take`, `drop`, `use`, `talk`, `trade`, `look`, `inventory`), plus `GET /api/health`, `POST /api/new`, `POST /api/turn`, `GET /api/world`, and `/api/sessions*`.
- **Two-Call LLM Pipeline:** OpenAI-compatible `LLMClient` (`llm_client.py`) supporting local Ollama (`qwen3:4b`) and `MOCK_LLM=1`, strict JSON `Parser` (`parser.py`), grounded `Narrator` (`narrator.py`), and JSONL `TurnLogger` (`turn_logger.py`).
- **Web UI & Eval Suite:** React + Vite + Tailwind UI (`frontend/`) with story pane, Enter-to-submit input, live state panel, New/Save/Load controls, error/retry UI, win/loss overlay, and Debug trace toggle, backed by 34 tests and `eval/run_eval.py`.

## What Was Cut and Why
- **Streaming narration (FR-16) and `/hint` command (FR-17):** Cut to keep the architecture focused on the core "Must" and "Should" requirements (0 rule violations, strict schema validation, 60-turn stability, and clean debug observability) within the 8–10 hour target.
- **Non-goals respected:** No graphics, sound, combat, accounts, or cloud deployment.

## What I'd Do Next
- Add Server-Sent Events (SSE) streaming for narrator responses to improve perceived latency on CPU-only `qwen3:4b` laptops.
- Expand `eval/sample_sessions.jsonl` with adversarial prompt-injection and edge-case phrasing benchmarks run directly against live `qwen3:4b`.
