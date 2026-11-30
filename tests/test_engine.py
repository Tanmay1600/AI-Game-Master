"""Comprehensive unit tests for the deterministic RuleEngine."""

from game_master.engine import RuleEngine
from game_master.models import ActionRequest, ActionType, GameSession, GameStatus
from game_master.storage import build_initial_session
from game_master.world_loader import WorldConfig


def _act(action_type: ActionType, **kwargs) -> ActionRequest:
    return ActionRequest(type=action_type, args=kwargs)


def _count_all_items(session: GameSession) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in session.player.inventory:
        counts[item] = counts.get(item, 0) + 1
    for items in session.world.room_items.values():
        for item in items:
            counts[item] = counts.get(item, 0) + 1
    for item in session.world.shop_stock:
        counts[item] = counts.get(item, 0) + 1
    return counts


class TestMovementAndDoors:
    def test_valid_movement_by_direction_and_room_name(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)

        session, res = engine.execute_actions(
            session,
            [
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.MOVE, room="Great Hall"),
            ],
        )
        assert [r.valid for r in res] == [True, True]
        assert session.player.room == "hall"

    def test_invalid_exit_rejected(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)

        updated, res = engine.execute_actions(session, [_act(ActionType.MOVE, direction="south")])
        assert len(res) == 1
        assert not res[0].valid
        assert res[0].reason == "no_exit"
        assert updated.player.room == "cellar"

    def test_locked_door_blocks_without_unlocking(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        session.player.room = "hall"

        updated, res = engine.execute_actions(session, [_act(ActionType.MOVE, direction="up")])
        assert not res[0].valid
        assert res[0].reason == "door_locked"
        assert updated.player.room == "hall"

    def test_unlock_with_key_permanently_opens_door(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        session.player.room = "hall"
        del session.world.shop_stock["iron_key"]
        session.player.inventory.append("iron_key")

        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.USE, item="iron_key", target="up"),
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.MOVE, direction="down"),
                _act(ActionType.MOVE, direction="up"),
            ],
        )
        assert all(r.valid for r in res)
        assert updated.player.room == "tower_stairs"
        assert "up" in updated.world.unlocked_exits["hall"]


class TestInventoryAndConservation:
    def test_take_drop_and_conservation(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        initial_counts = _count_all_items(session)

        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.TAKE, item="oil_lamp"),
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.DROP, item="oil_lamp"),
            ],
        )
        assert all(r.valid for r in res)
        assert "oil_lamp" not in updated.player.inventory
        assert "oil_lamp" in updated.world.room_items["kitchen"]
        assert _count_all_items(updated) == initial_counts

    def test_non_portable_item_rejected(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        session.player.room = "courtyard"

        updated, res = engine.execute_actions(session, [_act(ActionType.TAKE, item="stone_statue")])
        assert not res[0].valid
        assert res[0].reason == "not_portable"
        assert "stone_statue" not in updated.player.inventory

    def test_inventory_capacity_limit(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        # Take 2 from cellar, 2 from kitchen, 1 from pantry = 5 items; 2nd pantry item fails
        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.TAKE, item="oil_lamp"),
                _act(ActionType.TAKE, item="rope"),
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.TAKE, item="bread"),
                _act(ActionType.TAKE, item="brass_lamp"),
                _act(ActionType.MOVE, direction="west"),
                _act(ActionType.TAKE, item="herb_tea"),
                _act(ActionType.TAKE, item="bitter_berries"),
            ],
        )
        assert len(res) == 8
        assert all(r.valid for r in res[:-1])
        assert not res[-1].valid
        assert res[-1].reason == "inventory_full"
        assert len(updated.player.inventory) == 5


class TestHealthAndCoins:
    def test_health_clamped_at_max_and_reaches_zero_for_loss(
        self, world_config: WorldConfig
    ) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        # Eat bread at full health -> still 10
        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.TAKE, item="bread"),
                _act(ActionType.USE, item="bread"),
            ],
        )
        assert all(r.valid for r in res)
        assert updated.player.health == 10

        # Reduce health to 4, then eat bitter_berries (-5) -> clamped to 0 and status == lost
        updated.player.health = 4
        updated, res2 = engine.execute_actions(
            updated,
            [
                _act(ActionType.MOVE, direction="west"),
                _act(ActionType.TAKE, item="bitter_berries"),
                _act(ActionType.USE, item="bitter_berries"),
                _act(ActionType.MOVE, direction="east"),  # Should not run after loss
            ],
        )
        assert len(res2) == 3
        assert all(r.valid for r in res2)
        assert updated.player.health == 0
        assert updated.player.status == GameStatus.LOST

    def test_negative_coins_prevented(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        session.player.room = "shop"
        session.player.coins = 3  # iron_key costs 4

        updated, res = engine.execute_actions(
            session,
            [_act(ActionType.TRADE, npc="marlo", item="iron_key", mode="buy")],
        )
        assert not res[0].valid
        assert res[0].reason == "insufficient_coins"
        assert updated.player.coins == 3
        assert "iron_key" in updated.world.shop_stock


class TestTradingAndShopkeeper:
    def test_buy_and_sell_round_trip(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)
        initial_counts = _count_all_items(session)

        # Pick up brass_lamp (price 6) in kitchen, go to shop, sell for 3, buy iron_key (4)
        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.MOVE, direction="up"),
                _act(ActionType.TAKE, item="brass_lamp"),
                _act(ActionType.MOVE, direction="north"),
                _act(ActionType.MOVE, direction="east"),
                _act(ActionType.TALK, npc="marlo", message="Hello!"),
                _act(ActionType.TRADE, npc="marlo", item="brass_lamp", mode="sell"),
                _act(ActionType.TRADE, npc="marlo", item="iron_key", mode="buy"),
            ],
        )
        assert all(r.valid for r in res)
        assert updated.player.coins == 5 + 3 - 4
        assert "iron_key" in updated.player.inventory
        assert "brass_lamp" in updated.world.shop_stock
        assert "iron_key" not in updated.world.shop_stock
        assert _count_all_items(updated) == initial_counts

    def test_trade_without_shopkeeper_rejected(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)

        _, res = engine.execute_actions(
            session,
            [_act(ActionType.TRADE, npc="marlo", item="iron_key", mode="buy")],
        )
        assert not res[0].valid
        assert res[0].reason == "npc_not_here"


class TestMultiActionAndWinning:
    def test_stops_at_first_invalid_and_preserves_prior_actions(
        self, world_config: WorldConfig
    ) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("s1", world_config)

        updated, res = engine.execute_actions(
            session,
            [
                _act(ActionType.TAKE, item="oil_lamp"),
                _act(ActionType.MOVE, direction="north"),  # invalid from cellar
                _act(ActionType.MOVE, direction="up"),  # must NOT run
            ],
        )
        assert len(res) == 2
        assert res[0].valid is True
        assert res[1].valid is False
        assert res[1].reason == "no_exit"
        assert updated.player.room == "cellar"
        assert updated.player.inventory == ["oil_lamp"]

    def test_full_winning_walkthrough(self, world_config: WorldConfig) -> None:
        engine = RuleEngine(world_config)
        session = build_initial_session("win-test", world_config)

        walkthrough = [
            _act(ActionType.TAKE, item="oil_lamp"),
            _act(ActionType.MOVE, direction="up"),  # kitchen
            _act(ActionType.TAKE, item="brass_lamp"),
            _act(ActionType.MOVE, direction="north"),  # hall
            _act(ActionType.MOVE, direction="west"),  # courtyard
            _act(ActionType.TAKE, item="brass_key"),
            _act(ActionType.MOVE, direction="east"),  # hall
            _act(ActionType.MOVE, direction="east"),  # shop
            _act(ActionType.TRADE, npc="marlo", item="brass_lamp", mode="sell"),  # +3 coins -> 8
            _act(ActionType.TRADE, npc="marlo", item="iron_key", mode="buy"),  # -4 coins -> 4
            _act(ActionType.TRADE, npc="marlo", item="matches", mode="buy"),  # -2 coins -> 2
            _act(ActionType.MOVE, direction="west"),  # hall
            _act(ActionType.USE, item="iron_key", target="up"),
            _act(ActionType.MOVE, direction="up"),  # tower_stairs
            _act(ActionType.USE, item="brass_key", target="up"),
            _act(ActionType.MOVE, direction="up"),  # lantern_room
            _act(ActionType.USE, item="matches"),
        ]

        updated, res = engine.execute_actions(session, walkthrough)
        assert len(res) == len(walkthrough)
        assert all(r.valid for r in res)
        assert updated.player.room == "lantern_room"
        assert updated.player.flags.get("beacon_lit") is True
        assert updated.player.status == GameStatus.WON
