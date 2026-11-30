"""Shared pytest fixtures for AI Game Master tests."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from game_master.config import Settings
from game_master.main import create_app
from game_master.service import GameService
from game_master.storage import SessionStore
from game_master.world_loader import WorldConfig, load_world_config

DEFAULT_WORLD_PATH = Path(__file__).resolve().parent.parent / "config" / "world.yaml"


@pytest.fixture
def world_config() -> WorldConfig:
    return load_world_config(DEFAULT_WORLD_PATH)


@pytest.fixture
def session_store(tmp_path: Path) -> SessionStore:
    return SessionStore(tmp_path / "test_game.db")


@pytest.fixture
def game_service(world_config: WorldConfig, session_store: SessionStore) -> GameService:
    return GameService(world=world_config, store=session_store)


@pytest.fixture
def api_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        world_config_path=DEFAULT_WORLD_PATH,
        database_path=tmp_path / "api_test.db",
        log_dir=tmp_path / "logs",
        mock_llm=True,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        yield client
