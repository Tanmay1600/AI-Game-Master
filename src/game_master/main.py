"""FastAPI application entry point, API routes, and static frontend serving."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from game_master.config import Settings, get_settings
from game_master.llm_client import LLMClient, LLMError
from game_master.models import (
    ErrorResponse,
    HealthResponse,
    NewGameRequest,
    NewGameResponse,
    TurnRequest,
    TurnResponse,
)
from game_master.service import GameService, SessionNotFoundError
from game_master.storage import SessionStore
from game_master.turn_logger import TurnLogger
from game_master.world_loader import WorldConfig, load_world_config

logger = logging.getLogger("game_master")
DEFAULT_STATIC_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


def create_app(
    settings: Settings | None = None,
    llm_client: LLMClient | None = None,
    static_dir: Path | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    frontend_dist = static_dir or DEFAULT_STATIC_DIR

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        world = load_world_config(cfg.world_config_path)
        store = SessionStore(cfg.database_path)
        turn_logger = TurnLogger(cfg.log_dir)
        client = llm_client if llm_client is not None else LLMClient(cfg)

        app.state.settings = cfg
        app.state.world = world
        app.state.store = store
        app.state.turn_logger = turn_logger
        app.state.service = GameService(
            world=world,
            store=store,
            llm_client=client,
            mock_llm=cfg.mock_llm,
            turn_logger=turn_logger,
        )
        logger.info(
            "Loaded world from %s (%d rooms, %d items, mock_llm=%s)",
            cfg.world_config_path,
            len(world.rooms),
            len(world.items),
            cfg.mock_llm,
        )
        yield

    app = FastAPI(
        title="AI Game Master",
        version="0.2.0",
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
            return service.process_turn(payload.session_id, payload.input)
        except SessionNotFoundError as exc:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=ErrorResponse(error=str(exc)).model_dump(),
            )
        except LLMError as exc:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=ErrorResponse(error=str(exc)).model_dump(),
            )

    @app.get("/api/sessions")
    def list_sessions(request: Request) -> dict:
        service: GameService = request.app.state.service
        return {"sessions": service.list_sessions()}

    @app.get("/api/sessions/{session_id}")
    def get_session(session_id: str, request: Request) -> JSONResponse:
        service: GameService = request.app.state.service
        try:
            session = service.get_session(session_id)
        except SessionNotFoundError as exc:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=ErrorResponse(error=str(exc)).model_dump(),
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"session_id": session.session_id, "state": session.player.model_dump()},
        )

    @app.get("/api/sessions/{session_id}/debug")
    def get_session_debug(session_id: str, request: Request) -> dict:
        service: GameService = request.app.state.service
        return {"session_id": session_id, "turns": service.get_debug_logs(session_id)}

    @app.get("/api/world")
    def get_world_metadata(request: Request) -> dict:
        world: WorldConfig = request.app.state.world
        start_room = world.rooms[world.start.room]
        example_commands = ["look around"]
        if start_room.items and start_room.exits:
            first_item = world.items[start_room.items[0]].name
            first_dir = next(iter(start_room.exits))
            example_commands.append(f"take the {first_item} and go {first_dir}")
        elif start_room.exits:
            first_dir = next(iter(start_room.exits))
            example_commands.append(f"go {first_dir}")
        example_commands.append("check inventory")

        return {
            "max_inventory": world.rules.max_inventory,
            "max_health": world.rules.max_health,
            "start_room": world.start.room,
            "start_intro": f"{start_room.name}: {start_room.description}",
            "example_commands": example_commands,
            "rooms": {
                rid: {"name": r.name, "description": r.description}
                for rid, r in world.rooms.items()
            },
            "items": {iid: {"name": i.name} for iid, i in world.items.items()},
        }

    if frontend_dist.exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(frontend_dist / "index.html")

    return app


app = create_app()
