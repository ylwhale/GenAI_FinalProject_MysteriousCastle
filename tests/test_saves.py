import json

import pytest

from backend.engine.saves import (
    SAVE_FORMAT, SAVE_VERSION, SaveError, checksum, list_saves, load_game, save_game, slot_path,
)
from tests.conftest import PEACEFUL_ROUTE, play


def test_roundtrip(tmp_path, engine, world):
    play(engine, PEACEFUL_ROUTE[:8])
    save_game(tmp_path, "slot1", engine.state, {"position": [1, 2, 3], "rotation": [0, 1.5, 0]}, world)
    state, player = load_game(tmp_path, "slot1", world)
    assert state.to_dict() == engine.state.to_dict()
    assert player["position"] == [1.0, 2.0, 3.0]
    assert [s["slot"] for s in list_saves(tmp_path) if s["exists"]] == ["slot1"]
    assert json.loads(slot_path(tmp_path, "slot1").read_text())["version"] == SAVE_VERSION == 3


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
    for version in (SAVE_VERSION, 2):  # the current format, and a version 2 save on its way through the migration
        record = {"format": "mysterious-castle-save", "version": version, "state": {"health": "lots"}, "player": {}}
        record["checksum"] = checksum(record["state"], record["player"])
        path.write_text(json.dumps(record))
        with pytest.raises(SaveError, match="invalid state"):
            load_game(tmp_path, "autosave", world)


@pytest.mark.parametrize("version", [1, 4, "3", True, None])
def test_unsupported_versions_rejected(tmp_path, engine, world, version):
    save_game(tmp_path, "slot1", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "slot1")
    record = json.loads(path.read_text())
    record["version"] = version
    path.write_text(json.dumps(record))
    with pytest.raises(SaveError, match="version"):
        load_game(tmp_path, "slot1", world)
    entry = next(s for s in list_saves(tmp_path) if s["slot"] == "slot1")
    assert entry["compatible"] is False and entry["corrupted"] is True and entry["problem"] == "unsupported save version"


def test_slot_list_reports_version_and_compatibility(tmp_path, engine, world):
    play(engine, PEACEFUL_ROUTE[:8])
    save_game(tmp_path, "slot2", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "autosave")
    path.write_text("{not json")
    for listing in (list_saves(tmp_path), list_saves(tmp_path, world)):
        by_slot = {s["slot"]: s for s in listing}
        assert by_slot["slot2"]["version"] == SAVE_VERSION and by_slot["slot2"]["compatible"] is True
        assert by_slot["slot2"]["migrates"] is False and "corrupted" not in by_slot["slot2"]
        assert by_slot["slot2"]["location"] == engine.state.location
        assert by_slot["autosave"]["corrupted"] is True and by_slot["autosave"]["compatible"] is False
        assert not by_slot["slot1"]["exists"] and "version" not in by_slot["slot1"]
    assert list_saves(tmp_path, world)[2]["location_name"] == world.location_name(engine.state.location)


def test_slot_list_with_the_world_catches_a_cheat_the_header_hides(tmp_path, engine, world):
    save_game(tmp_path, "slot3", engine.state, {"position": [0, 0, 0]}, world)
    path = slot_path(tmp_path, "slot3")
    record = json.loads(path.read_text())
    record["state"]["inventory"] = ["magical_rune"]
    record["checksum"] = checksum(record["state"], record["player"])
    path.write_text(json.dumps(record))
    assert record["format"] == SAVE_FORMAT
    assert list_saves(tmp_path)[3]["compatible"] is True       # the header alone looks fine
    entry = list_saves(tmp_path, world)[3]
    assert entry["compatible"] is False and entry["corrupted"] is True and "invariants" in entry["problem"]


def test_non_finite_player_position_rejected(tmp_path, engine, world):
    with pytest.raises(SaveError):
        save_game(tmp_path, "slot1", engine.state, {"position": [float("nan"), 0, 0]}, world)
