"""Differential test: the Python rules engine vs. the formally verified Dafny model.

verification/GameRules.dfy is *verified* (all reachable states satisfy Inv,
transition safety, authority, ending conditions, the three winning routes).
This test is what links that model to the code the game actually runs: action
sequences (from any actor, including actions no NPC should be allowed to take)
are fed to both the real `backend.engine.rules.Engine` and the Dafny model
compiled to Python (verification/generated_py, regenerate with
tools/verify.sh). After every step we require:

  * both accept or both reject the action,
  * the abstracted Python state equals the model state, and
  * the verified invariant `Inv` (compiled from Dafny) holds on the Python state.

The sequences are the three routes of tests/conftest.py (which must equal the
routes the Dafny proofs walk through) and seeded random sequences that start
from a prefix of one of the routes, so every level is explored, and that use
every action with every argument. The model's world tables are also checked
against content/world.json.

This is testing, not proof: it covers the sequences generated here.
"""
from __future__ import annotations

import random
import sys
from functools import lru_cache
from pathlib import Path

import pytest

GEN = Path(__file__).resolve().parents[1] / "verification" / "generated_py" / "GameRules-py"
if not (GEN / "GameRules.py").exists():
    pytest.skip("Dafny translation missing; run tools/verify.sh", allow_module_level=True)
sys.path.insert(0, str(GEN))
import _dafny  # noqa: E402
import GameRules as D  # noqa: E402

from backend.engine import rules, state  # noqa: E402
from backend.engine.rules import Engine  # noqa: E402

from conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, PEACEFUL_ROUTE, ROUTES, VIGIL_ROUTE  # noqa: E402

M = D.default__
WORLD = Engine().world


def camel(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_"))


def ctors(kind: str, ids, rename: dict | None = None) -> dict:
    """Engine id -> Dafny constructor (`<kind>_<CamelCase id>` unless renamed); a missing one fails loudly."""
    rename = rename or {}
    return {i: getattr(D, f"{kind}_{rename.get(i, camel(i))}")() for i in ids}


LOC = ctors("Loc", WORLD.locations, {"castle_gate": "Gate"})
ITEM = ctors("Item", WORLD.items, {"healing_potion": "Potion", "magical_rune": "Rune", "isolde_journal": "Journal",
                                   "memory_crystal": "Crystal", "royal_decree": "Decree"})
NPC = ctors("Npc", WORLD.npcs)
DOOR = ctors("Door", WORLD.doors)
BRAZIER = ctors("Brazier", WORLD.braziers)
BOOK = ctors("Book", WORLD.books, {"isolde_journal": "JournalText", "royal_decree": "DecreeText"})
VIAL = ctors("Vial", WORLD.raw["vials"])
SEAL = ctors("Seal", rules.SEALS)
ANSWER = {None: D.Answer_NoAnswer(), **ctors("Answer", rules.TRUTH_CHOICES,
                                             {c: "Answer" + camel(c) for c in rules.TRUTH_CHOICES})}
ENDING = ctors("Ending", state.ENDINGS, {"peaceful_victory": "Peaceful", "combat_victory": "CombatVictory",
                                        "eternal_guardian": "EternalGuardian"})
FLAG = ctors("Flag", state.ALL_FLAGS)
# Actions with one argument: (argument name, id table, Dafny constructor).
PARAM = {
    "talk_to": ("npc", NPC, D.Action_TalkTo),
    "enter_area": ("area", LOC, D.Action_EnterArea),
    "open_door": ("door", DOOR, D.Action_OpenDoor),
    "read_book": ("book", BOOK, D.Action_ReadBook),
    "light_brazier": ("brazier", BRAZIER, D.Action_LightBrazier),
    "use_reagent": ("vial", VIAL, D.Action_UseReagent),
}
SIMPLE = {a: getattr(D, f"Action_{camel(a)}")() for a in sorted(rules.ALL_ACTIONS)
          if a not in PARAM and a != "activate_seal"}


def model_action(action: str, args: dict):
    if action in PARAM:
        key, table, make = PARAM[action]
        return make(table[args[key]])
    if action == "activate_seal":
        return D.Action_ActivateSeal(SEAL[args["seal"]], ANSWER[args.get("answer")])
    return SIMPLE[action]


def model_actor(actor: str):
    return D.Actor_Player() if actor == "player" else D.Actor_NpcActor(NPC[actor])


def seq(xs):
    return _dafny.SeqWithoutIsStrInference(xs)


def abstract(s) -> object:
    """Python GameState -> Dafny State (drops text, memory, history, max_health, player_name and the notes
    except which books were read: `book:<id>`)."""
    return D.State_State(
        LOC[s.location], s.health, seq([ITEM[i] for i in s.inventory]),
        _dafny.Set({FLAG[f] for f, on in s.flags.items() if on}), s.shadow_hp, s.knight_hp, s.guardians_hp,
        seq([BRAZIER[b] for b in s.braziers_lit]),
        _dafny.Set({BOOK[n.split(":", 1)[1]] for n in s.notes if n.startswith("book:")}),
        D.Option_None() if s.ending is None else D.Option_Some(ENDING[s.ending]), s.turn)


def all_steps() -> list[tuple[str, dict, str]]:
    """Every action with every argument (every truth answer, and none, for every seal) by every actor."""
    acts: list[tuple[str, dict]] = []
    for action in sorted(rules.ALL_ACTIONS):
        if action in PARAM:
            key, table, _ = PARAM[action]
            acts += [(action, {key: v}) for v in table]
        elif action == "activate_seal":
            acts += [(action, {"seal": x} if a is None else {"seal": x, "answer": a}) for x in SEAL for a in ANSWER]
        else:
            acts.append((action, {}))
    actors = ["player", *NPC]
    return [(a, args, who) for a, args in acts for who in actors]


STEPS = all_steps()
MODEL_STEP = [(model_actor(who), model_action(a, args)) for a, args, who in STEPS]
# The steps whose actor may take the action at all (the others are always refused, by both).
AUTHORIZED = [i for i, (who, act) in enumerate(MODEL_STEP) if M.Authorized(who, act)]
ROUTE_LIST = [PEACEFUL_ROUTE, COMBAT_ROUTE, VIGIL_ROUTE]


def check_step(eng, m, step, model_step):
    action, args, actor = step
    out = eng.apply(action, args, actor=actor)
    m, ok = M.Apply(m, model_step[0], model_step[1])
    assert out.ok == ok, f"{action} {args} by {actor}: engine={out.ok} ({out.reason}) model={ok}"
    # the engine's preconditions alone refuse what the model refuses: its runtime check never has to roll back
    assert out.reason != "invariant_violation", f"{action} {args} by {actor}: {out.effects}"
    assert abstract(eng.state) == m, f"state diverged after {action} {args} by {actor}"
    assert M.Inv(m), f"verified invariant violated after {action} {args} by {actor}"
    return m, ok


def model_valid(m) -> list[int]:
    """The authorized steps whose precondition holds in the model state m."""
    return [i for i in AUTHORIZED if M.Pre(m, MODEL_STEP[i][1])]


def assert_same_preconditions(eng, m, valid: list[int]) -> None:
    """The engine's preconditions agree with the model's on every authorized step, not only on the one taken."""
    engine_valid = [i for i in AUTHORIZED
                    if eng.check(STEPS[i][0], STEPS[i][1]).ok]
    assert engine_valid == valid, sorted({STEPS[i][0] for i in set(engine_valid) ^ set(valid)})


def model_state(loc: str = "castle_gate", items=()) -> object:
    """A model state at `loc` holding `items` (everything else as at the start)."""
    return D.State_State(LOC[loc], 100, seq([ITEM[i] for i in items]), _dafny.Set(), 60, 60, 40, seq([]),
                         _dafny.Set(), D.Option_None(), 0)


def run_both(steps):
    eng = Engine()
    m = M.Init()
    assert abstract(eng.state) == m
    for step in steps:
        m, _ = check_step(eng, m, step, (model_actor(step[2]), model_action(step[0], step[1])))
    return eng, m


def test_model_and_engine_agree_on_initial_state():
    assert abstract(Engine().state) == M.Init()
    assert M.Inv(M.Init())


def test_id_maps_cover_the_model():
    """Every engine id has a model constructor and every model constructor an engine id (no silent gaps)."""
    for table, kind in ((LOC, D.Loc), (ITEM, D.Item), (NPC, D.Npc), (DOOR, D.Door), (BRAZIER, D.Brazier),
                        (BOOK, D.Book), (VIAL, D.Vial), (SEAL, D.Seal), (ANSWER, D.Answer), (ENDING, D.Ending),
                        (FLAG, D.Flag)):
        assert sorted(map(repr, table.values())) == sorted(map(repr, kind.AllSingletonConstructors))
        assert len(set(table.values())) == len(table)
    model_actions = {c for c in vars(D).values()
                     if isinstance(c, type) and issubclass(c, D.Action) and c is not D.Action}
    mapped = {type(model_action(a, args)) for a, args, _ in STEPS}
    assert mapped == model_actions
    assert {a for a, _, _ in STEPS} == set(rules.ALL_ACTIONS)


def test_world_tables_match_world_json():
    w = WORLD
    for npc, info in w.npcs.items():
        assert M.NpcLoc(NPC[npc]) == LOC[info["location"]], npc
        assert M.MetFlag(NPC[npc]) == FLAG[f"met_{npc}"]
    for d, door in w.doors.items():
        md = DOOR[d]
        assert M.DoorFlag(md) == FLAG[door["flag"]], d
        assert {M.DoorSideA(md), M.DoorSideB(md)} == {LOC[x] for x in door["between"]}, d
        for loc in w.locations:
            assert M.OpensFrom(md, LOC[loc]) == (loc in door["open_from"]), (d, loc)
        needed = door["requires_items"]
        assert M.DoorItemsHeld(model_state(items=needed), md), d
        for item in needed:
            assert not M.DoorItemsHeld(model_state(items=[i for i in needed if i != item]), md), (d, item)
    for a in w.locations:
        flag = f"visited_{a}"
        assert M.VisitFlag(LOC[a]) == (D.Option_Some(FLAG[flag]) if flag in state.ALL_FLAGS else D.Option_None())
        assert M.Level(LOC[a]) == w.locations[a]["level"], a
        for b in w.locations:
            assert M.Adjacent(LOC[a], LOC[b]) == (b in w.locations[a]["neighbors"]), (a, b)
            door = w.door_between(a, b)
            assert M.DoorBetween(LOC[a], LOC[b]) == (D.Option_None() if door is None else D.Option_Some(DOOR[door]))
    for b, book in w.books.items():
        mb = BOOK[b]
        flag = rules.BOOK_FLAGS.get(b)
        assert M.BookFlag(mb) == (D.Option_Some(FLAG[flag]) if flag else D.Option_None()), b
        for loc in w.locations:
            for inv in ([], list(w.items)):
                readable = (book["item"] in inv) if book.get("item") else (loc == book["location"])
                assert M.CanRead(model_state(loc, inv), mb) == readable, (b, loc, inv)
    for x in rules.SEALS:
        assert M.SealLoc(SEAL[x]) == LOC[rules.SEAL_LOCATIONS[x]] == LOC[w.raw["seals"][x]["location"]]
        assert M.SealFlag(SEAL[x]) == FLAG[f"seal_{x}"]
    assert list(M.SOLUTION) == [BRAZIER[b] for b in w.brazier_solution]
    assert M.VIAL__SOLUTION == VIAL[w.raw["vial_solution"]]
    assert M.TRUTH__ANSWER == ANSWER[rules.TRUTH_ANSWER] == ANSWER[w.raw["seals"]["truth"]["answer"]]
    assert (M.MAX__HEALTH, M.SHADOW__MAX__HP, M.HOLLOW__KNIGHT__MAX__HP, M.GUARDIANS__MAX__HP) == (
        state.MAX_HEALTH, state.SHADOW_MAX_HP, state.HOLLOW_KNIGHT_MAX_HP, state.GUARDIANS_MAX_HP)
    assert (M.POTION__HEAL, M.STEAL__DAMAGE, M.PLAYER__ATTACK, M.SHADOW__ATTACK, M.KNIGHT__ATTACK, M.GUARDIAN__ATTACK,
            M.REAGENT__DAMAGE, M.FAILED__PEACE__DAMAGE) == (
        rules.POTION_HEAL, rules.STEAL_DAMAGE, rules.PLAYER_ATTACK, rules.SHADOW_ATTACK, rules.KNIGHT_ATTACK,
        rules.GUARDIAN_ATTACK, rules.REAGENT_DAMAGE, rules.FAILED_PEACE_DAMAGE)
    # authorization: the NPC_ACTIONS owners and the WORLD_ACTIONS allow-list
    for a, args, _ in STEPS:
        ma = model_action(a, args)
        owner = rules.NPC_ACTIONS.get(a)
        assert M.Owner(ma) == (D.Option_Some(NPC[owner]) if owner else D.Option_None()), a
        assert M.WorldAction(ma) == (a in rules.WORLD_ACTIONS), a


@pytest.mark.parametrize("ending, model_route", [
    ("peaceful_victory", "PeacefulRoute"), ("combat_victory", "CombatRoute"), ("eternal_guardian", "VigilRoute")])
def test_route_matches_model(ending, model_route):
    route = ROUTES[ending]
    proved = getattr(M, model_route)()
    # the route the Dafny proof walks through is exactly the conftest route
    assert list(proved) == [(model_actor(w), model_action(a, args)) for a, args, w in route]
    eng, m = Engine(), M.Init()
    for step in route:
        assert_same_preconditions(eng, m, model_valid(m))
        m, _ = check_step(eng, m, step, (model_actor(step[2]), model_action(step[0], step[1])))
    assert eng.state.ending == ending and m.ending == D.Option_Some(ENDING[ending])
    assert m == M.Run(M.Init(), proved)
    assert m.turn == len(route)   # every step accepted


def test_defeat_matches_model():
    """Failed offers of peace until the player falls: both end in defeat and then refuse every kind of step."""
    route = COMBAT_ROUTE[:COMBAT_AT_SHADOW] + [("negotiate_shadow", {}, "shadow")] * 6
    eng, m = run_both(route + STEPS[::5])
    assert eng.state.ending == "defeat" and eng.state.health == 0 and m.ending == D.Option_Some(ENDING["defeat"])
    assert m.turn == len(route)


def test_second_potion_refused_by_both():
    """With the shelf's potion held, the chest is refused by both preconditions (the engine with not_needed, so
    the potion is not lost); once that potion is drunk the chest opens."""
    go = [("enter_area", {"area": a}, "player") for a in ("courtyard", "east_stair", "royal_gallery", "alchemy_lab")]
    back = [("enter_area", {"area": a}, "player") for a in ("royal_gallery", "east_stair", "courtyard")]
    route = ([st for st in COMBAT_ROUTE[:14] if st[0] != "open_chest"] + go[:1]
             + [("open_door", {"door": "stair_seal"}, "player")] + go[1:]
             + [("use_reagent", {"vial": "crimson"}, "player"), ("search_shelf", {}, "player")] + back)
    eng, m = run_both(route)
    assert eng.state.has("healing_potion") and not eng.state.flag("chest_opened") and eng.state.health == 90
    turn = m.turn
    assert eng.check("open_chest", {}).reason == "not_needed"
    then = [("open_chest", {}, "player"), ("drink_potion", {}, "player"), ("open_chest", {}, "player")]
    eng, m = run_both(route + then)
    assert m.turn == turn + 2 and eng.state.flag("chest_opened") and eng.state.has("healing_potion")


@pytest.mark.parametrize("seed", range(300))
def test_random_sequences_agree(seed):
    rng = random.Random(seed)
    # Start from a random prefix of one of the three routes so every level is reachable, then take random
    # steps from the full action x argument x actor space (mostly invalid ones).
    route = ROUTE_LIST[seed % 3]
    prefix = route[: rng.randint(0, len(route) - 1)]
    tail = [rng.choice(STEPS) for _ in range(60)]
    run_both(prefix + tail)


WALKS = 90         # walks from evenly spread positions of the three routes
ENDGAME_WALKS = 30  # walks from the last ten positions of the three routes


@lru_cache(maxsize=None)
def valid_heavy_walk(seed: int) -> tuple[frozenset, str | None]:
    """A walk of up to 120 steps biased towards currently valid steps, from a prefix of one of the routes.
    Returns the actions accepted after the prefix and the ending reached (for the coverage check)."""
    rng = random.Random(10_000 + seed)
    route = ROUTE_LIST[seed % 3]
    j = seed // 3
    if seed < WALKS:
        n = len(range(seed % 3, WALKS, 3))
        cut = round(j * (len(route) - 1) / (n - 1))
    else:
        cut = len(route) - 1 - (j - WALKS // 3) % 10
    eng, m = run_both(route[:cut])
    accepted = set()
    for _ in range(120):
        if eng.state.ending:
            break
        valid = model_valid(m)
        assert_same_preconditions(eng, m, valid)
        i = rng.choice(valid) if valid and rng.random() < 0.85 else rng.randrange(len(STEPS))
        m, ok = check_step(eng, m, STEPS[i], MODEL_STEP[i])
        if ok:
            accepted.add(STEPS[i][0])
    return frozenset(accepted), eng.state.ending


@pytest.mark.parametrize("seed", range(WALKS + ENDGAME_WALKS))
def test_random_valid_heavy_sequences_agree(seed):
    """Bias towards actions that are currently valid, to explore deep states."""
    valid_heavy_walk(seed)


def test_random_walks_cover_every_action_and_ending():
    """The valid-heavy walks are not vacuous: after their prefixes they take every action and reach every
    victory (defeat is checked by test_defeat_matches_model)."""
    accepted, endings = set(), set()
    for seed in range(WALKS + ENDGAME_WALKS):
        acts, ending = valid_heavy_walk(seed)
        accepted |= acts
        endings.add(ending)
    assert accepted == set(rules.ALL_ACTIONS), sorted(set(rules.ALL_ACTIONS) - accepted)
    assert set(state.VICTORIES) <= endings, sorted(set(state.VICTORIES) - endings)
