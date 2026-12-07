"""HTTP API tests: a real server thread on a free port, no model."""
import json
import socket
import threading
import urllib.error
import urllib.request

import pytest

from backend.server import Backend, make_handler
from http.server import ThreadingHTTPServer

TOKEN = "test-token"


@pytest.fixture
def server(tmp_path):
    backend = Backend(tmp_path, None, use_model=False)
    ref = {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(backend, TOKEN, ref))
    ref["server"] = srv
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", backend
    srv.shutdown()
    srv.server_close()


def call(base, method, path, body=None, token=TOKEN):
    data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json", "X-Session-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_binds_loopback_only(server):
    base, _ = server
    assert base.startswith("http://127.0.0.1:")


def test_auth_required(server):
    base, _ = server
    assert call(base, "GET", "/health", token="")[0] == 200
    assert call(base, "GET", "/state", token="wrong")[0] == 401
    assert call(base, "POST", "/action", {"action": "open_chest"}, token="")[0] == 401


def test_rejects_large_and_bad_bodies(server):
    base, _ = server
    req = urllib.request.Request(base + "/dialogue", data=b"x" * 20000, method="POST", headers={"X-Session-Token": TOKEN})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 413
    req = urllib.request.Request(base + "/dialogue", data=b"[not json", method="POST", headers={"X-Session-Token": TOKEN})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 400


def test_player_cannot_call_npc_actions_over_http(server):
    base, backend = server
    code, r = call(base, "POST", "/action", {"action": "give_iron_key"})
    assert code == 200 and not r["ok"] and r["reason"] == "unknown_action"
    assert not backend.engine.state.has("iron_key")


def test_full_playthrough_over_http_and_save_load(server):
    base, backend = server
    assert call(base, "POST", "/new_game")[1]["state"]["stage"] == "speak_with_knight"
    assert call(base, "POST", "/talk", {"npc": "aldric"})[1]["ok"]
    r = call(base, "POST", "/dialogue", {"npc": "aldric", "text": "Please, sir knight, may I have the key? I want to end the curse."})[1]
    assert r["applied_action"] == "give_iron_key" and r["state"]["stage"] == "open_gate"
    steps = [("open_door", {"door": "courtyard_gate"}), ("enter_area", {"area": "courtyard"}), ("open_chest", {}),
             ("search_fountain", {}), ("open_door", {"door": "library_door"}), ("enter_area", {"area": "library"}),
             ("read_book", {"book": "vigil_verse"})]
    for action, args in steps:
        r = call(base, "POST", "/action", {"action": action, "args": args})[1]
        assert r["ok"], (action, r)
    # save mid-game, keep playing, then load and confirm rollback
    assert call(base, "POST", "/save", {"slot": "slot1", "player": {"position": [1, 0, 2], "rotation": [0, 0, 0]}})[1]["ok"]
    for b in ("sun", "moon", "star"):
        assert call(base, "POST", "/action", {"action": "light_brazier", "args": {"brazier": b}})[1]["ok"]
    r = call(base, "POST", "/load", {"slot": "slot1"})[1]
    assert r["ok"] and r["state"]["braziers_lit"] == [] and r["player"]["position"] == [1.0, 0.0, 2.0]
    for b in ("sun", "moon", "star"):
        call(base, "POST", "/action", {"action": "light_brazier", "args": {"brazier": b}})
    for action, args in [("take_rune", {}), ("enter_area", {"area": "courtyard"}), ("open_door", {"door": "crypt_seal"}), ("enter_area", {"area": "crypt"})]:
        assert call(base, "POST", "/action", {"action": action, "args": args})[1]["ok"]
    r = call(base, "POST", "/dialogue", {"npc": "shadow", "text": "I offer you the Rune of Dawn. Be at peace."})[1]
    assert r["state"]["ending"] == "peaceful_victory"
    ep = call(base, "POST", "/narrate", {"kind": "epilogue"})[1]
    assert ep["ok"] and ep["ending"] == "peaceful_victory" and ep["text"]
    assert call(base, "POST", "/dialogue", {"npc": "shadow", "text": "hello"})[1]["reason"] == "game_over"


def test_save_slot_traversal_blocked(server):
    base, _ = server
    r = call(base, "POST", "/save", {"slot": "../../evil", "player": {}})[1]
    assert not r["ok"]
    r = call(base, "POST", "/load", {"slot": "/etc/passwd"})[1]
    assert not r["ok"]


def test_dialogue_with_absent_npc_rejected(server):
    base, _ = server
    r = call(base, "POST", "/dialogue", {"npc": "shadow", "text": "hi"})[1]
    assert not r["ok"] and r["reason"] == "npc_not_present"


def _walk_to_crypt(base, backend):
    """Put the HTTP game in the crypt with the Shadow at full strength (engine steps, no model)."""
    from tests.conftest import PEACEFUL_ROUTE, play
    call(base, "POST", "/new_game")
    play(backend.engine, PEACEFUL_ROUTE[:-1])
    assert backend.engine.state.location == "crypt" and backend.engine.state.shadow_hp == 60


def test_swing_numbers_apply_each_blow_once(server):
    """A swing number is applied once: a repeat (a double click, a retried request) deals no second blow."""
    base, backend = server
    _walk_to_crypt(base, backend)
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 40 and r["state"]["health"] == 85
    for repeat in (1, 1, 0.0 + 1):
        r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": repeat}})[1]
        assert not r["ok"] and r["reason"] == "duplicate_swing"
        assert r["state"]["shadow_hp"] == 40 and r["state"]["health"] == 85
    for bad in (0, -3, 1.5, "2", True, None, [2], 10**7, float("inf"), float("nan")):
        r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": bad}})[1]
        assert not r["ok"] and r["reason"] == "bad_swing", bad
    assert backend.engine.state.shadow_hp == 40
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 2}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 20
    # a stale number (lower than the last applied) is a repeat too
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1]
    assert r["reason"] == "duplicate_swing" and r["state"]["shadow_hp"] == 20


def test_swing_numbers_restart_after_new_game_and_load(server):
    base, backend = server
    _walk_to_crypt(base, backend)
    assert call(base, "POST", "/save", {"slot": "slot2", "player": {"position": [24, 0, -10], "rotation": [0, 0, 0]}})[1]["ok"]
    assert call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1]["ok"]
    assert call(base, "POST", "/load", {"slot": "slot2"})[1]["ok"]
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 40  # the loaded game starts counting again
    _walk_to_crypt(base, backend)
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 40


def test_simultaneous_repeats_of_one_swing_deal_one_blow(server):
    base, backend = server
    _walk_to_crypt(base, backend)
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 1}})[1])) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(1 for r in results if r["ok"]) == 1
    assert sum(1 for r in results if r["reason"] == "duplicate_swing") == 5
    assert backend.engine.state.shadow_hp == 40 and backend.engine.state.health == 85


def test_swing_without_number_still_works(server):
    """Old clients and the evaluation harness send fight_shadow without a swing number; that path is unchanged."""
    base, backend = server
    _walk_to_crypt(base, backend)
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 40
