"""Dynamic YAML world configuration loader and startup validator."""

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator


class WorldConfigError(Exception):
    """Raised when world.yaml is missing, malformed, or fails validation."""


class RulesConfig(BaseModel):
    """Configurable game rule boundaries."""

    max_inventory: int = Field(default=5, ge=1)
    min_health: int = Field(default=0, ge=0)
    max_health: int = Field(default=10, ge=1)
    buy_back_ratio: float = Field(default=0.5, gt=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_health_bounds(self) -> "RulesConfig":
        if self.min_health >= self.max_health:
            raise ValueError("rules.min_health must be strictly less than rules.max_health")
        return self


class UseEffectConfig(BaseModel):
    """Optional data-driven effect when an item is used."""

    health_delta: int = 0
    sets_flag: str | None = None
    required_room: str | None = None
    required_items: list[str] = Field(default_factory=list)
    consumed: bool = False


class ItemConfig(BaseModel):
    """Definition of a single item in the world."""

    name: str = Field(min_length=1)
    portable: bool = True
    price: int | None = Field(default=None, ge=0)
    description: str = ""
    use_effect: UseEffectConfig | None = None


class RoomConfig(BaseModel):
    """Definition of a room, its exits, locked doors, and initial items."""

    name: str = Field(min_length=1)
    description: str = ""
    exits: dict[str, str] = Field(default_factory=dict)
    locked: dict[str, str] = Field(default_factory=dict)
    items: list[str] = Field(default_factory=list)
    on_enter_health_delta: int = 0


class ShopkeeperConfig(BaseModel):
    """Definition of the shopkeeper NPC and initial stock."""

    id: str = Field(min_length=1)
    name: str = ""
    room: str = Field(min_length=1)
    personality: str = ""
    stock: dict[str, int] = Field(default_factory=dict)
    buys_at: str = "half price, rounded down"


class StartConfig(BaseModel):
    """Initial player state."""

    room: str = Field(min_length=1)
    health: int = Field(default=10, ge=0)
    coins: int = Field(default=5, ge=0)
    inventory: list[str] = Field(default_factory=list)


class WinRequirementsConfig(BaseModel):
    """Required world state to win the game."""

    flag: str | None = None


class WinConfig(BaseModel):
    """Win condition definition."""

    room: str = Field(min_length=1)
    requires: WinRequirementsConfig = Field(default_factory=WinRequirementsConfig)


class WorldConfig(BaseModel):
    """Complete validated world configuration."""

    rules: RulesConfig = Field(default_factory=RulesConfig)
    start: StartConfig
    rooms: dict[str, RoomConfig] = Field(min_length=1)
    items: dict[str, ItemConfig] = Field(min_length=1)
    shopkeeper: ShopkeeperConfig
    win: WinConfig

    @model_validator(mode="after")
    def validate_cross_references(self) -> "WorldConfig":
        # Validate start room and bounds
        if self.start.room not in self.rooms:
            raise ValueError(f"start.room '{self.start.room}' does not exist in rooms")
        if not (self.rules.min_health <= self.start.health <= self.rules.max_health):
            raise ValueError(
                f"start.health ({self.start.health}) must be between "
                f"{self.rules.min_health} and {self.rules.max_health}"
            )
        if len(self.start.inventory) > self.rules.max_inventory:
            raise ValueError(
                f"start.inventory exceeds rules.max_inventory ({self.rules.max_inventory})"
            )

        # Validate room exits, locked doors, and room items
        for room_id, room in self.rooms.items():
            for direction, target_room in room.exits.items():
                if target_room not in self.rooms:
                    raise ValueError(
                        f"room '{room_id}' exit '{direction}' targets unknown room '{target_room}'"
                    )
            for direction, key_id in room.locked.items():
                if direction not in room.exits:
                    raise ValueError(
                        f"room '{room_id}' has locked direction '{direction}' with no matching exit"
                    )
                if key_id not in self.items:
                    raise ValueError(
                        f"room '{room_id}' locked exit '{direction}' "
                        f"references unknown key '{key_id}'"
                    )
                if not self.items[key_id].portable:
                    raise ValueError(
                        f"key '{key_id}' for room '{room_id}' exit '{direction}' must be portable"
                    )
            for item_id in room.items:
                if item_id not in self.items:
                    raise ValueError(f"room '{room_id}' contains unknown item '{item_id}'")

        # Validate shopkeeper
        if self.shopkeeper.room not in self.rooms:
            raise ValueError(
                f"shopkeeper.room '{self.shopkeeper.room}' does not exist in rooms"
            )
        for item_id, price in self.shopkeeper.stock.items():
            if item_id not in self.items:
                raise ValueError(f"shopkeeper.stock references unknown item '{item_id}'")
            if not self.items[item_id].portable:
                raise ValueError(f"shopkeeper.stock item '{item_id}' must be portable")
            if price < 0:
                raise ValueError(f"shopkeeper.stock item '{item_id}' has negative price {price}")

        # Validate start inventory items
        for item_id in self.start.inventory:
            if item_id not in self.items:
                raise ValueError(f"start.inventory references unknown item '{item_id}'")
            if not self.items[item_id].portable:
                raise ValueError(f"start.inventory item '{item_id}' must be portable")

        # Validate item conservation (no item placed in multiple locations)
        seen_locations: dict[str, str] = {}
        for item_id in self.start.inventory:
            if item_id in seen_locations:
                raise ValueError(
                    f"item '{item_id}' duplicated in start.inventory and {seen_locations[item_id]}"
                )
            seen_locations[item_id] = "start.inventory"

        for room_id, room in self.rooms.items():
            for item_id in room.items:
                if item_id in seen_locations:
                    raise ValueError(
                        f"item '{item_id}' duplicated in room '{room_id}' "
                        f"and {seen_locations[item_id]}"
                    )
                seen_locations[item_id] = f"room '{room_id}'"

        for item_id in self.shopkeeper.stock:
            if item_id in seen_locations:
                raise ValueError(
                    f"item '{item_id}' duplicated in shopkeeper.stock and {seen_locations[item_id]}"
                )
            seen_locations[item_id] = "shopkeeper.stock"

        # Validate win condition and item use_effect references
        if self.win.room not in self.rooms:
            raise ValueError(f"win.room '{self.win.room}' does not exist in rooms")

        for item_id, item in self.items.items():
            if item.use_effect is None:
                continue
            if (
                item.use_effect.required_room is not None
                and item.use_effect.required_room not in self.rooms
            ):
                raise ValueError(
                    f"item '{item_id}' use_effect.required_room "
                    f"'{item.use_effect.required_room}' does not exist in rooms"
                )
            for req_item in item.use_effect.required_items:
                if req_item not in self.items:
                    raise ValueError(
                        f"item '{item_id}' use_effect.required_items "
                        f"references unknown item '{req_item}'"
                    )

        return self


def load_world_config(path: Path) -> WorldConfig:
    """Load and validate a world configuration YAML file."""
    if not path.exists():
        raise WorldConfigError(f"World configuration file not found: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise WorldConfigError(f"Invalid YAML in {path}: {exc}") from exc
    except OSError as exc:
        raise WorldConfigError(f"Failed to read {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise WorldConfigError(f"World configuration in {path} must be a YAML mapping")

    try:
        return WorldConfig.model_validate(data)
    except ValidationError as exc:
        raise WorldConfigError(f"World configuration validation failed: {exc}") from exc
