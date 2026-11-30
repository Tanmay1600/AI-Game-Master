"""Application service layer coordinating persistence, LLM parser, rule engine, and narrator."""

import time

from game_master.engine import RuleEngine
from game_master.llm_client import LLMClient, LLMError
from game_master.models import (
    ActionRequest,
    ActionResult,
    GameSession,
    GameStatus,
    PlayerState,
    TurnResponse,
)
from game_master.narrator import TurnNarrator
from game_master.parser import TurnParser
from game_master.storage import SessionStore, build_initial_session
from game_master.turn_logger import TurnLogger
from game_master.world_loader import WorldConfig


class SessionNotFoundError(Exception):
    """Raised when a requested session_id does not exist."""


class GameService:
    """Controlled application service for all game state transitions."""

    def __init__(
        self,
        world: WorldConfig,
        store: SessionStore,
        llm_client: LLMClient | None = None,
        mock_llm: bool = True,
        turn_logger: TurnLogger | None = None,
    ) -> None:
        self._world = world
        self._store = store
        self._engine = RuleEngine(world)
        self._parser = TurnParser(world=world, llm_client=llm_client, mock_llm=mock_llm)
        self._narrator = TurnNarrator(world=world, llm_client=llm_client, mock_llm=mock_llm)
        self._turn_logger = turn_logger

    @property
    def world(self) -> WorldConfig:
        return self._world

    def new_game(self, session_id: str) -> PlayerState:
        """Initialize a new game session, replacing any existing session with the same ID."""
        session = build_initial_session(session_id=session_id, world=self._world)
        self._store.save_session(session)
        return session.player

    def get_session(self, session_id: str) -> GameSession:
        """Retrieve an existing session or raise SessionNotFoundError."""
        session = self._store.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"Unknown session_id: {session_id}")
        return session

    def list_sessions(self) -> list[str]:
        """List all persisted session IDs."""
        return self._store.list_sessions()

    def get_debug_logs(self, session_id: str) -> list[dict]:
        """Return recent turn debug logs for a session."""
        if self._turn_logger is None:
            return []
        return self._turn_logger.get_session_logs(session_id)

    def apply_actions(
        self, session_id: str, actions: list[ActionRequest]
    ) -> tuple[GameSession, list[ActionResult]]:
        """Validate, apply, and persist structured actions for a session."""
        session = self.get_session(session_id)
        if session.player.status != GameStatus.PLAYING:
            return session, []

        updated_session, results = self._engine.execute_actions(session, actions)
        self._store.save_session(updated_session)
        return updated_session, results

    def process_turn(self, session_id: str, player_input: str) -> TurnResponse:
        """Execute a complete natural-language turn: Parse -> Validate/Apply -> Narrate -> Save."""
        turn_start = time.perf_counter()
        session = self.get_session(session_id)

        if session.player.status != GameStatus.PLAYING:
            end_msg = (
                "The adventure is already over. You won! Start a new game to play again."
                if session.player.status == GameStatus.WON
                else "The adventure is already over. You have fallen. "
                "Start a new game to try again."
            )
            return TurnResponse(
                narration=end_msg,
                actions=[],
                needs_clarification=False,
                state=session.player,
            )

        recent_history = (
            self._turn_logger.get_session_logs(session_id, limit=2)
            if self._turn_logger is not None
            else []
        )

        # 1. Parse natural language
        try:
            parsed = self._parser.parse(session, player_input, recent_history=recent_history)
        except LLMError as exc:
            self._log_turn_safe(
                session_id=session_id,
                player_input=player_input,
                error=str(exc),
                total_ms=round((time.perf_counter() - turn_start) * 1000, 2),
                state=session.player,
            )
            raise

        if parsed.needs_clarification:
            question = (
                parsed.clarification_question
                or "Could you clarify what you would like to do?"
            )
            total_ms = round((time.perf_counter() - turn_start) * 1000, 2)
            self._log_turn_safe(
                session_id=session_id,
                player_input=player_input,
                narration=question,
                parser_raw=parsed.raw_model_output,
                parsed_actions=[],
                validation_results=[],
                needs_clarification=True,
                state=session.player,
                parser_ms=parsed.elapsed_ms,
                total_ms=total_ms,
            )
            return TurnResponse(
                narration=question,
                actions=[],
                needs_clarification=True,
                state=session.player,
            )

        # 2. Deterministic rule engine validation & state transition (in-memory until narration OK)
        engine_start = time.perf_counter()
        updated_session, results = self._engine.execute_actions(session, parsed.actions)
        engine_ms = round((time.perf_counter() - engine_start) * 1000, 2)

        # 3. Narrate strictly from validated results
        try:
            narrated = self._narrator.narrate(updated_session, results, player_input)
        except LLMError as exc:
            # Do NOT persist updated_session if narrator fails -> state remains unchanged!
            self._log_turn_safe(
                session_id=session_id,
                player_input=player_input,
                parser_raw=parsed.raw_model_output,
                parsed_actions=[a.model_dump() for a in parsed.actions],
                validation_results=[r.model_dump() for r in results],
                error=str(exc),
                state=session.player,
                parser_ms=parsed.elapsed_ms,
                engine_ms=engine_ms,
                total_ms=round((time.perf_counter() - turn_start) * 1000, 2),
            )
            raise

        # 4. Persist atomically only after all steps succeed
        self._store.save_session(updated_session)
        total_ms = round((time.perf_counter() - turn_start) * 1000, 2)

        self._log_turn_safe(
            session_id=session_id,
            player_input=player_input,
            narration=narrated.narration,
            parser_raw=parsed.raw_model_output,
            narrator_raw=narrated.raw_model_output,
            parsed_actions=[a.model_dump() for a in parsed.actions],
            validation_results=[r.model_dump() for r in results],
            needs_clarification=False,
            state=updated_session.player,
            parser_ms=parsed.elapsed_ms,
            engine_ms=engine_ms,
            narrator_ms=narrated.elapsed_ms,
            total_ms=total_ms,
        )

        return TurnResponse(
            narration=narrated.narration,
            actions=results,
            needs_clarification=False,
            state=updated_session.player,
        )

    def _log_turn_safe(
        self,
        session_id: str,
        player_input: str,
        state: PlayerState,
        narration: str = "",
        parser_raw: str = "",
        narrator_raw: str = "",
        parsed_actions: list[dict] | None = None,
        validation_results: list[dict] | None = None,
        needs_clarification: bool = False,
        error: str | None = None,
        parser_ms: float = 0.0,
        engine_ms: float = 0.0,
        narrator_ms: float = 0.0,
        total_ms: float = 0.0,
    ) -> None:
        if self._turn_logger is None:
            return
        self._turn_logger.log_turn(
            {
                "session_id": session_id,
                "input": player_input,
                "narration": narration,
                "parser_raw_output": parser_raw,
                "narrator_raw_output": narrator_raw,
                "parsed_actions": parsed_actions or [],
                "validation_results": validation_results or [],
                "needs_clarification": needs_clarification,
                "state": state.model_dump(),
                "error": error,
                "timings_ms": {
                    "parser_ms": parser_ms,
                    "engine_ms": engine_ms,
                    "narrator_ms": narrator_ms,
                    "total_ms": total_ms,
                },
            }
        )
