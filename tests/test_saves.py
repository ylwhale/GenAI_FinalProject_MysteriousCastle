import json

import pytest

from backend.engine.saves import SaveError, checksum, list_saves, load_game, save_game, slot_path
from tests.conftest import PEACEFUL_ROUTE, play


def test_roundtrip(tmp_path, engine, world):
    play(engine, PEACEFUL_ROUTE[:8])
    save_game(tmp_path, "slot1", engine.state, {"position": [1, 2, 3], "rotation": [0, 1.5, 0]}, world)
    state, player = load_game(tmp_path, "slot1", world)
    assert state.to_dict() == engine.state.to_dict()
    assert player["position"] == [1.0, 2.0, 3.0]
    assert [s["slot"] for s in list_saves(tmp_path) if s["exists"]] == ["slot1"]


@pytest.mark.parametrize("slot", ["../../etc/passwd", "slot4", "", "slot1/../x", None])
def test_invalid_slot_names(tmp_path, slot):
    with pytest.raises(SaveError):
        slot_path(tmp_path, slot)


def test_tampered_save_rejected(tmp_path, engine, world):
    save_game(tmp_path, "slot2", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "slot2")
    record = json.loads(path.read_text())
    record["state"]["inventory"] = ["magical_rune"]  # cheat
    path.write_text(json.dumps(record))
    with pytest.raises(SaveError, match="checksum"):
        load_game(tmp_path, "slot2", world)


def test_cheat_with_recomputed_checksum_rejected_by_invariants(tmp_path, engine, world):
    save_game(tmp_path, "slot3", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "slot3")
    record = json.loads(path.read_text())
    record["state"]["inventory"] = ["magical_rune"]
    record["checksum"] = checksum(record["state"], record["player"])
    path.write_text(json.dumps(record))
    with pytest.raises(SaveError, match="invariants"):
        load_game(tmp_path, "slot3", world)


def test_corrupted_and_wrong_types(tmp_path, engine, world):
    save_game(tmp_path, "autosave", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "autosave")
    path.write_text("{not json")
    with pytest.raises(SaveError, match="corrupted"):
        load_game(tmp_path, "autosave", world)
    record = {"format": "mysterious-castle-save", "version": 2, "state": {"health": "lots"}, "player": {}}
    record["checksum"] = checksum(record["state"], record["player"])
    path.write_text(json.dumps(record))
    with pytest.raises(SaveError, match="invalid state"):
        load_game(tmp_path, "autosave", world)


def test_non_finite_player_position_rejected(tmp_path, engine, world):
    with pytest.raises(SaveError):
        save_game(tmp_path, "slot1", engine.state, {"position": [float("nan"), 0, 0]}, world)
