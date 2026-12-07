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
    assert call(base, "POST", "/action", {"action": "take_rune", "args": {}})[1]["ok"]
    # Levels I to III as in the peaceful route: world actions (with their book, vial, seal and answer arguments)
    # over HTTP, talks through /talk; the expansion's NPC actions are what the dialogue workflow proposes, so they
    # are applied by the engine for their owners here (the player cannot send them, see below).
    from tests.conftest import LEVEL1_TO_RUNE, PEACEFUL_ROUTE
    assert PEACEFUL_ROUTE[len(LEVEL1_TO_RUNE) - 1][0] == "take_rune"
    for action, args, actor in PEACEFUL_ROUTE[len(LEVEL1_TO_RUNE):-1]:
        if actor != "player":
            out = backend.engine.apply(action, args, actor=actor)
            assert out.ok, (action, out.reason, out.message)
        elif action == "talk_to":
            r = call(base, "POST", "/talk", args)[1]
            assert r["ok"] and r["npc"] == args["npc"] and r["line"], (args, r)
        else:
            r = call(base, "POST", "/action", {"action": action, "args": args})[1]
            assert r["ok"], (action, args, r)
            if action == "open_door" and args["door"] == "stair_seal":
                assert r["effects"]["voice"].startswith("Another traveler carrying another lie.")
    view = call(base, "GET", "/state")[1]["state"]
    assert view["location"] == "crypt" and view["level"] == 3 and view["verdict"] == "forgiven"
    assert all(view["seals"].values()) and view["enemies"]["hollow_knight"]["status"] == "redeemed"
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


def _route_to(route, action, nth=1):
    """The prefix of `route` before its `nth` step `action`."""
    seen = 0
    for i, step in enumerate(route):
        if step[0] == action:
            seen += 1
            if seen == nth:
                return route[:i], i
    raise AssertionError(action)


def test_one_swing_counter_for_the_knight_the_guardians_and_the_shadow(server):
    """fight_hollow_knight and fight_guardians take swing numbers like fight_shadow, on one shared counter."""
    from tests.conftest import COMBAT_ROUTE, play
    base, backend = server
    call(base, "POST", "/new_game")
    steps, i = _route_to(COMBAT_ROUTE, "fight_hollow_knight")
    play(backend.engine, steps)
    health = backend.engine.state.health
    r = call(base, "POST", "/action", {"action": "fight_hollow_knight", "args": {"swing": 1}})[1]
    assert r["ok"] and r["state"]["knight_hp"] == 40 and r["state"]["health"] == health - 12
    assert r["state"]["enemies"]["hollow_knight"] == {"hp": 40, "max_hp": 60, "status": "fighting"}
    r = call(base, "POST", "/action", {"action": "fight_hollow_knight", "args": {"swing": 1}})[1]
    assert r["reason"] == "duplicate_swing" and r["state"]["knight_hp"] == 40
    for bad in (0, 1.5, "2", True):
        assert call(base, "POST", "/action", {"action": "fight_hollow_knight", "args": {"swing": bad}})[1]["reason"] == "bad_swing"
    for n in (2, 3):
        assert call(base, "POST", "/action", {"action": "fight_hollow_knight", "args": {"swing": n}})[1]["ok"]
    assert backend.engine.state.knight_hp == 0 and backend.engine.state.ending is None
    steps, j = _route_to(COMBAT_ROUTE, "fight_guardians")
    play(backend.engine, COMBAT_ROUTE[i + 3:j])
    r = call(base, "POST", "/action", {"action": "fight_guardians", "args": {"swing": 3}})[1]
    assert r["reason"] == "duplicate_swing" and r["state"]["guardians_hp"] == 40   # the counter is shared
    r = call(base, "POST", "/action", {"action": "fight_guardians", "args": {"swing": 4}})[1]
    assert r["ok"] and r["state"]["guardians_hp"] == 20
    assert call(base, "POST", "/action", {"action": "fight_guardians", "args": {"swing": 5}})[1]["ok"]
    assert backend.engine.state.flag("guardians_overcome")
    steps, k = _route_to(COMBAT_ROUTE, "fight_shadow")
    play(backend.engine, COMBAT_ROUTE[j + 2:k])
    assert call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 5}})[1]["reason"] == "duplicate_swing"
    r = call(base, "POST", "/action", {"action": "fight_shadow", "args": {"swing": 6}})[1]
    assert r["ok"] and r["state"]["shadow_hp"] == 40
    # without a number the old path still works for every fight
    assert call(base, "POST", "/action", {"action": "fight_shadow", "args": {}})[1]["ok"]
    assert backend.engine.state.shadow_hp == 20


def test_swing_numbers_are_not_taken_from_other_actions(server):
    """Only the three fights read a swing number; elsewhere it is an ordinary (ignored) argument."""
    base, backend = server
    call(base, "POST", "/new_game")
    r = call(base, "POST", "/action", {"action": "enter_area", "args": {"area": "barracks", "swing": 7}})[1]
    assert r["ok"] and backend.last_swing == 0


def test_talk_to_the_hollow_knight_only_in_the_throne_room(server):
    from tests.conftest import COMBAT_ROUTE, play
    base, backend = server
    call(base, "POST", "/new_game")
    r = call(base, "POST", "/talk", {"npc": "hollow_knight"})[1]
    assert not r["ok"] and r["reason"] == "npc_not_present"
    assert call(base, "POST", "/dialogue", {"npc": "hollow_knight", "text": "hi"})[1]["reason"] == "npc_not_present"
    play(backend.engine, _route_to(COMBAT_ROUTE, "fight_hollow_knight")[0])
    assert backend.engine.state.location == "throne_room"
    r = call(base, "POST", "/talk", {"npc": "hollow_knight"})[1]
    assert r["ok"] and r["npc"] == "hollow_knight" and r["npc_name"] == "The Hollow Knight"
    assert r["npc_title"] == "Guardian of the Throne" and r["line"]
    assert backend.engine.state.flag("met_hollow_knight")


def test_new_world_actions_take_their_arguments_over_http(server):
    from tests.conftest import PEACEFUL_ROUTE, play
    base, backend = server
    call(base, "POST", "/new_game")
    route = PEACEFUL_ROUTE
    lab = next(i for i, st in enumerate(route) if st[0] == "use_reagent")
    play(backend.engine, route[:lab])
    r = call(base, "POST", "/action", {"action": "use_reagent", "args": {"vial": "gold"}})[1]
    assert not r["ok"] and r["reason"] == "invalid_argument"
    health = backend.engine.state.health
    r = call(base, "POST", "/action", {"action": "use_reagent", "args": {"vial": "violet"}})[1]
    assert r["ok"] and r["state"]["health"] == health - 10 and not backend.engine.state.has("memory_crystal")
    r = call(base, "POST", "/action", {"action": "use_reagent", "args": {"vial": "silver"}})[1]
    assert r["ok"] and "memory_crystal" in [i["id"] for i in r["state"]["inventory"]]
    truth = next(i for i, st in enumerate(route) if st[0] == "activate_seal")
    play(backend.engine, route[lab + 1:truth])
    for answer in ("corvin", "aldric", "", None):
        args = {"seal": "truth"} if answer is None else {"seal": "truth", "answer": answer}
        r = call(base, "POST", "/action", {"action": "activate_seal", "args": args})[1]
        assert not r["ok"] and r["reason"] == "wrong_answer" and not r["state"]["seals"]["truth"]
    r = call(base, "POST", "/action", {"action": "activate_seal", "args": {"seal": "sun", "answer": "council"}})[1]
    assert r["reason"] == "invalid_argument"
    r = call(base, "POST", "/action", {"action": "activate_seal", "args": {"seal": "truth", "answer": "council"}})[1]
    assert r["ok"] and r["state"]["seals"]["truth"]
    r = call(base, "POST", "/action", {"action": "read_book", "args": {"book": "royal_decree"}})[1]
    assert r["ok"] and r["effects"]["title"] == "Royal Decree"     # carried evidence reads anywhere
    r = call(base, "POST", "/action", {"action": "read_book", "args": {"book": "lab_notes"}})[1]
    assert not r["ok"] and r["reason"] == "wrong_location"


@pytest.mark.parametrize("action", ["aldric_confesses", "forgive_aldric", "condemn_aldric", "enlist_aldric",
                                    "reveal_passage", "hollow_knight_remembers", "acknowledge_sacrifice",
                                    "negotiate_shadow"])
def test_the_new_npc_actions_cannot_be_sent_over_http(server, action):
    from tests.conftest import PEACEFUL_ROUTE, play
    base, backend = server
    call(base, "POST", "/new_game")
    play(backend.engine, PEACEFUL_ROUTE[:-1])
    before = backend.engine.state.to_dict()
    code, r = call(base, "POST", "/action", {"action": action})
    assert code == 200 and not r["ok"] and r["reason"] == "unknown_action"
    assert backend.engine.state.to_dict() == before


def test_slot_list_reports_the_save_version(server):
    base, backend = server
    call(base, "POST", "/new_game")
    assert call(base, "POST", "/save", {"slot": "slot3", "player": {"position": [0, 0, 0], "rotation": [0, 0, 0]}})[1]["ok"]
    saves = {s["slot"]: s for s in call(base, "GET", "/saves")[1]["saves"]}
    assert saves["slot3"]["version"] == 3 and saves["slot3"]["compatible"] is True and saves["slot3"]["migrates"] is False
    assert saves["slot3"]["location_name"] == backend.world.location_name("castle_gate")
    assert not saves["slot1"]["exists"]
