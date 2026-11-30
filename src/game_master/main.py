"""FastAPI application entry point and API routes."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from game_master.config import Settings, get_settings
from game_master.models import (
    ErrorResponse,
    GameStatus,
    HealthResponse,
    NewGameRequest,
    NewGameResponse,
    TurnRequest,
    TurnResponse,
)
from game_master.service import GameService, SessionNotFoundError
from game_master.storage import SessionStore
from game_master.world_loader import load_world_config

logger = logging.getLogger("game_master")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        world = load_world_config(cfg.world_config_path)
        store = SessionStore(cfg.database_path)
        app.state.settings = cfg
        app.state.world = world
        app.state.store = store
        app.state.service = GameService(world=world, store=store)
        logger.info(
            "Loaded world from %s (%d rooms, %d items)",
            cfg.world_config_path,
            len(world.rooms),
            len(world.items),
        )
        yield

    app = FastAPI(
        title="AI Game Master",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ErrorResponse(error="Malformed JSON or missing required fields").model_dump(),
        )

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(ok=True)

    @app.post("/api/new", response_model=NewGameResponse)
    def new_game(payload: NewGameRequest, request: Request) -> NewGameResponse:
        service: GameService = request.app.state.service
        player_state = service.new_game(payload.session_id)
        return NewGameResponse(state=player_state)

    @app.post(
        "/api/turn",
        response_model=TurnResponse,
        responses={
            400: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def play_turn(payload: TurnRequest, request: Request) -> TurnResponse | JSONResponse:
        service: GameService = request.app.state.service
        try:
            session = service.get_session(payload.session_id)
        except SessionNotFoundError as exc:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=ErrorResponse(error=str(exc)).model_dump(),
            )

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

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ErrorResponse(
                error="Natural-language turn processing is not enabled in Stage 1 "
                "(planned for Stage 2)."
            ).model_dump(),
        )

    return app


app = create_app()
