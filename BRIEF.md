# Product Brief — AI Game Master

## Who the Player Is
There are two users:
1. **The Player:** Someone who enjoys classic text adventures (like *Zork*) and wants to type natural-language commands ("grab the lamp", "head upstairs", "buy the matches") without memorizing rigid parser syntax.
2. **The Developer / Evaluator:** Needs full visibility into how commands are parsed, why each action was accepted or rejected by the engine, and confidence that no rule can ever be bypassed.

## What Makes the Game Fun
- Natural-language freedom: players express multi-step intentions in plain English rather than strict verb-noun commands.
- A living world: locked doors, consumable items, health hazards, a persistent shopkeeper (Marlo) with real inventory and pricing, and a clear goal (lighting the ancient beacon in `lantern_room`).
- Immersive feedback (Stage 2+): in-world narration that reflects exactly what happened, including in-story explanations when an action is rejected.

## What Makes the Game Fair
- **Deterministic rule enforcement:** Every move, item pickup/drop, key unlock, health change, coin transaction, and win/loss check is enforced in Python (`RuleEngine`) against `world.yaml`.
- **Item conservation:** Every item exists in exactly one place (a room, player inventory, or shopkeeper stock) unless explicitly consumed by a configured rule.
- **Sequential multi-action safety:** Multi-action turns run in order and stop at the first invalid action, preserving earlier valid actions without executing later ones.
- **Atomic persistence:** Sessions are saved in SQLite transactions so a failed turn or server restart never leaves half-applied state.

## What Has Been Built (Stage 1)
- Dynamic YAML world loader with startup cross-reference and conservation validation (`world_loader.py`).
- Transactional SQLite session persistence supporting multiple independent sessions (`storage.py`).
- Complete deterministic `RuleEngine` covering all 8 required actions (`move`, `take`, `drop`, `use`, `talk`, `trade`, `look`, `inventory`), capacity/health/coin bounds, and win/loss detection (`engine.py`).
- FastAPI foundation endpoints (`GET /api/health`, `POST /api/new`, and `POST /api/turn` contract validation) with 28 passing unit/integration tests.

## What Was Deliberately Excluded (Stage 1 Scope)
- LLM integration, natural-language parsing, and narration (Stage 2).
- Web UI, debug panel, and `make eval` harness (Stage 3).
- Non-goals from the brief: graphics, sound, combat, multiplayer, accounts, or cloud deployment.

## Future Improvements (Stages 2 & 3)
- Stage 2: Connect OpenAI-compatible `qwen3:4b` (and `MOCK_LLM=1` mode) via a two-step Parser → RuleEngine → Narrator pipeline with strict schema validation and timeouts.
- Stage 3: Build the Play/State/Debug web UI, implement `make eval`, run a 60-turn stability test, and record the demo video.
