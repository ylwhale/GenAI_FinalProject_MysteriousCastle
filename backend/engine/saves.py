"""Save/load with strict validation (schema, invariants, checksum, slot names)."""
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
from .state import GameState

SAVE_FORMAT = "mysterious-castle-save"
SAVE_VERSION = 2
SLOT_RE = re.compile(r"^(slot[1-3]|autosave)$")
MAX_SAVE_BYTES = 512 * 1024


class SaveError(ValueError):
    pass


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
    if record.get("version") != SAVE_VERSION:
        raise SaveError("unsupported save version")
    state_dict, player = record.get("state"), record.get("player")
    if record.get("checksum") != checksum(state_dict, player):
        raise SaveError("checksum mismatch: save was modified or damaged")
    try:
        state = GameState.from_dict(state_dict, world)
    except ValueError as exc:
        raise SaveError(f"invalid state: {exc}") from exc
    violations = check_invariants(state, world)
    if violations:
        raise SaveError(f"save violates game invariants: {violations}")
    return state, _validate_player(player)


def list_saves(data_dir: Path) -> list[dict]:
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
            except Exception:
                entry["corrupted"] = True
        result.append(entry)
    return result
