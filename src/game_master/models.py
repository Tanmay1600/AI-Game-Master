"""Typed Pydantic models for game state, actions, and API contracts."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class GameStatus(StrEnum):
    """Lifecycle status of a game session."""

    PLAYING = "playing"
    WON = "won"
    LOST = "lost"


class ActionType(StrEnum):
    """Exact set of supported deterministic game actions."""

    MOVE = "move"
    TAKE = "take"
    DROP = "drop"
    USE = "use"
    TALK = "talk"
    TRADE = "trade"
    LOOK = "look"
    INVENTORY = "inventory"


class ActionRequest(BaseModel):
    """Structured action produced by a parser or caller."""

    type: ActionType
    args: dict[str, Any] = Field(default_factory=dict)


class ActionResult(BaseModel):
    """Result of validating and executing a single action."""

    type: ActionType
    args: dict[str, Any] = Field(default_factory=dict)
    valid: bool
    reason: str | None = None


class PlayerState(BaseModel):
    """Public player state matching the API contract."""

    room: str
    inventory: list[str] = Field(default_factory=list)
    health: int
    coins: int
    flags: dict[str, bool] = Field(default_factory=dict)
    status: GameStatus = GameStatus.PLAYING


class SessionWorldState(BaseModel):
    """Mutable per-session world state persisted alongside PlayerState."""

    room_items: dict[str, list[str]] = Field(default_factory=dict)
    unlocked_exits: dict[str, list[str]] = Field(default_factory=dict)
    shop_stock: dict[str, int] = Field(default_factory=dict)


class GameSession(BaseModel):
    """Complete persisted session state."""

    session_id: str
    player: PlayerState
    world: SessionWorldState


class HealthResponse(BaseModel):
    """Response for GET /api/health."""

    ok: bool = True


class NewGameRequest(BaseModel):
    """Request body for POST /api/new."""

    session_id: str = Field(min_length=1)


class NewGameResponse(BaseModel):
    """Response body for POST /api/new."""

    state: PlayerState


class TurnRequest(BaseModel):
    """Request body for POST /api/turn."""

    session_id: str = Field(min_length=1)
    input: str = Field(min_length=1)


class TurnResponse(BaseModel):
    """Response body for POST /api/turn."""

    narration: str
    actions: list[ActionResult] = Field(default_factory=list)
    needs_clarification: bool = False
    state: PlayerState


class ErrorResponse(BaseModel):
    """Standard error payload."""

    error: str
