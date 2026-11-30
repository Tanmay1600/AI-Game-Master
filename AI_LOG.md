# AI Usage Log

## AI Tools Used
- **Antigravity (Gemini coding assistant):** Used throughout development to analyze the Candidate Brief PDF, scaffold the FastAPI + Pydantic backend, implement `world_loader.py`, `storage.py`, `engine.py`, `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, the React + Vite + Tailwind frontend (`frontend/src/App.jsx`), the evaluation harness (`eval/run_eval.py`), unit/integration tests, and documentation.
- **Local Ollama (`qwen3:4b` and `qwen3:1.7b`):** Used at runtime for natural-language command parsing and in-world narration (`MOCK_LLM=0`).

## How AI Assistance Was Verified
Every generated module was verified against the Candidate Brief specifications by reading the source line-by-line, running `ruff check src tests eval`, executing the 34-test `pytest` suite, running `eval/run_eval.py` in `MOCK_LLM=1` mode, and running live end-to-end turns through `POST /api/turn` against local Ollama `qwen3:1.7b`.

## Representative Prompts
1. **PDF Requirement Extraction:**  
   *"Read all 15 pages of the Candidate Brief PDF, extract the exact API contracts, action types, and rules, and identify any missing starter-kit specifications."*  
   - **Result:** Extracted all 8 `ActionType`s, exact HTTP status contracts (`200`, `400`, `404`, `503`), `FR-1`–`FR-17`, `NFR-1`–`NFR-7`, and documented the missing external starter-kit files so `config/world.yaml` could be authored cleanly.
2. **Dynamic World Loader & Conservation Validation:**  
   *"Implement a dynamic YAML world loader with Pydantic validation that enforces item conservation, exit validity, and key portability at startup."*  
   - **Result:** Implemented `src/game_master/world_loader.py` validating room exits, locked-door keys, item uniqueness across rooms/inventory/shopkeeper stock, and `min_health < max_health`.
3. **Deterministic Rule Engine:**  
   *"Implement a deterministic RuleEngine supporting sequential multi-action execution that stops at the first invalid action while preserving prior valid actions."*  
   - **Result:** Implemented `src/game_master/engine.py` operating on deep-copied `GameSession` state so failed turns never mutate persisted state.
4. **Two-Call LLM Pipeline & Schema Safety:**  
   *"Implement an OpenAI-compatible LLM client with Qwen3 `<think>` stripping, strict JSON schema validation with repair retry, `needs_clarification` handling, and `MOCK_LLM=1` support."*  
   - **Result:** Implemented `llm_client.py`, `parser.py`, and `narrator.py` with `json_object` mode, `_normalize_actions()`, and strict separation between untrusted `<player_input>` and system rules.
5. **React Frontend & Observability:**  
   *"Build a React + Vite + Tailwind UI wired strictly to `/api/world`, `/api/new`, `/api/turn`, and `/api/sessions` with New/Save/Load, error/retry UI, and a Debug trace toggle."*  
   - **Result:** Implemented `frontend/src/App.jsx` with live state display, wall-clock thinking timer, saved session chat restoration, and a collapsible Debug trace panel.

## AI Mistakes Caught & Fixed
1. **FastAPI `422` vs `400` Error Contract Mismatch**
   - **Mistake:** FastAPI + Pydantic returns HTTP `422 Unprocessable Entity` by default on malformed JSON or missing fields.
   - **Detection:** Cross-checking Section 8 of the Candidate Brief PDF, which explicitly requires `400 with { "error": "..." }`.
   - **Fix:** Added a custom `@app.exception_handler(RequestValidationError)` in `src/game_master/main.py` returning HTTP `400` with `ErrorResponse(error=...)`, verified by `test_malformed_or_missing_fields_return_400`.
2. **Windows `TemporaryDirectory` SQLite File-Lock Crash**
   - **Mistake:** `eval/run_eval.py` originally used `tempfile.TemporaryDirectory()` without `ignore_cleanup_errors=True`, raising `PermissionError [WinError 32]` on Windows when SQLite still held `eval.db` during teardown.
   - **Detection:** Running `.venv\Scripts\python.exe eval/run_eval.py` on Windows and inspecting the traceback.
   - **Fix:** Updated to `TemporaryDirectory(ignore_cleanup_errors=True)` and verified `eval/run_eval.py` exits `0` and writes `eval_results.json`.
3. **Qwen3 Thinking-Token Truncation & `reasoning_effort: "none"` Leakage**
   - **Mistake:** Initial `max_tokens=400` caused Ollama's `Qwen3 4B Thinking 2507` to spend all 400 tokens in `message.reasoning` and return `message.content == ""`. Adding `reasoning_effort: "none"` caused raw reasoning prose to leak into `message.content`, breaking JSON parsing.
   - **Detection:** Inspecting Ollama server logs and `logs/turns.jsonl` during live `MOCK_LLM=0` testing.
   - **Fix:** Removed `reasoning_effort: "none"`, raised `max_tokens` (`2048` parser / `1500` narrator), enabled `response_format: {"type": "json_object"}` for parser calls, and added `_normalize_actions()` in `parser.py`. Verified live `qwen3:1.7b` (`MOCK_LLM=0`) completed the full walkthrough to `status: "won"`.
4. **Hardcoded UI Example Command & Mock Win Narration**
   - **Mistake:** `frontend/src/App.jsx` initially included `'take the oil lamp and go up'` in `EXAMPLE_COMMANDS`, and `narrator.py` hardcoded `'ancient beacon'` in `_narrate_mock()` win narration.
   - **Detection:** Auditing the codebase against the zero-hardcoding requirement.
   - **Fix:** Derived `example_commands` dynamically in `GET /api/world` from `world.yaml` start room items/exits, and generated mock win narration dynamically from `world.win.room` and `world.win.requires.flag`.

## Time Breakdown
- **Backend Foundation (~1.5 hours):** PDF analysis, Git/venv setup, `config/world.yaml`, `world_loader.py`, `storage.py`, `engine.py`, FastAPI foundation routes, 28 unit/integration tests, and Ruff checks.
- **LLM Pipeline, UI, Evals & Verification (~3.0 hours):** `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, `/api/turn` orchestration, React + Vite + Tailwind UI, 34 total tests, `eval/run_eval.py`, live Ollama `qwen3:1.7b` walkthrough verification, compliance fixes, and documentation.
- **Total:** ~4.5 hours.
