# AI Usage Log

## AI Tools Used
- **Antigravity (Gemini-based coding assistant):** Used to extract requirements from the Candidate Brief PDF, scaffold the FastAPI + Pydantic backend, implement `world_loader.py`, `storage.py`, `engine.py`, `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, the React + Vite + Tailwind UI (`frontend/src/App.jsx`), the evaluation harness (`eval/run_eval.py`), unit/integration tests, and project documentation.

## Representative Prompts
1. *"Read all 15 pages of the Candidate Brief PDF, extract the exact API contracts, action types, and rules, and identify any missing starter-kit specifications."*
2. *"Implement a dynamic YAML world loader with Pydantic validation that enforces item conservation, exit validity, and key portability at startup."*
3. *"Implement a deterministic RuleEngine supporting sequential multi-action execution that stops at the first invalid action while preserving prior valid actions."*
4. *"Implement an OpenAI-compatible LLM client with Qwen3 `<think>` stripping, strict JSON schema validation with repair retry, `needs_clarification` handling, and `MOCK_LLM=1` support."*
5. *"Build a React + Vite + Tailwind UI wired strictly to `/api/world`, `/api/new`, `/api/turn`, and `/api/sessions` with New/Save/Load, error/retry UI, and a Debug trace toggle."*

## Examples of AI Mistakes & How They Were Caught
1. **FastAPI `422` vs `400` error contract:**
   - **Mistake:** FastAPI + Pydantic defaults to HTTP `422 Unprocessable Entity` on invalid request bodies.
   - **How caught:** Cross-checked Section 8 of the Candidate Brief PDF, which specifies `400 with { "error": "..." }`.
   - **Fix:** Added `@app.exception_handler(RequestValidationError)` in `src/game_master/main.py` returning HTTP `400`, verified by `test_malformed_or_missing_fields_return_400`.
2. **Windows `TemporaryDirectory` SQLite file-lock error:**
   - **Mistake:** `eval/run_eval.py` used `tempfile.TemporaryDirectory()` without `ignore_cleanup_errors=True`, raising `PermissionError [WinError 32]` on Windows during cleanup.
   - **How caught:** Running `eval/run_eval.py` on Windows and inspecting the traceback.
   - **Fix:** Switched to `TemporaryDirectory(ignore_cleanup_errors=True)` and verified `eval/run_eval.py` exited `0` and wrote `eval_results.json`.
3. **Qwen3 thinking-token truncation & `reasoning_effort: "none"`:**
   - **Mistake:** Initial `max_tokens=400` caused `Qwen3 4B Thinking 2507` to exhaust tokens in reasoning, leaving `message.content` empty; adding `reasoning_effort: "none"` caused reasoning text to leak into `message.content`.
   - **How caught:** Inspecting Ollama server logs and `logs/turns.jsonl` during live `MOCK_LLM=0` testing.
   - **Fix:** Removed `reasoning_effort: "none"`, raised `max_tokens` (`2048`/`1500`), enabled `response_format: {"type": "json_object"}` for parser calls, and verified live `qwen3:1.7b` reached `status: "won"`.
4. **Hardcoded UI example command & mock win text:**
   - **Mistake:** `frontend/src/App.jsx` initially included `'take the oil lamp and go up'` in `EXAMPLE_COMMANDS`, and `narrator.py` hardcoded `'ancient beacon'` in mock win narration.
   - **How caught:** Implementation audit against the zero-hardcoding rule.
   - **Fix:** Derived `example_commands` dynamically in `GET /api/world` and generated mock win narration from `world.win` and `world.rooms[world.win.room].name`.

## Time Spent
- **Stage 1 (~1.5 hours):** PDF analysis, Git/venv setup, `world.yaml`, `world_loader.py`, `storage.py`, `engine.py`, FastAPI foundation, 28 tests, Ruff checks, and docs.
- **Stage 2 (~3.0 hours):** `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, `/api/turn` orchestration, React + Vite + Tailwind UI, 34 tests, `eval/run_eval.py`, live Ollama `qwen3:1.7b` walkthrough verification, compliance fixes, and docs.
- **Total:** ~4.5 hours.
