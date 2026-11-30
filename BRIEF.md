# Product Brief — AI Game Master

## Who the Player Is
1. **The Player:** Enjoys classic text adventures and types natural-language commands ("grab the lamp and go upstairs", "buy matches from Marlo") without rigid parser syntax.
2. **The Developer / Evaluator:** Needs transparent visibility into LLM parsing, deterministic validation reasons, turn timings, and proof that game rules cannot be bypassed.

## What Makes the Game Fun
- Natural-language multi-action commands with in-world narration and shopkeeper dialogue.
- A persistent 8-room, 12-item world with locked doors, consumable items, health hazards, and Marlo's curio shop.
- Immediate, story-grounded explanations when actions are blocked or need clarification.

## What Makes the Game Fair
- **Deterministic rule enforcement:** Every move, pickup/drop, unlock, health change, trade, and win/loss check is enforced in `RuleEngine` (`src/game_master/engine.py`).
- **Item conservation & bounds:** Items exist in one location at a time; inventory capacity, health bounds, and coins are strictly bounded.
- **Sequential multi-action safety:** Multi-action turns execute sequentially and stop at the first invalid action.
- **No mutation on failure:** Ambiguous inputs (`needs_clarification`), LLM timeouts/errors (`503`), and post-game turns never mutate persisted state.

## What Has Been Built
- **Backend & Rule Engine:** Dynamic `world.yaml` loader (`world_loader.py`), atomic SQLite persistence (`storage.py`), deterministic `RuleEngine` (`engine.py`), and FastAPI API (`main.py`).
- **LLM Integration:** OpenAI-compatible `LLMClient` (`llm_client.py`) supporting local Ollama (`qwen3:4b`) and `MOCK_LLM=1`, strict JSON `Parser` (`parser.py`) with `<think>` stripping, retry/repair, and `needs_clarification`, plus grounded `Narrator` (`narrator.py`) and JSONL `TurnLogger` (`turn_logger.py`).
- **Frontend UI:** React + Vite + Tailwind web app (`frontend/`) with story log, Enter-to-submit command bar, live state panel, New/Save/Load session controls, friendly error/retry banner, win/loss overlay, and Debug trace toggle.
- **Evaluation & Verification:** 34 passing unit/integration tests and `eval/run_eval.py` generating `eval_results.json` (100% action accuracy, 0 rule violations, 100% state match, walkthrough won, 60-turn stability verified in mock mode).

## Requirements Coverage
- Dynamic world configuration & zero hardcoding: Covered (`config/world.yaml`, `.env`).
- Max 2 LLM calls/turn, prompt-injection resistance, timeout/503 safety: Covered.
- All API contracts (`/api/health`, `/api/new`, `/api/turn`, `/api/sessions*`, `/api/world`, 400/404/503): Covered.
- Responsive React UI + Debug panel: Covered.
