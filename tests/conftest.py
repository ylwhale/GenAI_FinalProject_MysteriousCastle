import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from backend.engine import Engine, load_world  # noqa: E402


@pytest.fixture
def world():
    return load_world()


@pytest.fixture
def engine(world):
    return Engine(world)


def play(engine, steps):
    """Apply (action, args, actor) steps and assert each succeeds."""
    for step in steps:
        action, args, actor = (list(step) + [{}, "player"])[:3] if len(step) < 3 else step
        out = engine.apply(action, args, actor=actor)
        assert out.ok, f"{action} {args} by {actor} failed: {out.reason} {out.message}"
    return engine.state


PEACEFUL_ROUTE = [
    ("talk_to", {"npc": "aldric"}, "player"),
    ("give_iron_key", {}, "aldric"),
    ("open_door", {"door": "courtyard_gate"}, "player"),
    ("enter_area", {"area": "courtyard"}, "player"),
    ("open_chest", {}, "player"),
    ("reveal_fountain_hint", {}, "tomas"),
    ("search_fountain", {}, "player"),
    ("open_door", {"door": "library_door"}, "player"),
    ("enter_area", {"area": "library"}, "player"),
    ("reveal_brazier_order", {}, "elowen"),
    ("light_brazier", {"brazier": "sun"}, "player"),
    ("light_brazier", {"brazier": "moon"}, "player"),
    ("light_brazier", {"brazier": "star"}, "player"),
    ("take_rune", {}, "player"),
    ("enter_area", {"area": "courtyard"}, "player"),
    ("open_door", {"door": "crypt_seal"}, "player"),
    ("enter_area", {"area": "crypt"}, "player"),
    ("negotiate_shadow", {}, "shadow"),
]
