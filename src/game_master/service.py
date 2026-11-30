"""Application service layer coordinating persistence and the rule engine."""

from game_master.engine import RuleEngine
from game_master.models import (
    ActionRequest,
    ActionResult,
    GameSession,
    GameStatus,
    PlayerState,
)
from game_master.storage import SessionStore, build_initial_session
from game_master.world_loader import WorldConfig


class SessionNotFoundError(Exception):
    """Raised when a requested session_id does not exist."""


class GameService:
    """Controlled application service for all game state transitions."""

    def __init__(self, world: WorldConfig, store: SessionStore) -> None:
        self._world = world
        self._store = store
        self._engine = RuleEngine(world)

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
