"""Regression tests for the v3 engine and server review (findings RE-1, RE-2, RE-4 and the HP invariants RE-3 led to).

RE-1: a dialogue turn that is still running when the player starts a new game or loads a save must not change the
      new game: not its action, not its conversation memory, not a pending verdict (a delayed fake classifier,
      or a delay after the action, holds the turn open while the game is replaced).
RE-2: a save whose history entries do not have the engine's shape is refused with a reason (it used to load and
      then break /state, /action and the epilogue with HTTP 500).
RE-4: non-string ids (a list or an object) are refused cleanly instead of answering HTTP 500 (TypeError).
HP:   damage to the Shadow, the Hollow Knight or the stone guardians needs the room where they are fought.
"""
import copy
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

import backend.ai.workflow as wf
import backend.server as server_module
from backend.engine import Engine, GameState
from backend.engine.rules import check_invariants
from backend.engine.saves import SaveError, checksum, list_saves, load_game, migrate_v2_state, save_game
from backend.engine.state import HISTORY_EVENT_LIMIT, SHADOW_MAX_HP
from backend.server import Backend, make_handler
from tests.conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, PEACEFUL_ROUTE, ROUTES, play
from tests.test_server import TOKEN, call

BEFORE_VERDICT = PEACEFUL_ROUTE[:[s[0] for s in PEACEFUL_ROUTE].index("forgive_aldric")]
KEY_REQUEST = "Please give me the iron key, I will help you."
WAIT = 10.0


@pytest.fixture
def backend(tmp_path):
    return Backend(tmp_path, None, use_model=False)


class Gate:
    """Holds a dialogue turn at one point (a stand-in for the model's time) until released."""

    def __init__(self):
        self.reached = threading.Event()
        self.release = threading.Event()

    def hold(self):
        self.reached.set()
        assert self.release.wait(WAIT), "the test never released the turn"

    def wrap(self, fn):
        def held(*args, **kwargs):
            self.hold()
            return fn(*args, **kwargs)
        return held

    def wrap_after(self, fn):
        def held(*args, **kwargs):
            result = fn(*args, **kwargs)
            self.hold()
            return result
        return held


def in_flight(backend, handler, body):
    """Run backend.<handler>(body) in a thread; returns (thread, reply dict filled when it ends)."""
    reply = {}
    t = threading.Thread(target=lambda: reply.update(getattr(backend, handler)(body)), daemon=True)
    t.start()
    return t, reply


def held_turn(backend, monkeypatch, where, npc, text):
    """A /dialogue turn held at `where`: "classify" (before the action), "after_apply" (after it, before the memory
    is written) or "after_turn" (the whole turn done, before the handler keeps its pending verdict)."""
    gate = Gate()
    if where == "classify":
        monkeypatch.setattr(wf, "route_intent", gate.wrap(wf.route_intent))
    elif where == "after_apply":
        monkeypatch.setattr(wf, "outcome_text", gate.wrap(wf.outcome_text))
    else:
        monkeypatch.setattr(server_module, "run_dialogue", gate.wrap_after(server_module.run_dialogue))
    t, reply = in_flight(backend, "dialogue", {"npc": npc, "text": text})
    assert gate.reached.wait(WAIT), "the turn never reached the held point"
    return gate, t, reply


def finish(gate, t):
    gate.release.set()
    t.join(WAIT)
    assert not t.is_alive()


# ================================================================== RE-1
def test_control_the_key_request_gives_the_key_without_a_race(backend):
    """The turn the race tests hold open does give the key when nothing interferes."""
    backend.new_game({"player_name": "Mira"})
    r = backend.dialogue({"npc": "aldric", "text": KEY_REQUEST})
    assert r["ok"] and r["applied_action"] == "give_iron_key"
    assert backend.engine.state.has("iron_key") and len(backend.engine.state.memory["aldric"]) == 2


@pytest.mark.parametrize("where", ["classify", "after_apply"])
def test_a_turn_running_across_a_new_game_leaves_the_new_game_untouched(backend, monkeypatch, where):
    backend.new_game({"player_name": "Mira"})
    gate, t, reply = held_turn(backend, monkeypatch, where, "aldric", KEY_REQUEST)
    fresh = backend.new_game({"player_name": "Nell"})
    assert fresh["state"]["turn"] == 0
    finish(gate, t)
    s = backend.engine.state
    assert s.player_name == "Nell" and s.turn == 0 and s.inventory == [] and s.history == []
    assert not s.flag("knight_trust") and s.memory == {}      # no action and no conversation memory from game A
    assert reply["ok"] is False and reply["reason"] == "game_changed"
    assert backend.pending_confirm is None


def test_a_turn_running_across_a_load_leaves_the_loaded_game_untouched(backend, monkeypatch):
    """The Shadow's answer to a peace offer (no seals: -15 HP) must not strike the game that was loaded meanwhile."""
    play(backend.engine, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    saved = backend.engine.state.to_dict()
    gate, t, reply = held_turn(backend, monkeypatch, "classify", "shadow", "I offer you peace, let us end this.")
    assert backend.load({"slot": "slot1"})["ok"]
    finish(gate, t)
    assert backend.engine.state.to_dict() == saved            # health, history and memory as saved
    assert reply["ok"] is False and reply["reason"] == "game_changed"


@pytest.mark.parametrize("where", ["classify", "after_turn"])
@pytest.mark.parametrize("swap", ["load", "new_game"])
def test_a_verdict_proposed_across_a_load_or_new_game_is_dropped(backend, monkeypatch, swap, where):
    play(backend.engine, BEFORE_VERDICT)
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    saved = backend.engine.state.to_dict()
    gate, t, reply = held_turn(backend, monkeypatch, where, "aldric", "I forgive you, Sir Aldric.")
    assert getattr(backend, swap)({"slot": "slot1"} if swap == "load" else {})["ok"]
    finish(gate, t)
    assert backend.pending_confirm is None and reply["ok"] is False and not reply.get("confirm")
    if swap == "load":
        assert backend.engine.state.to_dict() == saved
    else:
        assert backend.engine.state.memory == {} and backend.engine.state.turn == 0
        play(backend.engine, BEFORE_VERDICT)   # the new game reaches the same moment again
    cid = (reply.get("confirm") or {}).get("id", "none")
    assert backend.confirm({"id": cid, "accept": True})["reason"] == "no_pending"
    assert not backend.engine.state.flag("aldric_forgiven")


def test_a_confirmation_running_across_a_load_does_not_apply_in_the_loaded_game(backend):
    """POST /confirm takes the pending verdict of game A; a load during the answer must not get the verdict."""
    play(backend.engine, BEFORE_VERDICT)
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    r = backend.dialogue({"npc": "aldric", "text": "I forgive you, Sir Aldric."})
    assert r["ok"] and r["confirm"]["action"] == "forgive_aldric"
    gate = Gate()

    class HeldLines(dict):  # resolve_confirmation reads the fallback lines just before it applies the verdict
        def __getitem__(self, key):
            return gate.wrap(super().__getitem__)(key)

    backend.svc.fallback_lines = HeldLines(backend.svc.fallback_lines)
    t, reply = in_flight(backend, "confirm", {"id": r["confirm"]["id"], "accept": True})
    assert gate.reached.wait(WAIT)
    assert backend.load({"slot": "slot1"})["ok"]
    finish(gate, t)
    assert not backend.engine.state.flag("aldric_forgiven") and backend.engine.state.flag("aldric_confessed")
    assert reply["ok"] is False and reply["reason"] == "game_changed"


def test_a_blow_running_across_a_load_does_not_strike_in_the_loaded_game(backend):
    """The finding's last part: a fight request that passed the swing check just before a load."""
    play(backend.engine, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    saved = backend.engine.state.to_dict()
    gate, real = Gate(), backend.turn_graph

    class HeldGraph:
        def invoke(self, *args, **kwargs):
            return gate.wrap(real.invoke)(*args, **kwargs)

    backend.turn_graph = HeldGraph()
    t, reply = in_flight(backend, "action", {"action": "fight_shadow", "args": {"swing": 1}})
    assert gate.reached.wait(WAIT)
    assert backend.load({"slot": "slot1"})["ok"]
    finish(gate, t)
    assert backend.engine.state.to_dict() == saved and reply["ok"] is False and reply["reason"] == "game_changed"
    backend.turn_graph = real
    out = backend.action({"action": "fight_shadow", "args": {"swing": 1}})   # swings restart from 1 after a load
    assert out["ok"] and backend.engine.state.shadow_hp == saved["shadow_hp"] - 20


def test_a_blow_checked_after_a_load_does_not_use_up_the_loaded_games_swings(backend):
    """A fight request held before its swing check while a load runs: its swing number must not count in the loaded
    game, whose swings start from 1 again (otherwise the loaded game's first blows are refused as repeats)."""
    play(backend.engine, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    saved = backend.engine.state.to_dict()
    gate = Gate()

    class HeldBody(dict):  # the handler reads the body after it is bound to its game and before the swing check
        def get(self, *args):
            gate.hold()
            return super().get(*args)

    t, reply = in_flight(backend, "action", HeldBody(action="fight_shadow", args={"swing": 3}))
    assert gate.reached.wait(WAIT)
    assert backend.load({"slot": "slot1"})["ok"]
    finish(gate, t)
    assert reply["ok"] is False and reply["reason"] == "game_changed" and backend.last_swing == 0
    assert backend.engine.state.to_dict() == saved
    for swing in (1, 2, 3):   # the loaded game's own first three blows all land
        out = backend.action({"action": "fight_shadow", "args": {"swing": swing}})
        assert out["ok"] and out["reason"] == "", (swing, out["reason"])
    assert backend.engine.state.shadow_hp == saved["shadow_hp"] - 60


def test_a_turn_queued_behind_another_does_not_run_in_the_loaded_game(backend, monkeypatch):
    """Turn T1 of game A waits for the dialogue lock while turn T0 runs; a load replaces game A, and the loaded
    game gets a verdict of its own. When T1 finally gets the lock it must not run: it would clear that verdict."""
    play(backend.engine, BEFORE_VERDICT)
    assert backend.save({"slot": "slot1", "player": {}})["ok"]
    gate, t0, reply0 = held_turn(backend, monkeypatch, "classify", "aldric", "Tell me about the gate.")
    arrived, go = threading.Event(), threading.Event()
    real_lock = backend.dialogue_lock

    class QueuedLock:  # lets T1 reach the lock, then holds it there until the loaded game's verdict is pending
        def __enter__(self):
            if threading.current_thread().name == "queued":
                arrived.set()
                assert go.wait(WAIT)
            return real_lock.__enter__()

        def __exit__(self, *exc):
            return real_lock.__exit__(*exc)

    backend.dialogue_lock = QueuedLock()
    reply1 = {}
    t1 = threading.Thread(name="queued", daemon=True,
                          target=lambda: reply1.update(backend.dialogue({"npc": "aldric", "text": "Hello again."})))
    t1.start()
    assert arrived.wait(WAIT)
    assert backend.load({"slot": "slot1"})["ok"]
    finish(gate, t0)
    assert reply0["reason"] == "game_changed"
    verdict = backend.dialogue({"npc": "aldric", "text": "I forgive you, Sir Aldric."})   # the loaded game's own
    assert verdict["ok"] and verdict["confirm"]["action"] == "forgive_aldric"
    memory = copy.deepcopy(backend.engine.state.memory)
    go.set()
    t1.join(WAIT)
    assert not t1.is_alive() and reply1["ok"] is False and reply1["reason"] == "game_changed"
    assert backend.pending_confirm == verdict["confirm"] and backend.engine.state.memory == memory
    out = backend.confirm({"id": verdict["confirm"]["id"], "accept": True})
    assert out["ok"] and out["applied_action"] == "forgive_aldric" and backend.engine.state.flag("aldric_forgiven")


def test_turns_that_do_not_overlap_a_new_game_are_unchanged(backend):
    """The game check refuses nothing in normal play: a turn, a new game, then a turn in the new game."""
    backend.new_game({})
    assert backend.dialogue({"npc": "aldric", "text": KEY_REQUEST})["applied_action"] == "give_iron_key"
    backend.new_game({})
    assert backend.dialogue({"npc": "aldric", "text": KEY_REQUEST})["applied_action"] == "give_iron_key"
    assert backend.engine.state.turn == 1 and len(backend.engine.state.memory["aldric"]) == 2
    assert backend.action({"action": "open_door", "args": {"door": "courtyard_gate"}})["ok"]


# ================================================================== RE-2
def _saved(tmp_path, world, route):
    e = Engine(world)
    play(e, route)
    save_game(tmp_path, "slot1", e.state, {}, world)
    return tmp_path / "saves" / "slot1.json"


def _reseal(path, edit):
    record = json.loads(path.read_text())
    edit(record["state"])
    record["checksum"] = checksum(record["state"], record["player"])  # a plain SHA-256 can be recomputed
    path.write_text(json.dumps(record))


BAD_HISTORY = [
    ("no event", lambda h: h.pop("event")),
    ("no action", lambda h: h.pop("action")),
    ("no args", lambda h: h.pop("args")),
    ("no turn", lambda h: h.pop("turn")),
    ("extra key", lambda h: h.update(extra=1)),
    ("unknown action", lambda h: h.update(action="win_game")),
    ("action not text", lambda h: h.update(action=["talk_to"])),
    ("args not an object", lambda h: h.update(args=["door"])),
    ("event not text", lambda h: h.update(event=7)),
    ("event too long", lambda h: h.update(event="x" * (HISTORY_EVENT_LIMIT + 1))),
    ("turn not a number", lambda h: h.update(turn="3")),
    ("turn a boolean", lambda h: h.update(turn=True)),
    ("turn zero", lambda h: h.update(turn=0)),
]


@pytest.mark.parametrize("name, edit", BAD_HISTORY, ids=[c[0] for c in BAD_HISTORY])
def test_a_save_with_a_malformed_history_entry_is_refused(tmp_path, world, name, edit):
    path = _saved(tmp_path, world, PEACEFUL_ROUTE[:10])
    _reseal(path, lambda s: edit(s["history"][-1]))
    with pytest.raises(SaveError, match="invalid state: invalid history entry"):
        load_game(tmp_path, "slot1", world)
    entry = {e["slot"]: e for e in list_saves(tmp_path, world)}["slot1"]
    assert entry["compatible"] is False and "history" in entry["problem"]


def test_the_backend_refuses_such_a_save_and_keeps_its_game(tmp_path, backend):
    path = _saved(tmp_path, backend.world, PEACEFUL_ROUTE[:10])
    _reseal(path, lambda s: s["history"][-1].pop("event"))
    before = backend.engine.state.to_dict()
    out = backend.load({"slot": "slot1"})
    assert out["ok"] is False and out["reason"] == "load_failed" and "history" in out["message"]
    assert backend.engine.state.to_dict() == before
    assert backend.state({})["ok"] and backend.action({"action": "talk_to", "args": {"npc": "aldric"}})["ok"]


def test_a_history_entry_without_action_can_no_longer_break_the_epilogue(tmp_path, backend):
    path = _saved(tmp_path, backend.world, PEACEFUL_ROUTE[:-1])
    _reseal(path, lambda s: [h.pop("action") for h in s["history"][-3:]])
    assert backend.load({"slot": "slot1"})["ok"] is False


def test_a_save_with_a_non_text_location_is_refused_not_a_crash(tmp_path, world):
    path = _saved(tmp_path, world, PEACEFUL_ROUTE[:4])
    _reseal(path, lambda s: s.update(location=["courtyard"]))
    with pytest.raises(SaveError, match="unknown location"):
        load_game(tmp_path, "slot1", world)


@pytest.mark.parametrize("ending", sorted(ROUTES))
def test_every_history_the_engine_writes_passes_the_check(tmp_path, world, ending):
    """Each route saved at every step loads again (the engine's own entries are well inside the limits). The routes
    cross all three levels, so this is also save/load on every storey and at every stage of the three quests."""
    e = Engine(world)
    levels = set()
    for step in ROUTES[ending]:
        play(e, [step])
        assert max(len(h["event"]) for h in e.state.history) <= HISTORY_EVENT_LIMIT // 2
        save_game(tmp_path, "slot1", e.state, {}, world)
        assert load_game(tmp_path, "slot1", world)[0].to_dict() == e.state.to_dict(), step
        levels.add(e.view()["level"])
    assert levels == {1, 2, 3}
    assert GameState.from_dict(e.state.to_dict(), world).to_dict() == e.state.to_dict()


# ================================================================== RE-4
ODD_IDS = [["courtyard_gate"], {"x": 1}]


@pytest.mark.parametrize("odd", ODD_IDS, ids=["list", "object"])
def test_the_engine_refuses_non_text_ids(world, odd):
    e = Engine(world)
    play(e, PEACEFUL_ROUTE[:3])
    before = e.state.to_dict()
    for action, key in (("talk_to", "npc"), ("enter_area", "area"), ("open_door", "door")):
        out = e.apply(action, {key: odd})
        assert not out.ok and out.reason == "invalid_argument", (action, out.reason)
        assert e.check(action, {key: odd}).reason == "invalid_argument"
    out = e.apply(odd, {})
    assert not out.ok and out.reason == "unknown_action"
    assert e.state.to_dict() == before


@pytest.fixture
def server(backend):
    ref = {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(backend, TOKEN, ref))
    ref["server"] = srv
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", backend
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("path, body, reason", [
    ("/action", {"action": "open_door", "args": {"door": ["courtyard_gate"]}}, "invalid_argument"),
    ("/action", {"action": "enter_area", "args": {"area": {"x": 1}}}, "invalid_argument"),
    ("/action", {"action": "talk_to", "args": {"npc": ["aldric"]}}, "invalid_argument"),
    ("/action", {"action": ["open_door"], "args": {}}, "unknown_action"),
    ("/action", {"action": {"fight_shadow": 1}, "args": {"swing": 1}}, "unknown_action"),
    ("/talk", {"npc": ["aldric"]}, "invalid_argument"),
    ("/talk", {"npc": {"aldric": 1}}, "invalid_argument"),
    ("/dialogue", {"npc": ["aldric"], "text": "hi"}, "invalid_request"),
    ("/dialogue", {"npc": {"aldric": 1}, "text": "hi"}, "invalid_request"),
    ("/narrate", {"kind": "area", "location": ["courtyard"]}, "invalid_location"),
    ("/narrate", {"kind": ["area"], "location": "courtyard"}, "invalid_kind"),
])
def test_non_text_ids_over_http_are_refused_not_500(server, path, body, reason):
    base, backend = server
    call(base, "POST", "/new_game", {})
    before = backend.engine.state.to_dict()
    code, r = call(base, "POST", path, body)
    assert code == 200 and r["ok"] is False and r["reason"] == reason, (code, r)
    assert backend.engine.state.to_dict() == before


# ================================================================== HP damage needs the room
@pytest.mark.parametrize("field, value, name", [
    ("shadow_hp", 40, "wounded_shadow_needs_crypt"),
    ("shadow_hp", 0, "wounded_shadow_needs_crypt"),
    ("knight_hp", 48, "wounded_knight_needs_throne_room"),
    ("knight_hp", 0, "wounded_knight_needs_throne_room"),
    ("guardians_hp", 20, "wounded_guardians_need_their_hall"),
])
def test_a_foe_can_only_be_wounded_in_its_room(world, field, value, name):
    s = GameState()
    setattr(s, field, value)
    assert name in check_invariants(s, world)
    with pytest.raises(ValueError):
        Engine(world).replace_state(s)


def test_a_fallen_shadow_at_the_gate_on_turn_0_is_not_loaded(tmp_path, world):
    """The verifier's case of RE-3: a v3 record that starts with the Shadow defeated."""
    path = _saved(tmp_path, world, PEACEFUL_ROUTE[:1])
    _reseal(path, lambda s: s.update(shadow_hp=0))
    with pytest.raises(SaveError, match="wounded_shadow_needs_crypt"):
        load_game(tmp_path, "slot1", world)


@pytest.mark.parametrize("ending", sorted(ROUTES))
def test_every_route_wounds_its_foes_only_where_they_stand(world, ending):
    e = Engine(world)
    for step in ROUTES[ending]:
        play(e, [step])
        assert check_invariants(e.state, world) == []
    s = e.state
    assert (s.shadow_hp < SHADOW_MAX_HP) <= s.flag("visited_crypt")


def test_a_v2_shadow_wounded_in_the_old_crypt_is_whole_again(world):
    """v2 fought the Shadow in the old crypt, which is now the Eastern Staircase: Corvin's Prison is still ahead,
    so a migrated Shadow is at full strength (otherwise every v2 save made during that fight would be refused)."""
    from tests.test_expansion_rules import V2_RECORD
    state = migrate_v2_state(copy.deepcopy(V2_RECORD["state"]))
    assert V2_RECORD["state"]["shadow_hp"] == 40 and state["shadow_hp"] == SHADOW_MAX_HP
    v2_dead = copy.deepcopy(V2_RECORD["state"])
    v2_dead["shadow_hp"] = 0                         # a v2 Shadow at 0 HP is a hand-made record (v2 ended there)
    assert migrate_v2_state(v2_dead)["shadow_hp"] == 0
    v2_odd = copy.deepcopy(V2_RECORD["state"])
    v2_odd["shadow_hp"] = "lots"                     # left to the strict schema check
    assert migrate_v2_state(v2_odd)["shadow_hp"] == "lots"


# ================================================================== the memory does not name the captain
def test_the_memory_shows_the_captain_but_only_the_roll_names_him(world):
    """Redeeming the Hollow Knight needs the Roll of the Guard (knows_knight_name). The memory of the Hollow Night
    shows the captain at Corvin's side without his name, so it cannot teach a name the rule then refuses."""
    text = world.raw["memory"]["text"]
    assert "Captain of the Guard at his side" in text and "Gareth" not in text and "Vane" not in text
    assert "Sir Gareth Vane" in world.books["guard_roll"]["text"]      # where the name is learned
    skip_roll = [s for s in PEACEFUL_ROUTE if s[1] != {"book": "guard_roll"}]
    e = Engine(world)
    play(e, skip_roll[:[s[0] for s in skip_roll].index("hollow_knight_remembers")])
    assert e.state.location == "throne_room" and e.state.flag("memory_seen") and not e.state.flag("knows_knight_name")
    out = e.apply("hollow_knight_remembers", actor="hollow_knight")
    assert not out.ok and out.reason == "needs_evidence" and "no name" in out.message
