"""Tests for dynamic YAML world configuration loading and validation."""

from pathlib import Path

import pytest
import yaml

from game_master.world_loader import WorldConfigError, load_world_config


def _base_world_dict() -> dict:
    return {
        "start": {"room": "cellar", "health": 10, "coins": 5, "inventory": []},
        "rooms": {
            "cellar": {
                "name": "Cellar",
                "exits": {"up": "hall"},
                "items": ["lamp"],
            },
            "hall": {
                "name": "Hall",
                "exits": {"down": "cellar"},
                "items": [],
            },
        },
        "items": {
            "lamp": {"name": "oil lamp", "portable": True, "price": 4},
            "key": {"name": "iron key", "portable": True, "price": 4},
            "statue": {"name": "statue", "portable": False},
        },
        "shopkeeper": {
            "id": "marlo",
            "room": "hall",
            "stock": {"key": 4},
        },
        "win": {"room": "hall", "requires": {"flag": "done"}},
    }


def _write_yaml(path: Path, data: dict) -> Path:
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_load_valid_world_config(world_config) -> None:
    assert len(world_config.rooms) == 8
    assert len(world_config.items) == 12
    assert world_config.start.room == "cellar"
    assert world_config.shopkeeper.id == "marlo"


def test_missing_world_file_raises(tmp_path: Path) -> None:
    with pytest.raises(WorldConfigError, match="not found"):
        load_world_config(tmp_path / "missing.yaml")


def test_invalid_yaml_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.yaml"
    bad_file.write_text("rooms: [unclosed", encoding="utf-8")
    with pytest.raises(WorldConfigError, match="Invalid YAML"):
        load_world_config(bad_file)


def test_invalid_exit_target_raises(tmp_path: Path) -> None:
    data = _base_world_dict()
    data["rooms"]["cellar"]["exits"]["north"] = "nonexistent"
    with pytest.raises(WorldConfigError, match="unknown room"):
        load_world_config(_write_yaml(tmp_path / "w.yaml", data))


def test_locked_exit_without_matching_exit_raises(tmp_path: Path) -> None:
    data = _base_world_dict()
    data["rooms"]["cellar"]["locked"] = {"north": "key"}
    with pytest.raises(WorldConfigError, match="no matching exit"):
        load_world_config(_write_yaml(tmp_path / "w.yaml", data))


def test_non_portable_key_raises(tmp_path: Path) -> None:
    data = _base_world_dict()
    data["rooms"]["cellar"]["locked"] = {"up": "statue"}
    with pytest.raises(WorldConfigError, match="must be portable"):
        load_world_config(_write_yaml(tmp_path / "w.yaml", data))


def test_duplicate_item_conservation_raises(tmp_path: Path) -> None:
    data = _base_world_dict()
    data["rooms"]["hall"]["items"] = ["lamp"]
    with pytest.raises(WorldConfigError, match="duplicated"):
        load_world_config(_write_yaml(tmp_path / "w.yaml", data))


def test_unknown_item_in_room_raises(tmp_path: Path) -> None:
    data = _base_world_dict()
    data["rooms"]["hall"]["items"] = ["ghost_item"]
    with pytest.raises(WorldConfigError, match="unknown item"):
        load_world_config(_write_yaml(tmp_path / "w.yaml", data))
