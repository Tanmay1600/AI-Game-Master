"""In-world narrator grounded strictly in validated RuleEngine results."""

import json

from pydantic import BaseModel

from game_master.llm_client import LLMClient
from game_master.models import ActionResult, ActionType, GameSession, GameStatus
from game_master.world_loader import WorldConfig


class NarratorResult(BaseModel):
    """Output of the narrator step."""

    narration: str
    raw_model_output: str = ""
    elapsed_ms: float = 0.0


class TurnNarrator:
    """Generates truthful, in-world narration from validated ActionResults."""

    def __init__(
        self,
        world: WorldConfig,
        llm_client: LLMClient | None = None,
        mock_llm: bool = True,
    ) -> None:
        self._world = world
        self._llm = llm_client
        self._mock_llm = mock_llm

    def narrate(
        self,
        session: GameSession,
        results: list[ActionResult],
        player_input: str,
    ) -> NarratorResult:
        """Narrate the outcome of validated actions."""
        if self._mock_llm or self._llm is None:
            return self._narrate_mock(session, results)
        return self._narrate_with_llm(session, results, player_input)

    def _narrate_with_llm(
        self,
        session: GameSession,
        results: list[ActionResult],
        player_input: str,
    ) -> NarratorResult:
        assert self._llm is not None
        room_cfg = self._world.rooms[session.player.room]
        room_items = session.world.room_items.get(session.player.room, [])

        shop_context = ""
        if session.player.room == self._world.shopkeeper.room:
            stock_str = ", ".join(
                f"{self._world.items[i].name} ({p} coins)"
                for i, p in session.world.shop_stock.items()
                if i in self._world.items
            )
            shop_context = (
                f"Shopkeeper {self._world.shopkeeper.name} "
                f"(personality: {self._world.shopkeeper.personality}) is here. "
                f"Stock: {stock_str or 'empty'}. "
                f"Buys at: {self._world.shopkeeper.buys_at}.\n"
            )

        results_json = json.dumps([r.model_dump() for r in results])
        system_prompt = (
            "You are the narrator of a classic text adventure game. "
            "Narrate ONLY what actually happened in the validated action results below. "
            "NEVER claim an action succeeded if valid=false. "
            "Explain rejected actions naturally in-world without mentioning JSON, codes, "
            "or errors. "
            "Keep narration vivid and concise (2-4 sentences). "
            "If status is 'won' or 'lost', include a fitting closing message."
        )
        user_prompt = (
            f"Current room: {room_cfg.name} — {room_cfg.description}\n"
            f"Exits: {', '.join(room_cfg.exits.keys())}\n"
            f"Items visible: {', '.join(room_items) or 'none'}\n"
            f"Player inventory: {', '.join(session.player.inventory) or 'empty'}\n"
            f"Health: {session.player.health}, Coins: {session.player.coins}, "
            f"Status: {session.player.status}\n"
            f"{shop_context}"
            f"Player said: {player_input}\n"
            f"Validated action results: {results_json}\n"
            "Write the narration now. /no_think"
        )

        resp = self._llm.chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.6,
            max_tokens=1500,
        )
        narration = resp.content.strip() or self._narrate_mock(session, results).narration
        return NarratorResult(
            narration=narration,
            raw_model_output=resp.raw_content,
            elapsed_ms=resp.elapsed_ms,
        )

    def _narrate_mock(
        self, session: GameSession, results: list[ActionResult]
    ) -> NarratorResult:
        parts: list[str] = []
        for res in results:
            if not res.valid:
                parts.append(self._describe_rejection(res))
            else:
                parts.append(self._describe_success(session, res))

        if session.player.status == GameStatus.WON:
            win_room = self._world.rooms[self._world.win.room].name
            win_flag = self._world.win.requires.flag
            if win_flag:
                flag_label = win_flag.replace("_", " ")
                parts.append(
                    f"With {flag_label} achieved in {win_room}, "
                    "you have won the adventure!"
                )
            else:
                parts.append(f"You have reached {win_room} and won the adventure!")
        elif session.player.status == GameStatus.LOST:
            parts.append(
                "Your strength gives out and darkness closes in. "
                "Your adventure has ended in defeat."
            )

        narration = " ".join(p for p in parts if p)
        return NarratorResult(
            narration=narration,
            raw_model_output=json.dumps({"mock_narration": narration}),
            elapsed_ms=0.2,
        )

    def _describe_success(self, session: GameSession, res: ActionResult) -> str:
        room_cfg = self._world.rooms[session.player.room]
        room_items = session.world.room_items.get(session.player.room, [])

        if res.type == ActionType.MOVE:
            item_names = [
                self._world.items[i].name for i in room_items if i in self._world.items
            ]
            items_note = f" You spot: {', '.join(item_names)}." if item_names else ""
            exits_note = f" Exits: {', '.join(room_cfg.exits.keys())}."
            return f"You move into {room_cfg.name}. {room_cfg.description}{items_note}{exits_note}"

        if res.type == ActionType.TAKE:
            item_id = res.args.get("item", "")
            name = self._world.items[item_id].name if item_id in self._world.items else item_id
            return f"You pick up the {name}."

        if res.type == ActionType.DROP:
            item_id = res.args.get("item", "")
            name = self._world.items[item_id].name if item_id in self._world.items else item_id
            return f"You set down the {name}."

        if res.type == ActionType.USE:
            item_id = res.args.get("item", "")
            name = self._world.items[item_id].name if item_id in self._world.items else item_id
            return f"You use the {name}."

        if res.type == ActionType.TALK:
            stock_items = [
                f"{self._world.items[i].name} ({p} coins)"
                for i, p in session.world.shop_stock.items()
                if i in self._world.items
            ]
            stock_text = ", ".join(stock_items) if stock_items else "nothing left on the shelves"
            return (
                f"{self._world.shopkeeper.name} beams cheerfully: "
                f"\"Welcome, traveler! Today I have: {stock_text}. "
                f"No discounts, mind you, and I buy gear at {self._world.shopkeeper.buys_at}.\""
            )

        if res.type == ActionType.TRADE:
            item_id = res.args.get("item", "")
            name = self._world.items[item_id].name if item_id in self._world.items else item_id
            mode = res.args.get("mode", "buy")
            if mode == "buy":
                return (
                    f"{self._world.shopkeeper.name} hands over the {name} "
                    "and pockets your coins with a nod."
                )
            return f"{self._world.shopkeeper.name} inspects the {name} and counts out your coins."

        if res.type == ActionType.LOOK:
            item_names = [
                self._world.items[i].name for i in room_items if i in self._world.items
            ]
            items_note = f" Visible items: {', '.join(item_names)}." if item_names else ""
            exits_note = f" Exits: {', '.join(room_cfg.exits.keys())}."
            return f"You are in {room_cfg.name}. {room_cfg.description}{items_note}{exits_note}"

        if res.type == ActionType.INVENTORY:
            if not session.player.inventory:
                return "You are carrying nothing."
            names = [
                self._world.items[i].name
                for i in session.player.inventory
                if i in self._world.items
            ]
            return f"You are carrying: {', '.join(names)}."

        return ""

    def _describe_rejection(self, res: ActionResult) -> str:
        reason = res.reason or "invalid_action"
        messages = {
            "no_exit": "There is no path leading that way.",
            "door_locked": "The door is locked tight and won't budge without the right key.",
            "item_not_here": "You don't see that item here.",
            "not_portable": "It's far too heavy to carry.",
            "inventory_full": "Your hands and pack are already full.",
            "not_in_inventory": "You aren't carrying that.",
            "already_unlocked": "That door is already unlocked.",
            "cannot_use": "Nothing happens when you try to use that.",
            "wrong_room": "This isn't the right place to use that.",
            "missing_required_item": "You're missing something else needed to use that here.",
            "npc_not_here": "There's no one here by that name to speak with.",
            "not_in_stock": "The shopkeeper doesn't have that in stock.",
            "insufficient_coins": "You don't have enough coins for that.",
            "not_sellable": "The shopkeeper isn't interested in buying that.",
        }
        return messages.get(reason, "You can't do that right now.")
