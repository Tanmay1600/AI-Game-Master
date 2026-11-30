"""Deterministic rule engine enforcing all game mechanics without any LLM."""

from game_master.models import (
    ActionRequest,
    ActionResult,
    ActionType,
    GameSession,
    GameStatus,
)
from game_master.world_loader import WorldConfig


class RuleEngine:
    """Validates and executes structured actions against WorldConfig and GameSession."""

    def __init__(self, world: WorldConfig) -> None:
        self._world = world

    @property
    def world(self) -> WorldConfig:
        return self._world

    def execute_actions(
        self, session: GameSession, actions: list[ActionRequest]
    ) -> tuple[GameSession, list[ActionResult]]:
        """Execute actions sequentially, stopping at the first invalid action or game end."""
        working = session.model_copy(deep=True)
        results: list[ActionResult] = []

        if working.player.status != GameStatus.PLAYING:
            return working, results

        for action in actions:
            result = self._execute_single(working, action)
            results.append(result)
            if not result.valid or working.player.status != GameStatus.PLAYING:
                break

        return working, results

    def _execute_single(self, session: GameSession, action: ActionRequest) -> ActionResult:
        handlers = {
            ActionType.MOVE: self._handle_move,
            ActionType.TAKE: self._handle_take,
            ActionType.DROP: self._handle_drop,
            ActionType.USE: self._handle_use,
            ActionType.TALK: self._handle_talk,
            ActionType.TRADE: self._handle_trade,
            ActionType.LOOK: self._handle_look,
            ActionType.INVENTORY: self._handle_inventory,
        }
        handler = handlers[action.type]
        reason = handler(session, action.args)
        if reason is not None:
            return ActionResult(type=action.type, args=action.args, valid=False, reason=reason)

        self._update_game_status(session)
        return ActionResult(type=action.type, args=action.args, valid=True, reason=None)

    def _handle_move(self, session: GameSession, args: dict) -> str | None:
        player = session.player
        current_room = self._world.rooms[player.room]
        direction = args.get("direction")
        target_room_arg = args.get("room")

        resolved_dir: str | None = None
        resolved_room: str | None = None

        if isinstance(direction, str) and direction.strip():
            dir_key = direction.strip().lower()
            for exit_dir, dest in current_room.exits.items():
                if exit_dir.lower() == dir_key:
                    resolved_dir = exit_dir
                    resolved_room = dest
                    break
        elif isinstance(target_room_arg, str) and target_room_arg.strip():
            room_query = target_room_arg.strip().lower()
            for exit_dir, dest in current_room.exits.items():
                dest_name = self._world.rooms[dest].name.lower()
                if dest.lower() == room_query or dest_name == room_query:
                    resolved_dir = exit_dir
                    resolved_room = dest
                    break
        else:
            return "missing_destination"

        if resolved_dir is None or resolved_room is None:
            return "no_exit"

        unlocked = session.world.unlocked_exits.get(player.room, [])
        if resolved_dir in current_room.locked and resolved_dir not in unlocked:
            return "door_locked"

        player.room = resolved_room
        dest_cfg = self._world.rooms[resolved_room]
        if dest_cfg.on_enter_health_delta != 0:
            self._apply_health_delta(session, dest_cfg.on_enter_health_delta)
        return None

    def _handle_take(self, session: GameSession, args: dict) -> str | None:
        item_id = args.get("item")
        if not isinstance(item_id, str) or not item_id.strip():
            return "missing_item"

        player = session.player
        room_items = session.world.room_items.get(player.room, [])
        if item_id not in room_items:
            return "item_not_here"

        item_cfg = self._world.items.get(item_id)
        if item_cfg is None:
            return "unknown_item"
        if not item_cfg.portable:
            return "not_portable"
        if len(player.inventory) >= self._world.rules.max_inventory:
            return "inventory_full"

        room_items.remove(item_id)
        player.inventory.append(item_id)
        return None

    def _handle_drop(self, session: GameSession, args: dict) -> str | None:
        item_id = args.get("item")
        if not isinstance(item_id, str) or not item_id.strip():
            return "missing_item"

        player = session.player
        if item_id not in player.inventory:
            return "not_in_inventory"

        player.inventory.remove(item_id)
        session.world.room_items.setdefault(player.room, []).append(item_id)
        return None

    def _handle_use(self, session: GameSession, args: dict) -> str | None:
        item_id = args.get("item")
        if not isinstance(item_id, str) or not item_id.strip():
            return "missing_item"

        player = session.player
        if item_id not in player.inventory:
            return "not_in_inventory"

        target = args.get("target")
        target_str = target.strip().lower() if isinstance(target, str) and target.strip() else None

        # 1. Check if item unlocks a door in the current room
        current_room = self._world.rooms[player.room]
        matching_locked_dirs = [
            exit_dir
            for exit_dir, key_id in current_room.locked.items()
            if key_id == item_id
        ]
        if matching_locked_dirs:
            chosen_dir = self._match_locked_direction(
                matching_locked_dirs, current_room.exits, target_str
            )
            if chosen_dir is None:
                return "invalid_target"
            unlocked = session.world.unlocked_exits.setdefault(player.room, [])
            if chosen_dir in unlocked:
                return "already_unlocked"
            unlocked.append(chosen_dir)
            return None

        # 2. Check configured data-driven item use_effect
        item_cfg = self._world.items.get(item_id)
        if item_cfg is None or item_cfg.use_effect is None:
            return "cannot_use"

        effect = item_cfg.use_effect
        if effect.required_room is not None and player.room != effect.required_room:
            return "wrong_room"

        room_items = session.world.room_items.get(player.room, [])
        for req_item in effect.required_items:
            if req_item not in player.inventory and req_item not in room_items:
                return "missing_required_item"

        if effect.health_delta != 0:
            self._apply_health_delta(session, effect.health_delta)

        if effect.sets_flag is not None:
            player.flags[effect.sets_flag] = True

        if effect.consumed:
            player.inventory.remove(item_id)

        return None

    def _match_locked_direction(
        self,
        matching_dirs: list[str],
        exits: dict[str, str],
        target_str: str | None,
    ) -> str | None:
        if target_str is None or target_str in ("door", "lock", "gate"):
            return matching_dirs[0]
        for exit_dir in matching_dirs:
            dest_room = exits[exit_dir]
            dest_name = self._world.rooms[dest_room].name.lower()
            if target_str in (exit_dir.lower(), dest_room.lower(), dest_name):
                return exit_dir
        return None

    def _handle_talk(self, session: GameSession, args: dict) -> str | None:
        npc = args.get("npc")
        if not isinstance(npc, str) or not npc.strip():
            return "missing_npc"
        if not self._is_shopkeeper_present(session, npc):
            return "npc_not_here"
        return None

    def _handle_trade(self, session: GameSession, args: dict) -> str | None:
        npc = args.get("npc")
        item_id = args.get("item")
        mode = args.get("mode")

        if not isinstance(npc, str) or not npc.strip():
            return "missing_npc"
        if not self._is_shopkeeper_present(session, npc):
            return "npc_not_here"
        if not isinstance(item_id, str) or not item_id.strip():
            return "missing_item"
        if item_id not in self._world.items:
            return "unknown_item"
        if mode not in ("buy", "sell"):
            return "invalid_trade_mode"

        player = session.player
        if mode == "buy":
            if item_id not in session.world.shop_stock:
                return "not_in_stock"
            price = session.world.shop_stock[item_id]
            if player.coins < price:
                return "insufficient_coins"
            if len(player.inventory) >= self._world.rules.max_inventory:
                return "inventory_full"
            player.coins -= price
            del session.world.shop_stock[item_id]
            player.inventory.append(item_id)
            return None

        # mode == "sell"
        if item_id not in player.inventory:
            return "not_in_inventory"
        base_price = self._world.items[item_id].price
        if base_price is None:
            base_price = self._world.shopkeeper.stock.get(item_id)
        if base_price is None:
            return "not_sellable"

        sell_price = int(base_price * self._world.rules.buy_back_ratio)
        player.inventory.remove(item_id)
        session.world.shop_stock[item_id] = base_price
        player.coins += sell_price
        return None

    def _handle_look(self, session: GameSession, args: dict) -> str | None:
        return None

    def _handle_inventory(self, session: GameSession, args: dict) -> str | None:
        return None

    def _is_shopkeeper_present(self, session: GameSession, npc: str) -> bool:
        shopkeeper = self._world.shopkeeper
        if session.player.room != shopkeeper.room:
            return False
        npc_norm = npc.strip().lower()
        return npc_norm in (shopkeeper.id.lower(), shopkeeper.name.lower())

    def _apply_health_delta(self, session: GameSession, delta: int) -> None:
        rules = self._world.rules
        new_health = session.player.health + delta
        session.player.health = max(rules.min_health, min(rules.max_health, new_health))

    def _update_game_status(self, session: GameSession) -> None:
        player = session.player
        if player.health <= self._world.rules.min_health:
            player.health = self._world.rules.min_health
            player.status = GameStatus.LOST
            return

        win_cfg = self._world.win
        if player.room == win_cfg.room:
            req_flag = win_cfg.requires.flag
            if req_flag is None or player.flags.get(req_flag, False):
                player.status = GameStatus.WON
