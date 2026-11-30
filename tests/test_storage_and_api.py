"""Tests for SQLite session persistence and FastAPI foundation endpoints."""

from pathlib import Path

from fastapi.testclient import TestClient

from game_master.models import ActionRequest, ActionType, GameStatus
from game_master.storage import SessionStore, build_initial_session
from game_master.world_loader import WorldConfig


class TestPersistence:
    def test_save_restore_and_restart_behavior(
        self, tmp_path: Path, world_config: WorldConfig
    ) -> None:
        db_path = tmp_path / "persist.db"
        store1 = SessionStore(db_path)
        s1 = build_initial_session("alpha", world_config)
        s1.player.coins = 42
        s1.player.inventory.append("oil_lamp")
        store1.save_session(s1)

        s2 = build_initial_session("beta", world_config)
        store1.save_session(s2)

        # Simulate app restart with a fresh SessionStore instance
        store2 = SessionStore(db_path)
        restored_alpha = store2.get_session("alpha")
        restored_beta = store2.get_session("beta")

        assert restored_alpha is not None
        assert restored_alpha.player.coins == 42
        assert restored_alpha.player.inventory == ["oil_lamp"]

        assert restored_beta is not None
        assert restored_beta.player.coins == 5
        assert restored_beta.player.inventory == []

        assert set(store2.list_sessions()) == {"alpha", "beta"}


class TestApiEndpoints:
    def test_health_endpoint(self, api_client: TestClient) -> None:
        resp = api_client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}

    def test_new_game_creates_and_replaces_session(self, api_client: TestClient) -> None:
        resp1 = api_client.post("/api/new", json={"session_id": "g1"})
        assert resp1.status_code == 200
        assert resp1.json() == {
            "state": {
                "room": "cellar",
                "inventory": [],
                "health": 10,
                "coins": 5,
                "flags": {},
                "status": "playing",
            }
        }

        # Mutate state via service, then call /api/new again to verify replacement
        service = api_client.app.state.service
        service.apply_actions(
            "g1", [ActionRequest(type=ActionType.TAKE, args={"item": "oil_lamp"})]
        )
        assert service.get_session("g1").player.inventory == ["oil_lamp"]

        resp2 = api_client.post("/api/new", json={"session_id": "g1"})
        assert resp2.status_code == 200
        assert resp2.json()["state"]["inventory"] == []

    def test_malformed_or_missing_fields_return_400(self, api_client: TestClient) -> None:
        resp_missing = api_client.post("/api/new", json={})
        assert resp_missing.status_code == 400
        assert "error" in resp_missing.json()

        resp_turn = api_client.post("/api/turn", json={"session_id": "g1"})
        assert resp_turn.status_code == 400
        assert "error" in resp_turn.json()

    def test_turn_unknown_session_returns_404(self, api_client: TestClient) -> None:
        resp = api_client.post("/api/turn", json={"session_id": "unknown", "input": "look"})
        assert resp.status_code == 404
        assert "error" in resp.json()

    def test_turn_active_session_mock_mode_returns_200(self, api_client: TestClient) -> None:
        api_client.post("/api/new", json={"session_id": "g1"})
        resp = api_client.post("/api/turn", json={"session_id": "g1", "input": "look around"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["needs_clarification"] is False
        assert len(body["actions"]) == 1
        assert body["actions"][0]["type"] == "look"
        assert body["actions"][0]["valid"] is True
        assert body["state"]["room"] == "cellar"

    def test_turn_after_game_ended_returns_200_with_no_actions(
        self, api_client: TestClient
    ) -> None:
        api_client.post("/api/new", json={"session_id": "g_done"})
        store = api_client.app.state.store
        session = store.get_session("g_done")
        session.player.status = GameStatus.WON
        store.save_session(session)

        resp = api_client.post("/api/turn", json={"session_id": "g_done", "input": "go north"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["actions"] == []
        assert body["needs_clarification"] is False
        assert body["state"]["status"] == "won"
        assert "over" in body["narration"].lower()
