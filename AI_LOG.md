# AI Usage Log

## AI Tools Used
- **Antigravity (Gemini-based coding assistant):** Used across Stage 1 and Stage 2 to analyze the Candidate Brief PDF, scaffold the FastAPI + Pydantic backend, design `world_loader.py`, `storage.py`, `engine.py`, `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, the React + Vite + Tailwind UI (`frontend/src/App.jsx`), the evaluation harness (`eval/run_eval.py`), tests, and documentation.

## Representative Prompts
1. *"Read all 15 pages of the Candidate Brief PDF, extract the exact API contracts, action types, and rules, and identify any missing starter-kit specifications."*
2. *"Implement a dynamic YAML world loader with Pydantic validation that enforces item conservation, exit validity, and key portability at startup."*
3. *"Implement a deterministic RuleEngine supporting sequential multi-action execution that stops at the first invalid action while preserving prior valid actions."*
4. *"Implement an OpenAI-compatible LLM client with Qwen3 `<think>` stripping, strict JSON schema validation with repair retry, `needs_clarification` handling, and `MOCK_LLM=1` support."*
5. *"Build a React + Vite + Tailwind UI wired strictly to `/api/world`, `/api/new`, `/api/turn`, and `/api/sessions` with New/Save/Load, error/retry UI, and a Debug trace toggle."*

## Examples of AI Mistakes & How They Were Caught
1. **FastAPI `422` vs `400` error contract (Stage 1):**
   - **Mistake:** FastAPI + Pydantic defaults to HTTP `422 Unprocessable Entity` on invalid request bodies.
   - **Caught by:** Cross-checking Section 8 of the Candidate Brief PDF (`400 with { "error": "..." }`).
   - **Fix:** Added a custom `@app.exception_handler(RequestValidationError)` in `src/game_master/main.py` returning HTTP `400`, verified by `test_malformed_or_missing_fields_return_400`.
2. **Windows `TemporaryDirectory` SQLite file-lock crash (Stage 2):**
   - **Mistake:** `eval/run_eval.py` used `tempfile.TemporaryDirectory()` without `ignore_cleanup_errors=True`, raising `PermissionError [WinError 32]` on Windows when SQLite hadn't released `eval.db` before cleanup.
   - **Caught by:** Running `.venv\Scripts\python.exe eval/run_eval.py` directly on Windows and observing the traceback.
   - **Fix:** Updated `TemporaryDirectory(ignore_cleanup_errors=True)`, verified with `ruff check` and a full `eval/run_eval.py` run producing `eval_results.json`.

## Time Spent
- **Stage 1 (~1.5 hours):** PDF analysis, Git/venv setup, `world.yaml`, `world_loader.py`, `storage.py`, `engine.py`, FastAPI foundation, 28 tests, Ruff checks, and docs.
- **Stage 2 (~2.0 hours):** `llm_client.py`, `parser.py`, `narrator.py`, `turn_logger.py`, `/api/turn` orchestration, React + Vite + Tailwind UI, 34 tests, `eval/run_eval.py`, documentation, and submission ZIP packaging.
- **Total:** ~3.5 hours.
