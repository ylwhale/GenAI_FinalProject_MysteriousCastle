"""Static world registry loaded from content/world.json."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from backend.paths import content_dir


@dataclass(frozen=True)
class World:
    raw: dict

    @property
    def locations(self) -> dict:
        return self.raw["locations"]

    @property
    def doors(self) -> dict:
        return self.raw["doors"]

    @property
    def items(self) -> dict:
        return self.raw["items"]

    @property
    def npcs(self) -> dict:
        return self.raw["npcs"]

    @property
    def books(self) -> dict:
        return self.raw["books"]

    @property
    def intents(self) -> dict:
        return self.raw["intents"]

    @property
    def braziers(self) -> list[str]:
        return list(self.raw["braziers"])

    @property
    def brazier_solution(self) -> list[str]:
        return list(self.raw["brazier_solution"])

    def door_between(self, a: str, b: str) -> str | None:
        for door_id, door in self.doors.items():
            if set(door["between"]) == {a, b}:
                return door_id
        return None

    def item_name(self, item_id: str) -> str:
        return self.items.get(item_id, {}).get("name", item_id)

    def location_name(self, loc: str) -> str:
        return self.locations.get(loc, {}).get("name", loc)

    def npc_name(self, npc: str) -> str:
        return self.npcs.get(npc, {}).get("name", npc)

    def entity_names(self) -> set[str]:
        """Every proper name the game knows about (used by the hallucination check)."""
        names: set[str] = set(self.raw.get("lore_names", []))
        for section in ("locations", "items", "npcs"):
            for value in self.raw[section].values():
                names.add(value["name"])
        for door in self.doors.values():
            names.add(door["name"])
        for book in self.books.values():
            names.add(book["title"])
        names.add(self.raw.get("castle_name", ""))
        return {n for n in names if n}


@lru_cache(maxsize=4)
def _load(path: str) -> World:
    with open(path, encoding="utf-8") as fh:
        return World(json.load(fh))


def load_world(path: Path | None = None) -> World:
    return _load(str(path or content_dir() / "world.json"))
