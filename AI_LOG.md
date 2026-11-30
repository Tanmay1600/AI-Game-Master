# AI Usage Log

## AI Tools Used
- **Antigravity (Gemini-based coding assistant):** Used during Stage 1 to read and extract requirements from the Candidate Brief PDF, scaffold the FastAPI + Pydantic project structure, design `world_loader.py`, `storage.py`, `engine.py`, and write unit/integration tests and documentation.

## Representative Prompts (Stage 1)
1. *"Read all 15 pages of the Candidate Brief PDF, extract the exact API contracts, action types, and rules, and identify any missing starter-kit specifications."*
2. *"Implement a dynamic YAML world loader with Pydantic validation that enforces item conservation, exit validity, and key portability at startup."*
3. *"Implement a deterministic RuleEngine supporting sequential multi-action execution that stops at the first invalid action while preserving prior valid actions."*

## Example of an AI Mistake & How It Was Caught
- **Mistake:** By default, FastAPI + Pydantic returns HTTP `422 Unprocessable Entity` with a `{"detail": [...]}` payload when a request body is missing required fields or has malformed JSON.
- **How It Was Caught:** Cross-checking the Candidate Brief PDF (Section 8, page 9), which explicitly requires `400 with { "error": "..." }` for malformed JSON or missing fields.
- **Fix:** Added a custom `@app.exception_handler(RequestValidationError)` in `src/game_master/main.py` returning `400` with `ErrorResponse(error=...)`, and verified it with `test_malformed_or_missing_fields_return_400`.

## Time Spent
- **Stage 1:** ~1.5 hours (PDF analysis, git/venv setup, world config, persistence, rule engine, FastAPI foundation, 28 tests, Ruff checks, and documentation).
- **Stage 2:** ~1.5 hours (LLM client, Parser, Narrator, TurnLogger, `/api/turn` orchestration, React + Vite + Tailwind UI, 34 tests, evaluation harness, documentation, and submission packaging).
