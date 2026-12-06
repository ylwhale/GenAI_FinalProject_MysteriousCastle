"""Differential test: the Python rules engine vs. the formally verified Dafny model.

verification/GameRules.dfy is *verified* (all reachable states satisfy Inv,
transition safety, authority). This test is what links that model to the code
the game actually runs: random action sequences (from any actor, including
actions no NPC should be allowed to take) are fed to both the real
`backend.engine.rules.Engine` and the Dafny model compiled to Python
(verification/generated_py, regenerate with tools/verify.sh). After every
step we require:

  * both accept or both reject the action,
  * the abstracted Python state equals the model state, and
  * the verified invariant `Inv` (compiled from Dafny) holds on the Python state.

This is testing, not proof: it covers the sequences generated here.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

GEN = Path(__file__).resolve().parents[1] / "verification" / "generated_py" / "GameRules-py"
if not (GEN / "GameRules.py").exists():
    pytest.skip("Dafny translation missing; run tools/verify.sh", allow_module_level=True)
sys.path.insert(0, str(GEN))
import _dafny  # noqa: E402
import GameRules as D  # noqa: E402

from backend.engine.rules import Engine  # noqa: E402

from conftest import PEACEFUL_ROUTE  # noqa: E402

M = D.default__

LOC = {"castle_gate": D.Loc_Gate(), "courtyard": D.Loc_Courtyard(), "library": D.Loc_Library(), "crypt": D.Loc_Crypt()}
ITEM = {"iron_key": D.Item_IronKey(), "brass_key": D.Item_BrassKey(), "healing_potion": D.Item_Potion(), "magical_rune": D.Item_Rune()}
NPC = {"aldric": D.Npc_Aldric(), "tomas": D.Npc_Tomas(), "elowen": D.Npc_Elowen(), "shadow": D.Npc_Shadow()}
DOOR = {"courtyard_gate": D.Door_CourtyardGate(), "library_door": D.Door_LibraryDoor(), "crypt_seal": D.Door_CryptSeal()}
BRAZIER = {"sun": D.Brazier_Sun(), "moon": D.Brazier_Moon(), "star": D.Brazier_Star()}
BOOK = {"chronicle": D.Book_Chronicle(), "hollow_night": D.Book_HollowNight(), "vigil_verse": D.Book_VigilVerse()}
ENDING = {"peaceful_victory": D.Ending_Peaceful(), "combat_victory": D.Ending_CombatVictory(), "defeat": D.Ending_Defeat()}
FLAG = {
    "met_aldric": D.Flag_MetAldric(), "met_tomas": D.Flag_MetTomas(), "met_elowen": D.Flag_MetElowen(),
    "met_shadow": D.Flag_MetShadow(), "knight_trust": D.Flag_KnightTrust(), "key_stolen": D.Flag_KeyStolen(),
    "gate_open": D.Flag_GateOpen(), "visited_courtyard": D.Flag_VisitedCourtyard(), "tomas_hint": D.Flag_TomasHint(),
    "fountain_searched": D.Flag_FountainSearched(), "chest_opened": D.Flag_ChestOpened(),
    "library_open": D.Flag_LibraryOpen(), "visited_library": D.Flag_VisitedLibrary(),
    "knows_brazier_order": D.Flag_KnowsBrazierOrder(), "reliquary_open": D.Flag_ReliquaryOpen(),
    "rune_taken": D.Flag_RuneTaken(), "crypt_open": D.Flag_CryptOpen(), "visited_crypt": D.Flag_VisitedCrypt(),
    "aldric_offended": D.Flag_AldricOffended(),
}
SIMPLE = {
    "search_fountain": D.Action_SearchFountain(), "open_chest": D.Action_OpenChest(), "take_rune": D.Action_TakeRune(),
    "drink_potion": D.Action_DrinkPotion(), "fight_shadow": D.Action_FightShadow(), "give_iron_key": D.Action_GiveIronKey(),
    "steal_key": D.Action_StealKey(), "offend_aldric": D.Action_OffendAldric(), "forgive_player": D.Action_ForgivePlayer(),
    "reveal_fountain_hint": D.Action_RevealFountainHint(), "reveal_brazier_order": D.Action_RevealBrazierOrder(),
    "negotiate_shadow": D.Action_NegotiateShadow(),
}


def model_action(action: str, args: dict):
    if action == "talk_to":
        return D.Action_TalkTo(NPC[args["npc"]])
    if action == "enter_area":
        return D.Action_EnterArea(LOC[args["area"]])
    if action == "open_door":
        return D.Action_OpenDoor(DOOR[args["door"]])
    if action == "read_book":
        return D.Action_ReadBook(BOOK[args["book"]])
    if action == "light_brazier":
        return D.Action_LightBrazier(BRAZIER[args["brazier"]])
    return SIMPLE[action]


def model_actor(actor: str):
    return D.Actor_Player() if actor == "player" else D.Actor_NpcActor(NPC[actor])


def abstract(s) -> object:
    """Python GameState -> Dafny State (drops text, memory, history, notes)."""
    return D.State_State(
        LOC[s.location], s.health, _dafny.SeqWithoutIsStrInference([ITEM[i] for i in s.inventory]),
        _dafny.Set({FLAG[f] for f, on in s.flags.items() if on}), s.shadow_hp,
        _dafny.SeqWithoutIsStrInference([BRAZIER[b] for b in s.braziers_lit]),
        D.Option_None() if s.ending is None else D.Option_Some(ENDING[s.ending]), s.turn)


def all_steps() -> list[tuple[str, dict, str]]:
    acts: list[tuple[str, dict]] = []
    acts += [("talk_to", {"npc": n}) for n in NPC]
    acts += [("enter_area", {"area": a}) for a in LOC]
    acts += [("open_door", {"door": d}) for d in DOOR]
    acts += [("read_book", {"book": b}) for b in BOOK]
    acts += [("light_brazier", {"brazier": b}) for b in BRAZIER]
    acts += [(a, {}) for a in SIMPLE]
    actors = ["player", *NPC]
    return [(a, args, who) for a, args in acts for who in actors]


STEPS = all_steps()


def run_both(steps):
    eng = Engine()
    m = M.Init()
    assert abstract(eng.state) == m
    for action, args, actor in steps:
        out = eng.apply(action, args, actor=actor)
        m, ok = M.Apply(m, model_actor(actor), model_action(action, args))
        assert out.ok == ok, f"{action} {args} by {actor}: engine={out.ok} ({out.reason}) model={ok}"
        assert abstract(eng.state) == m, f"state diverged after {action} {args} by {actor}"
        assert M.Inv(abstract(eng.state)), f"verified invariant violated after {action}"
    return eng, m


def test_model_and_engine_agree_on_initial_state():
    assert abstract(Engine().state) == M.Init()
    assert M.Inv(M.Init())


def test_peaceful_route_matches_model():
    eng, m = run_both(PEACEFUL_ROUTE)
    assert eng.state.ending == "peaceful_victory"
    assert m == M.Run(M.Init(), M.PeacefulRoute())


def test_combat_route_matches_model():
    route = PEACEFUL_ROUTE[:17] + [("fight_shadow", {}, "player")] * 3
    eng, _ = run_both(route)
    assert eng.state.ending == "combat_victory" and eng.state.health == 70


@pytest.mark.parametrize("seed", range(300))
def test_random_sequences_agree(seed):
    rng = random.Random(seed)
    # Start from a random prefix of the winning route so late-game actions are reachable,
    # then take random steps from the full action x actor space (mostly invalid ones).
    prefix = PEACEFUL_ROUTE[: rng.randint(0, len(PEACEFUL_ROUTE) - 1)]
    tail = [rng.choice(STEPS) for _ in range(60)]
    run_both(prefix + tail)


@pytest.mark.parametrize("seed", range(100))
def test_random_valid_heavy_sequences_agree(seed):
    """Bias towards actions that are currently valid, to explore deep states."""
    rng = random.Random(10_000 + seed)
    eng = Engine()
    m = M.Init()
    for _ in range(80):
        valid = [st for st in STEPS if M.Apply(m, model_actor(st[2]), model_action(st[0], st[1]))[1]]
        step = rng.choice(valid) if valid and rng.random() < 0.85 else rng.choice(STEPS)
        action, args, actor = step
        out = eng.apply(action, args, actor=actor)
        m, ok = M.Apply(m, model_actor(actor), model_action(action, args))
        assert out.ok == ok, f"{action} {args} by {actor}: engine={out.ok} ({out.reason}) model={ok}"
        assert abstract(eng.state) == m
        assert M.Inv(abstract(eng.state))
        if eng.state.ending:
            break
