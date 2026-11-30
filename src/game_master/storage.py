"""SQLite persistence layer and initial game session builder."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from game_master.models import GameSession, GameStatus, PlayerState, SessionWorldState
from game_master.world_loader import WorldConfig


def build_initial_session(session_id: str, world: WorldConfig) -> GameSession:
    """Create a fresh GameSession from the validated WorldConfig."""
    player = PlayerState(
        room=world.start.room,
        inventory=list(world.start.inventory),
        health=world.start.health,
        coins=world.start.coins,
        flags={},
        status=GameStatus.PLAYING,
    )
    session_world = SessionWorldState(
        room_items={room_id: list(room.items) for room_id, room in world.rooms.items()},
        unlocked_exits={room_id: [] for room_id in world.rooms},
        shop_stock=dict(world.shopkeeper.stock),
    )
    return GameSession(session_id=session_id, player=player, world=session_world)


class SessionStore:
    """Thread-safe SQLite store for game sessions."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        if str(db_path) != ":memory:":
            db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def save_session(self, session: GameSession) -> None:
        """Atomically insert or update a game session."""
        now = datetime.now(UTC).isoformat()
        payload = session.model_dump_json()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, state_json, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
                """,
                (session.session_id, payload, now, now),
            )

    def get_session(self, session_id: str) -> GameSession | None:
        """Load a game session by ID, or return None if not found."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return GameSession.model_validate_json(row["state_json"])

    def list_sessions(self) -> list[str]:
        """Return all persisted session IDs ordered by most recently updated."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT session_id FROM sessions ORDER BY updated_at DESC"
            ).fetchall()
        return [str(row["session_id"]) for row in rows]

    def delete_session(self, session_id: str) -> bool:
        """Delete a session by ID. Returns True if a row was deleted."""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0
