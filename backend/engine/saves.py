"""Save/load with strict validation (schema, invariants, checksum, slot names).

Format version 3 is the three-level expansion. Version 2 saves (v2, "The Shadow Beneath") are migrated on
load as docs/expansion_rules.md (Saves) describes, after their checksum is verified and before the strict
schema check; the migrated state must pass the invariants like any other, or the load is refused.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from pathlib import Path

from .names import DEFAULT_PLAYER_NAME, name_problem
from .rules import check_invariants
from .state import ALL_FLAGS, GUARDIANS_MAX_HP, HOLLOW_KNIGHT_MAX_HP, SHADOW_MAX_HP, GameState

SAVE_FORMAT = "mysterious-castle-save"
SAVE_VERSION = 3
MIGRATABLE_VERSIONS = (2,)   # older formats that load_game migrates to SAVE_VERSION
SLOT_RE = re.compile(r"^(slot[1-3]|autosave)$")
MAX_SAVE_BYTES = 512 * 1024


# The flags of a version 2 state (commit 928bb5e), exactly.
V2_FLAGS: frozenset[str] = frozenset({
    "met_aldric", "met_tomas", "met_elowen", "met_shadow", "knight_trust", "key_stolen", "gate_open",
    "visited_courtyard", "tomas_hint", "fountain_searched", "chest_opened", "library_open", "visited_library",
    "knows_brazier_order", "reliquary_open", "rune_taken", "crypt_open", "visited_crypt", "aldric_offended",
})
V2_STATE_KEYS: frozenset[str] = frozenset({
    "location", "health", "max_health", "inventory", "flags", "shadow_hp", "braziers_lit", "ending", "turn",
    "history", "memory", "notes", "player_name",
})


class SaveError(ValueError):
    pass


def migrate_v2_state(data) -> dict:
    """A version 2 state dict as a version 3 one: every new flag False, the Hollow Knight and the guardians at
    full strength, crypt_open -> stair_open (the sun seal replaced the crypt seal), a player in the old crypt
    moved to the Eastern Staircase (its visit flag with them, so Corvin's Prison is still unvisited), a Shadow
    wounded in the old crypt whole again (it waits in Corvin's Prison now, and a foe is only wounded where it
    stands), the ending ids unchanged. The result is validated by GameState.from_dict and the invariants as usual."""
    if not isinstance(data, dict) or not set(data) <= V2_STATE_KEYS:
        raise SaveError("invalid state: not a version 2 state")
    old_flags = data.get("flags")
    if (not isinstance(old_flags, dict) or set(old_flags) != V2_FLAGS
            or not all(isinstance(v, bool) for v in old_flags.values())):
        raise SaveError("invalid state: flags must contain exactly the version 2 flags")
    flags = {name: False for name in ALL_FLAGS}
    for name, value in old_flags.items():
        if name in flags:
            flags[name] = value
    flags["stair_open"] = old_flags["crypt_open"]
    flags["visited_east_stair"] = old_flags["visited_crypt"]
    flags["visited_crypt"] = False
    state = dict(data)
    state["flags"] = flags
    state["knight_hp"] = HOLLOW_KNIGHT_MAX_HP
    state["guardians_hp"] = GUARDIANS_MAX_HP
    if state.get("location") == "crypt":
        state["location"] = "east_stair"
    hp = state.get("shadow_hp")   # a fallen one (0) stays: such a save is refused by the invariants
    if isinstance(hp, int) and not isinstance(hp, bool) and 0 < hp < SHADOW_MAX_HP:
        state["shadow_hp"] = SHADOW_MAX_HP
    return state


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def checksum(state: dict, player: dict) -> str:
    return hashlib.sha256(_canonical({"state": state, "player": player}).encode()).hexdigest()


def _validate_player(player) -> dict:
    if not isinstance(player, dict):
        raise SaveError("player must be an object")
    out = {}
    for key in ("position", "rotation"):
        vec = player.get(key, [0.0, 0.0, 0.0])
        if (not isinstance(vec, list) or len(vec) != 3
                or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) < 10_000 for x in vec)):
            raise SaveError(f"player.{key} must be three finite numbers")
        out[key] = [float(x) for x in vec]
    return out


def slot_path(data_dir: Path, slot: str) -> Path:
    if not isinstance(slot, str) or not SLOT_RE.match(slot):
        raise SaveError("invalid slot name")  # also blocks path traversal
    return Path(data_dir) / "saves" / f"{slot}.json"


def save_game(data_dir: Path, slot: str, state: GameState, player: dict, world) -> dict:
    violations = check_invariants(state, world)
    if violations:
        raise SaveError(f"refusing to save an invalid state: {violations}")
    player = _validate_player(player)
    path = slot_path(data_dir, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    state_dict = state.to_dict()
    record = {
        "format": SAVE_FORMAT,
        "version": SAVE_VERSION,
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "location": state.location,
        "turn": state.turn,
        "state": state_dict,
        "player": player,
        "checksum": checksum(state_dict, player),
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=1), encoding="utf-8")
    os.replace(tmp, path)  # atomic on POSIX: no half-written saves
    return {"slot": slot, "saved_at": record["saved_at"], "location": state.location, "turn": state.turn}


def load_game(data_dir: Path, slot: str, world) -> tuple[GameState, dict]:
    path = slot_path(data_dir, slot)
    if not path.is_file():
        raise SaveError("no save in that slot")
    if path.stat().st_size > MAX_SAVE_BYTES:
        raise SaveError("save file too large")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SaveError("save file is corrupted") from exc
    if not isinstance(record, dict) or record.get("format") != SAVE_FORMAT:
        raise SaveError("not a Mysterious Castle save")
    version = record.get("version")
    if isinstance(version, bool) or version not in (SAVE_VERSION, *MIGRATABLE_VERSIONS):
        raise SaveError("unsupported save version")
    state_dict, player = record.get("state"), record.get("player")
    if record.get("checksum") != checksum(state_dict, player):
        raise SaveError("checksum mismatch: save was modified or damaged")
    migrated = version != SAVE_VERSION
    if migrated:
        state_dict = migrate_v2_state(state_dict)
    try:
        state = GameState.from_dict(state_dict, world)
    except ValueError as exc:
        raise SaveError(f"invalid state: {exc}") from exc
    violations = check_invariants(state, world)
    if violations:
        if migrated:
            raise SaveError(f"this version {version} save cannot be continued in this version of the tale: "
                            f"the migrated state violates game invariants: {violations}")
        raise SaveError(f"save violates game invariants: {violations}")
    return state, _validate_player(player)


def list_saves(data_dir: Path, world=None) -> list[dict]:
    """The slot list. Every existing save reports its format "version" and whether it can be loaded
    ("compatible"; an unreadable or incompatible save is also "corrupted", so a client that only knows that
    key does not offer it). With `world` the save is fully validated (checksum, migration, invariants), the
    reason is given as "problem" and the location is the (migrated) state's."""
    result = []
    for slot in ("autosave", "slot1", "slot2", "slot3"):
        path = slot_path(data_dir, slot)
        entry = {"slot": slot, "exists": path.is_file()}
        if entry["exists"]:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                entry.update({"saved_at": record.get("saved_at"), "location": record.get("location"), "turn": record.get("turn")})
                name = (record.get("state") or {}).get("player_name", DEFAULT_PLAYER_NAME)
                # Shown in the slot list only; the full validation happens when the save is loaded.
                entry["player_name"] = name if isinstance(name, str) and not name_problem(name) else DEFAULT_PLAYER_NAME
                version = record.get("version")
                entry["version"] = version if isinstance(version, int) and not isinstance(version, bool) else None
                if record.get("format") != SAVE_FORMAT:
                    problem = "not a Mysterious Castle save"
                elif entry["version"] not in (SAVE_VERSION, *MIGRATABLE_VERSIONS):
                    problem = "unsupported save version"
                else:
                    problem = ""
                if not problem and world is not None:
                    try:
                        state, _ = load_game(data_dir, slot, world)
                        entry["location"] = state.location
                        entry["location_name"] = world.location_name(state.location)
                    except SaveError as exc:
                        problem = str(exc)
                entry["compatible"] = not problem
                entry["migrates"] = not problem and entry["version"] != SAVE_VERSION
                if problem:
                    entry["problem"] = problem
                    entry["corrupted"] = True
            except Exception:
                entry["corrupted"] = True
                entry["compatible"] = False
        result.append(entry)
    return result
