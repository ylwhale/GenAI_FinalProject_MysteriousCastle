"""HTTP API of the verdict confirmation (SPEC U2, POST /confirm) and the Hollow Knight's dialogue, no model."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from backend.ai.workflow import load_action_lines, load_fallback_lines
from backend.server import ROUTES, Backend, make_handler
from tests.conftest import PEACEFUL_ROUTE, play

TOKEN = "test-token"
BEFORE_VERDICT = PEACEFUL_ROUTE[:[s[0] for s in PEACEFUL_ROUTE].index("forgive_aldric")]
BEFORE_KNIGHT = PEACEFUL_ROUTE[:[s[0] for s in PEACEFUL_ROUTE].index("hollow_knight_remembers")]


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
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", "X-Session-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def pending_verdict(base, backend, text="I forgive you, Sir Aldric."):
    if not backend.engine.state.flag("aldric_confessed"):
        play(backend.engine, BEFORE_VERDICT)
    code, r = call(base, "POST", "/dialogue", {"npc": "aldric", "text": text})
    assert code == 200 and r["ok"] and r["confirm"], r
    return r


def test_confirm_route_is_authenticated(server):
    base, _ = server
    assert ROUTES[("POST", "/confirm")] == ("confirm", True)
    assert call(base, "POST", "/confirm", {"id": "x", "accept": True}, token="")[0] == 401


def test_verdict_turn_returns_a_confirmation_and_changes_nothing(server):
    base, backend = server
    play(backend.engine, BEFORE_VERDICT)
    _, before = call(base, "GET", "/state")
    r = pending_verdict(base, backend)
    c = r["confirm"]
    assert c["npc"] == "aldric" and c["action"] == "forgive_aldric" and c["question"] == "Forgive Sir Aldric?"
    assert c["accept"] and c["decline"] and isinstance(c["id"], str) and len(c["id"]) >= 12
    assert r["applied_action"] is None and r["line"] == load_fallback_lines()["aldric"]["confirm:forgive_aldric"]
    assert r["state"]["verdict"] is None and r["state"]["inventory"] == before["state"]["inventory"]
    assert not backend.engine.state.flag("aldric_forgiven")


def test_accept_applies_the_verdict_once(server):
    base, backend = server
    c = pending_verdict(base, backend)["confirm"]
    code, r = call(base, "POST", "/confirm", {"id": c["id"], "accept": True})
    assert code == 200 and r["ok"] and r["applied_action"] == "forgive_aldric", r
    assert r["state"]["verdict"] == "forgiven" and r["outcome"]["ok"] and r["confirm"] is None
    assert r["line"] in load_action_lines()["aldric"]["outcome:forgive_aldric"]
    assert {"intent_route", "proposal", "action_valid", "gen_route"} <= set(r["diagnostics"])
    code, again = call(base, "POST", "/confirm", {"id": c["id"], "accept": True})
    assert code == 200 and again == {"ok": False, "reason": "no_pending", "message": "", "state": again["state"]}


def test_decline_changes_nothing_and_ends_the_pending_verdict(server):
    base, backend = server
    c = pending_verdict(base, backend, "I condemn you for your part in the lie.")["confirm"]
    assert c["action"] == "condemn_aldric"
    before = backend.engine.state.to_dict()
    code, r = call(base, "POST", "/confirm", {"id": c["id"], "accept": False})
    assert code == 200 and r["ok"] and r["applied_action"] is None
    assert r["line"] == load_fallback_lines()["aldric"]["confirm_declined"] and r["state"]["verdict"] is None
    assert backend.engine.state.to_dict() == before
    assert call(base, "POST", "/confirm", {"id": c["id"], "accept": True})[1]["reason"] == "no_pending"


def test_unknown_id_and_bad_answers_are_refused(server):
    base, backend = server
    c = pending_verdict(base, backend)["confirm"]
    assert call(base, "POST", "/confirm", {"id": "not-the-id", "accept": True})[1]["reason"] == "no_pending"
    assert call(base, "POST", "/confirm", {"id": 12345, "accept": True})[1]["reason"] == "no_pending"
    assert call(base, "POST", "/confirm", {"id": c["id"], "accept": "yes"})[1]["reason"] == "invalid_request"
    assert call(base, "POST", "/confirm", {"id": c["id"]})[1]["reason"] == "invalid_request"
    assert not backend.engine.state.flag("aldric_forgiven")
    # the real id still works after the refused attempts
    assert call(base, "POST", "/confirm", {"id": c["id"], "accept": True})[1]["applied_action"] == "forgive_aldric"


def test_no_pending_verdict_before_any_dialogue(server):
    base, _ = server
    assert call(base, "POST", "/confirm", {"id": "x", "accept": True})[1]["reason"] == "no_pending"


@pytest.mark.parametrize("clear", ["action", "talk", "dialogue", "new_game", "load"])
def test_any_other_action_new_game_or_load_clears_the_pending_verdict(server, clear):
    base, backend = server
    if clear == "load":
        play(backend.engine, BEFORE_VERDICT)
        assert call(base, "POST", "/save", {"slot": "slot1", "player": {}})[1]["ok"]
    c = pending_verdict(base, backend)["confirm"]
    if clear == "action":
        call(base, "POST", "/action", {"action": "enter_area", "args": {"area": "barracks"}})
    elif clear == "talk":
        call(base, "POST", "/talk", {"npc": "aldric"})
    elif clear == "dialogue":
        r = call(base, "POST", "/dialogue", {"npc": "aldric", "text": "Tell me about the gate."})[1]
        assert r["confirm"] is None
    elif clear == "new_game":
        call(base, "POST", "/new_game", {})
    else:
        assert call(base, "POST", "/load", {"slot": "slot1"})[1]["ok"]
    assert call(base, "POST", "/confirm", {"id": c["id"], "accept": True})[1]["reason"] == "no_pending"
    assert not backend.engine.state.flag("aldric_forgiven")


def test_only_the_latest_verdict_is_pending(server):
    base, backend = server
    first = pending_verdict(base, backend)["confirm"]
    second = pending_verdict(base, backend, "Help me end the curse and make it right.")["confirm"]
    assert second["action"] == "enlist_aldric" and second["id"] != first["id"]
    assert call(base, "POST", "/confirm", {"id": first["id"], "accept": True})[1]["reason"] == "no_pending"
    r = call(base, "POST", "/confirm", {"id": second["id"], "accept": True})[1]
    assert r["applied_action"] == "enlist_aldric" and r["state"]["verdict"] == "enlisted"


def test_hollow_knight_talk_and_dialogue_without_a_model(server):
    base, backend = server
    play(backend.engine, BEFORE_KNIGHT)
    code, r = call(base, "POST", "/talk", {"npc": "hollow_knight"})
    assert code == 200 and r["ok"] and r["line"] == load_fallback_lines()["hollow_knight"]["greeting_again"]
    for text in ("Who are you?", "Tell me about the decree.", "Your name is Gareth Vane. Remember who you were."):
        code, r = call(base, "POST", "/dialogue", {"npc": "hollow_knight", "text": text})
        assert code == 200 and r["ok"] and r["line"], (text, r)
    assert r["applied_action"] == "hollow_knight_remembers" and backend.engine.state.flag("hollow_knight_redeemed")


def test_an_apology_after_the_theft_is_confirmed_through_the_same_route(server):
    """v4: an apology that would give Sir Aldric's trust back for good (workflow.CONDITIONAL_CONFIRM) is asked like a
    verdict; only POST /confirm applies it."""
    base, backend = server
    play(backend.engine, [PEACEFUL_ROUTE[0], ("steal_key", {}, "aldric")])
    code, r = call(base, "POST", "/dialogue", {"npc": "aldric", "text": "I'm sorry, Sir Aldric. I should not have taken your key."})
    assert code == 200 and r["ok"] and r["applied_action"] is None, r
    c = r["confirm"]
    assert c["action"] == "forgive_player" and c["accept"] == "Apologise" and c["intent"] == "apologize"
    assert r["line"] == load_fallback_lines()["aldric"]["confirm:forgive_player"]
    assert not backend.engine.state.flag("knight_trust") and backend.engine.state.flag("aldric_offended")
    code, done = call(base, "POST", "/confirm", {"id": c["id"], "accept": True})
    assert code == 200 and done["ok"] and done["applied_action"] == "forgive_player", done
    assert backend.engine.state.flag("knight_trust") and not backend.engine.state.flag("aldric_offended")
    assert done["line"] in load_action_lines()["aldric"]["outcome:forgive_player:trust"]
