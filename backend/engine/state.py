"""Authoritative game state and its strict (de)serialisation.

Inherited from HW7 `game/state.py` (health 100, location, inventory,
knight_trust, shadow_hp 60, turn, history, ending) and extended with the new
areas, puzzle state and NPC conversation memory. v3 adds the three-level
flags, the Hollow Knight's and the stone guardians' HP and the
eternal_guardian ending (docs/expansion_rules.md).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from .names import DEFAULT_PLAYER_NAME, name_problem, normalise_player_name

# Progress flags may only change False -> True (verified in Dafny, tested in pytest).
PROGRESS_FLAGS: tuple[str, ...] = (
    "met_aldric", "met_tomas", "met_elowen", "met_shadow",
    "knight_trust", "key_stolen",
    "gate_open", "visited_courtyard",
    "tomas_hint", "fountain_searched", "chest_opened",
    "library_open", "visited_library", "knows_brazier_order",
    "reliquary_open", "rune_taken",
    "visited_crypt",
    # v3, "The Curse of Morvane" (docs/expansion_rules.md). crypt_open was removed (saves are migrated).
    "met_hollow_knight",
    "visited_barracks", "visited_chapel", "visited_east_stair",
    "visited_royal_gallery", "visited_royal_hall", "visited_bedchamber", "visited_alchemy_lab",
    "visited_hall_of_memories", "visited_throne_room", "visited_hidden_stair",
    "visited_catacombs", "visited_lost_souls", "visited_guardians_hall", "visited_heart_chamber",
    "stair_open", "hidden_open", "shortcut_open", "prison_open", "heart_open",
    "found_contradiction", "knows_knight_name", "knows_guard_oath", "knows_lost_names", "read_portrait", "knows_reagent",
    "desk_searched", "crystal_awakened", "shelf_searched", "memory_seen", "decree_taken",
    "hollow_knight_redeemed", "aldric_confessed", "aldric_forgiven", "aldric_condemned", "aldric_enlisted",
    "tomas_passage_hint",
    "oath_recited", "guardians_overcome", "souls_remembered", "corvin_understood",
    "seal_truth", "seal_courage", "seal_mercy", "heart_destroyed", "vigil_taken",
)
# Mood flags may toggle.
MUTABLE_FLAGS: tuple[str, ...] = ("aldric_offended",)
ALL_FLAGS: tuple[str, ...] = PROGRESS_FLAGS + MUTABLE_FLAGS

ENDINGS: tuple[str, ...] = ("peaceful_victory", "combat_victory", "eternal_guardian", "defeat")
VICTORIES: tuple[str, ...] = ("peaceful_victory", "combat_victory", "eternal_guardian")
MAX_HEALTH = 100
SHADOW_MAX_HP = 60
HOLLOW_KNIGHT_MAX_HP = 60   # the Hollow Knight (once Sir Gareth Vane)
GUARDIANS_MAX_HP = 40       # the two stone guardians share one pool
MEMORY_LIMIT = 12        # conversation turns kept per NPC
HISTORY_LIMIT = 200
HISTORY_EVENT_LIMIT = 1000   # characters of one history event (the engine's longest message is far shorter)
HISTORY_KEYS = frozenset({"turn", "action", "args", "event"})   # one entry, exactly as Engine.apply writes it
TEXT_LIMIT = 600


def _default_flags() -> dict[str, bool]:
    return {name: False for name in ALL_FLAGS}


@dataclass
class GameState:
    location: str = "castle_gate"
    health: int = MAX_HEALTH
    max_health: int = MAX_HEALTH
    inventory: list[str] = field(default_factory=list)
    flags: dict[str, bool] = field(default_factory=_default_flags)
    shadow_hp: int = SHADOW_MAX_HP
    knight_hp: int = HOLLOW_KNIGHT_MAX_HP
    guardians_hp: int = GUARDIANS_MAX_HP
    braziers_lit: list[str] = field(default_factory=list)
    ending: str | None = None
    turn: int = 0
    history: list[dict] = field(default_factory=list)
    memory: dict[str, list[dict]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    player_name: str = DEFAULT_PLAYER_NAME   # chosen on the naming screen; untrusted text, validated (names.py)

    # ---------------------------------------------------------------- helpers
    def has(self, item: str) -> bool:
        return item in self.inventory

    def flag(self, name: str) -> bool:
        return bool(self.flags.get(name, False))

    def clone(self) -> "GameState":
        return copy.deepcopy(self)

    # ---------------------------------------------------------- serialisation
    def to_dict(self) -> dict:
        return {
            "location": self.location,
            "health": self.health,
            "max_health": self.max_health,
            "inventory": list(self.inventory),
            "flags": dict(self.flags),
            "shadow_hp": self.shadow_hp,
            "knight_hp": self.knight_hp,
            "guardians_hp": self.guardians_hp,
            "braziers_lit": list(self.braziers_lit),
            "ending": self.ending,
            "turn": self.turn,
            "history": copy.deepcopy(self.history),
            "memory": copy.deepcopy(self.memory),
            "notes": list(self.notes),
            "player_name": self.player_name,
        }

    @classmethod
    def from_dict(cls, data: dict, world) -> "GameState":
        """Strictly validate untrusted data (e.g. a save file) and build a state.

        Raises ValueError on any unexpected key, type or value. Semantic
        invariants are checked separately by `rules.check_invariants`.
        """
        if not isinstance(data, dict):
            raise ValueError("state must be an object")
        expected = set(cls().to_dict().keys())
        unknown = set(data) - expected
        missing = expected - set(data) - {"player_name"}  # saves from before the naming screen have no name
        if unknown or missing:
            raise ValueError(f"state keys mismatch (unknown={sorted(unknown)}, missing={sorted(missing)})")

        def _int(name: str, lo: int, hi: int) -> int:
            value = data[name]
            if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
                raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")
            return value

        location = data["location"]
        if not isinstance(location, str) or location not in world.locations:
            raise ValueError("unknown location")
        inventory = data["inventory"]
        if not isinstance(inventory, list) or not all(isinstance(i, str) for i in inventory):
            raise ValueError("inventory must be a list of strings")
        flags = data["flags"]
        if not isinstance(flags, dict) or set(flags) != set(ALL_FLAGS) or not all(isinstance(v, bool) for v in flags.values()):
            raise ValueError("flags must contain exactly the known boolean flags")
        braziers = data["braziers_lit"]
        if not isinstance(braziers, list) or not all(b in world.braziers for b in braziers):
            raise ValueError("invalid brazier state")
        ending = data["ending"]
        if ending is not None and ending not in ENDINGS:
            raise ValueError("unknown ending")
        history = data["history"]
        if not isinstance(history, list) or len(history) > HISTORY_LIMIT:
            raise ValueError("invalid history")
        from .rules import ALL_ACTIONS  # rules imports this module
        for entry in history:
            # The view, the recap and the epilogue read every key (found in review: a missing one broke them).
            if not (isinstance(entry, dict) and set(entry) == HISTORY_KEYS
                    and isinstance(entry["turn"], int) and not isinstance(entry["turn"], bool) and 1 <= entry["turn"] <= 10**7
                    and isinstance(entry["action"], str) and entry["action"] in ALL_ACTIONS
                    and isinstance(entry["args"], dict)
                    and isinstance(entry["event"], str) and len(entry["event"]) <= HISTORY_EVENT_LIMIT):
                raise ValueError("invalid history entry")
        memory = data["memory"]
        if not isinstance(memory, dict) or not set(memory) <= set(world.npcs):
            raise ValueError("invalid memory")
        for turns in memory.values():
            if not isinstance(turns, list) or len(turns) > MEMORY_LIMIT:
                raise ValueError("invalid memory turns")
            for t in turns:
                if not (isinstance(t, dict) and t.get("role") in ("player", "npc")
                        and isinstance(t.get("text"), str) and len(t["text"]) <= TEXT_LIMIT):
                    raise ValueError("invalid memory entry")
        notes = data["notes"]
        if not isinstance(notes, list) or not all(isinstance(n, str) and len(n) < 80 for n in notes):
            raise ValueError("invalid notes")
        player_name = data.get("player_name", DEFAULT_PLAYER_NAME)
        if (not isinstance(player_name, str) or normalise_player_name(player_name) != player_name
                or (player_name != DEFAULT_PLAYER_NAME and name_problem(player_name))):
            raise ValueError("invalid player name")

        return cls(
            location=location,
            health=_int("health", 0, MAX_HEALTH),
            max_health=_int("max_health", MAX_HEALTH, MAX_HEALTH),
            inventory=list(inventory),
            flags=dict(flags),
            shadow_hp=_int("shadow_hp", 0, SHADOW_MAX_HP),
            knight_hp=_int("knight_hp", 0, HOLLOW_KNIGHT_MAX_HP),
            guardians_hp=_int("guardians_hp", 0, GUARDIANS_MAX_HP),
            braziers_lit=list(braziers),
            ending=ending,
            turn=_int("turn", 0, 10**7),
            history=copy.deepcopy(history),
            memory=copy.deepcopy(memory),
            notes=list(notes),
            player_name=player_name,
        )
