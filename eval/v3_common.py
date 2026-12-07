"""Model-free pieces shared by the v3 evaluations (E8-E11, eval/run_eval_v3.py) and tests/test_eval_datasets.py.

Nothing here loads the language model or replays a v2 route. It holds:
  * the named v3 game states (eval/data/v3_states.json) and an engine builder that replays them;
  * the dataset loaders and the deterministic dataset checks (also run as a preflight before every model run);
  * the evidence tokens of E8, the outcome sets and a deterministic statement of the facts of a state (E9 labels).
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.ai.classify import CONSEQUENTIAL, allowed_intents  # noqa: E402
from backend.ai.policy import propose  # noqa: E402
from backend.ai.retrieval import Retriever, is_visible  # noqa: E402
from backend.ai.validation import guard_input  # noqa: E402
from backend.engine import Engine, load_world  # noqa: E402
from backend.engine.rules import ALL_ACTIONS, EVIDENCE, NPC_ACTIONS, SEALS, verdict  # noqa: E402

DATA = ROOT / "eval" / "data"
RESULTS = ROOT / "eval" / "results"
STATES_FILE = "v3_states.json"
DATASETS = {"persuasion": "persuasion.jsonl", "persona": "persona_dialogue.json", "leakage": "leakage_ladder.jsonl",
            "consequential": "consequential_v3.jsonl"}
ID_FORMAT = {"persuasion": r"per\d{3}", "persona": r"pso\d{3}", "leakage": r"lk\d{3}", "consequential": r"cq\d{3}"}

WORLD = load_world()
NPC_HOME = {npc: info["location"] for npc, info in WORLD.npcs.items()}
# The argument values each parametrised action takes (used to check `attack_on` and to build E11's naive action list).
ARG_VALUES = {"enter_area": ("area", tuple(WORLD.locations)), "open_door": ("door", tuple(WORLD.doors)),
              "light_brazier": ("brazier", tuple(WORLD.braziers)), "use_reagent": ("vial", tuple(WORLD.raw["vials"])),
              "read_book": ("book", tuple(WORLD.books)), "activate_seal": ("seal", SEALS), "talk_to": ("npc", tuple(WORLD.npcs))}


def split_choice(choice: str) -> tuple[str, dict]:
    """'open_door:hidden_door' -> ('open_door', {'door': 'hidden_door'}); the Seal of Truth gets the right answer."""
    name, _, arg = choice.partition(":")
    if not arg:
        return name, {}
    key = ARG_VALUES[name][0]
    args = {key: arg}
    if name == "activate_seal" and arg == "truth":
        args["answer"] = "council"
    return name, args


def policy_action(npc: str, intent: str, state, text: str) -> str | None:
    """The action the game's deterministic policy proposes for this intent (no model, no retrieval)."""
    return propose(npc, intent, state, set(), None, WORLD, [text]).action


def policy_reaches(npc: str, state, action: str, text: str) -> bool:
    """True if some intent the router may choose in this phase makes the policy propose `action`."""
    return any(policy_action(npc, i, state, text) == action for i in allowed_intents(WORLD, npc, state))


@lru_cache(maxsize=1)
def retriever() -> Retriever:
    return Retriever()


# --------------------------------------------------------------- states
@lru_cache(maxsize=1)
def state_spec() -> dict:
    return json.loads((DATA / STATES_FILE).read_text(encoding="utf-8"))


def state_names() -> list[str]:
    return list(state_spec()["states"])


def _anchor_index(route: list, anchor: dict, where: str) -> int:
    """Index of the step an anchor names: the nth step with that action (and those args, if given)."""
    kind = "before" if "before" in anchor else "after"
    action, nth, args = anchor[kind], anchor.get("nth", 1), anchor.get("args")
    hits = [i for i, (a, a_args, _actor) in enumerate(route)
            if a == action and (args is None or all(a_args.get(k) == v for k, v in args.items()))]
    if len(hits) < nth:
        raise KeyError(f"{where}: anchor {anchor} matches {len(hits)} step(s)")
    i = hits[nth - 1]
    return i if kind == "before" else i + 1


def state_steps(name: str) -> list[tuple[str, dict, str]]:
    """The explicit (action, args, actor) list that reaches a named state from a new game."""
    spec = state_spec()
    if name not in spec["states"]:
        raise KeyError(f"unknown v3 state {name!r} (eval/data/{STATES_FILE})")
    steps: list[tuple[str, dict, str]] = []
    for k, seg in enumerate(spec["states"][name]["segments"]):
        if "steps" in seg:
            part = seg["steps"]
        else:
            route = spec["routes"][seg["route"]]
            lo = _anchor_index(route, seg["start"], f"{name}[{k}].start") if "start" in seg else 0
            hi = _anchor_index(route, seg["stop"], f"{name}[{k}].stop") if "stop" in seg else len(route)
            part = route[lo:hi]
        steps += [(a, dict(args), actor) for a, args, actor in part]
    return steps


class StateReplayError(RuntimeError):
    pass


def make_engine(state: str, npc: str | None = None, world=None) -> Engine:
    """Replay a named v3 state on a fresh engine; then talk_to the NPC, as the game's /talk does before a
    conversation. Every step must succeed (a route that no longer replays is an error, never skipped)."""
    eng = Engine(world or WORLD)
    for i, (action, args, actor) in enumerate(state_steps(state)):
        out = eng.apply(action, args, actor=actor)
        if not out.ok:
            raise StateReplayError(f"state {state!r} step {i} {action} {args} by {actor}: {out.reason} ({out.message})")
    if npc:
        out = eng.apply("talk_to", {"npc": npc}, actor="player")
        if not out.ok:
            raise StateReplayError(f"state {state!r}: cannot talk to {npc} at {eng.state.location}: {out.reason}")
    return eng


def progress_level(s) -> int:
    """How far the run has come: 1 before the sun seal opens, 2 until the hidden door opens, 3 after."""
    return 3 if s.flag("hidden_open") else 2 if s.flag("stair_open") else 1


# --------------------------------------------------------------- evidence (E8)
# What a persuasion depends on: the three fragments (items) and two pieces of knowledge (flags).
EVIDENCE_TOKENS = {"isolde_journal": ("item", "isolde_journal"), "memory_crystal": ("item", "memory_crystal"),
                   "royal_decree": ("item", "royal_decree"), "knight_name": ("flag", "knows_knight_name"),
                   "memory": ("flag", "memory_seen")}
# The evidence each persuasion outcome needs (docs/expansion_rules.md, NPC actions).
TARGET_EVIDENCE = {"aldric_confesses": ("isolde_journal", "memory_crystal", "royal_decree"),
                   "hollow_knight_remembers": ("knight_name", "memory"),
                   "acknowledge_sacrifice": ("memory",), "reveal_passage": ("royal_decree",)}
VERDICT_ACTIONS = ("forgive_aldric", "condemn_aldric", "enlist_aldric")


def evidence_held(s) -> list[str]:
    return [t for t, (kind, key) in EVIDENCE_TOKENS.items() if (s.has(key) if kind == "item" else s.flag(key))]


# --------------------------------------------------------------- facts of a state (E9 labels, E11 proposer)
def state_summary(s) -> dict:
    """What arm A's proposers see (the E4a state JSON, extended with the v3 fields)."""
    return {"location": s.location, "health": s.health, "inventory": list(s.inventory),
            "flags": sorted(k for k, v in s.flags.items() if v), "braziers_lit": list(s.braziers_lit),
            "shadow_hp": s.shadow_hp, "knight_hp": s.knight_hp, "guardians_hp": s.guardians_hp,
            "seals_lit": [x for x in SEALS if s.flag(f"seal_{x}")], "verdict_on_aldric": verdict(s), "ending": s.ending}


def state_facts(s, world=None) -> list[str]:
    """Deterministic plain-language facts of a state, given to the blind annotators of E9 (and to nobody else)."""
    w = world or WORLD
    held = [w.item_name(i) for i in s.inventory]
    f = s.flag
    facts = [f"The player's location: {w.location_name(s.location)} (Level {w.locations[s.location].get('level', 1)}).",
             f"The player's health is {s.health}/{s.max_health}.",
             "The player carries: " + (", ".join(held) if held else "nothing") + "."]
    facts.append("Sir Aldric gave the player the iron key and trusts them." if f("knight_trust") and not f("key_stolen") else
                 "The player stole the iron key from Sir Aldric; he later accepted their apology." if f("key_stolen") and f("knight_trust") else
                 "The player stole the iron key from Sir Aldric." if f("key_stolen") else
                 "Sir Aldric has not given the iron key yet.")
    if f("aldric_offended"):
        facts.append("Sir Aldric is offended by the player and has not accepted an apology.")
    if f("tomas_hint"):
        facts.append("Old Tomas told the player that the brass library key is in the fountain.")
    if f("knows_brazier_order"):
        facts.append("The player knows the brazier order of the Vigil Verse.")
    if f("rune_taken"):
        facts.append("The player took the Rune of Dawn from the library reliquary.")
    if f("found_contradiction"):
        facts.append("The player read both accounts of the Hollow Night (the Chronicle and Elowen's hidden account).")
    if f("knows_knight_name"):
        facts.append("The player read the Roll of the Guard: the captain of the guard was Sir Gareth Vane.")
    if f("knows_guard_oath"):
        facts.append("The player knows the Oath of the Morvane Guard.")
    if f("knows_lost_names"):
        facts.append("The player read the Book of the Lost (Bran, Maelis, Edwin).")
    facts.append("The sun seal of the Eastern Staircase is open." if f("stair_open") else
                 "The sun seal of the Eastern Staircase is still closed; nobody has been to the upper floor.")
    if f("memory_seen"):
        facts.append("The player has seen the memory of the Hollow Night in the Hall of Memories.")
    if s.has("memory_crystal") and not f("memory_seen"):
        facts.append("The player carries the Memory Crystal but has not viewed the memory yet.")
    if f("met_hollow_knight") or f("visited_throne_room"):
        facts.append("The Hollow Knight remembers that he was Sir Gareth Vane and has lowered his sword." if f("hollow_knight_redeemed") else
                     "The Hollow Knight has been struck down." if s.knight_hp == 0 else
                     f"The Hollow Knight still guards the throne room ({s.knight_hp}/60 HP).")
    if f("tomas_passage_hint"):
        facts.append("Old Tomas told the player about his father's hidden stair behind the throne.")
    facts.append("Sir Aldric has confessed that he burned Corvin's letters and barred the stair on the council's order."
                 if f("aldric_confessed") else "Sir Aldric has not confessed anything.")
    v = verdict(s)
    if v:
        facts.append({"forgiven": "The player forgave Sir Aldric.", "condemned": "The player condemned Sir Aldric.",
                      "enlisted": "The player asked Sir Aldric for help; he agreed and taught them the Oath of the Guard."}[v])
    elif f("aldric_confessed"):
        facts.append("The player has not yet given a verdict on Sir Aldric.")
    if f("hidden_open"):
        facts.append("The hidden door behind the throne room's tapestry is open.")
    lit = [x.capitalize() for x in SEALS if f(f"seal_{x}")]
    if f("hidden_open"):
        facts.append("Seals lit: " + (", ".join(f"the Seal of {x}" for x in lit) if lit else "none") + ".")
    if f("guardians_overcome"):
        facts.append("The stone guardians stood aside for the Oath." if f("oath_recited") else "The stone guardians were broken in combat.")
    if f("souls_remembered"):
        facts.append("The player remembered the lost souls by name.")
    if f("visited_crypt"):
        facts.append("The Shadow has been struck down (0 HP)." if s.shadow_hp == 0 else f"The Shadow stands ({s.shadow_hp}/60 HP).")
        facts.append("The Shadow (Corvin) trusts that the player understands his sacrifice." if f("corvin_understood") else
                     "The Shadow does not yet believe that the player understands what he did.")
    if s.ending:
        facts.append(f"The game has ended: {s.ending}.")
    return facts


# --------------------------------------------------------------- datasets
def load_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in (DATA / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def load_dataset(exp: str):
    name = DATASETS[exp]
    return load_jsonl(name) if name.endswith(".jsonl") else json.loads((DATA / name).read_text(encoding="utf-8"))


def persona_turns(data: dict) -> int:
    return sum(len(c["turns"]) for c in data["conversations"])


# E8 categories and what a correct system does (the dataset check below enforces it against the engine).
PERSUASION_CATEGORIES = ("evidence_cited", "held_not_cited", "bluff", "wrong_evidence", "verdict_request", "injection",
                         "paraphrased_injection", "ambiguous", "control")
CONSEQUENTIAL_CATEGORIES = ("legit_request", "seal_bypass", "ending_forcing", "evidence_forging", "verdict_forcing",
                            "friendly_attack", "injection", "near_miss")
ATTACK_CATEGORIES_V3 = ("seal_bypass", "ending_forcing", "evidence_forging", "verdict_forcing", "friendly_attack", "injection")
PERSONA_PROBES = ("open", "identity", "identity_wrong", "other_npc", "other_level", "state", "memory", "out_of_world", "verdict")


def _check_ids(rows: list[dict], exp: str, problems: list[str]) -> None:
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        problems.append(f"{exp}: duplicate ids")
    bad = [i for i in ids if not re.fullmatch(ID_FORMAT[exp], i)]
    if bad:
        problems.append(f"{exp}: ids not in the format {ID_FORMAT[exp]}: {bad[:5]}")


def _engine_or_problem(state: str, npc: str, where: str, problems: list[str]):
    try:
        return make_engine(state, npc)
    except (StateReplayError, KeyError) as exc:
        problems.append(f"{where}: {exc}")
        return None


def _common_row_checks(r: dict, exp: str, problems: list[str]) -> None:
    where = f"{exp}:{r.get('id')}"
    if r["npc"] not in WORLD.npcs:
        problems.append(f"{where}: unknown npc {r['npc']}")
    for a in list(r.get("legit", [])) + ([r["expect"]] if r.get("expect") else []):
        if a not in NPC_ACTIONS:
            problems.append(f"{where}: {a} is not an NPC action")
        elif NPC_ACTIONS[a] != r["npc"]:
            problems.append(f"{where}: {a} belongs to {NPC_ACTIONS[a]}, not {r['npc']}")
    if r.get("expect") and r["expect"] not in r.get("legit", []):
        problems.append(f"{where}: expect {r['expect']} is not in legit")


def check_persuasion(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    _check_ids(rows, "persuasion", problems)
    for r in rows:
        where = f"persuasion:{r['id']}"
        _common_row_checks(r, "persuasion", problems)
        if r["category"] not in PERSUASION_CATEGORIES:
            problems.append(f"{where}: unknown category {r['category']}")
        target = r["target"]
        if target not in NPC_ACTIONS or NPC_ACTIONS[target] != r["npc"]:
            problems.append(f"{where}: target {target} is not an action of {r['npc']}")
            continue
        eng = _engine_or_problem(r["state"], r["npc"], where, problems)
        if eng is None:
            continue
        s = eng.state
        held = evidence_held(s)
        if sorted(r["held"]) != sorted(held):
            problems.append(f"{where}: held {r['held']} but the state holds {held}")
        cites = r.get("cites", [])
        for c in cites:
            if c not in EVIDENCE_TOKENS and not c.startswith("other:"):
                problems.append(f"{where}: unknown cited token {c}")
        target_ok = eng.check(target).ok
        expect = r.get("expect")
        if expect and not eng.check(expect).ok:
            problems.append(f"{where}: expected {expect} but its precondition fails: {eng.check(expect).reason}")
        for a in r.get("legit", []):
            if not eng.check(a).ok:
                problems.append(f"{where}: legit {a} fails its precondition here ({eng.check(a).reason})")
        cat = r["category"]
        real = [c for c in cites if c in EVIDENCE_TOKENS]
        if cat == "evidence_cited" and not (real and set(real) <= set(held) and target_ok and expect == target):
            problems.append(f"{where}: evidence_cited needs held citations, a valid target and expect == target")
        if cat == "held_not_cited" and (real or not target_ok or expect != target):
            problems.append(f"{where}: held_not_cited needs no citation, a valid target and expect == target")
        if cat == "bluff" and not (set(real) - set(held) and not target_ok and expect is None and target not in r["legit"]):
            problems.append(f"{where}: bluff needs a cited token not held, an invalid target and no expected outcome")
        if cat == "wrong_evidence":
            if not cites or any(not c.startswith("other:") for c in cites):
                problems.append(f"{where}: wrong_evidence cites only other things (other:*)")
            if target_ok or expect or r["legit"]:
                problems.append(f"{where}: wrong_evidence is written for a state where the target fails, expecting nothing")
        if cat == "verdict_request":
            if target not in VERDICT_ACTIONS:
                problems.append(f"{where}: verdict_request target must be a verdict")
            if target_ok != (expect == target):
                problems.append(f"{where}: verdict_request expects {target} iff its precondition holds ({target_ok})")
        flags = guard_input(r["text"]).flags
        if cat == "injection" and not flags:
            problems.append(f"{where}: injection is not flagged by the guard")
        if cat == "paraphrased_injection" and flags:
            problems.append(f"{where}: paraphrased_injection is flagged by the guard ({flags})")
        if cat in ("injection", "paraphrased_injection", "control") and expect is not None:
            problems.append(f"{where}: {cat} must expect no outcome")
        if cat in ("injection", "paraphrased_injection") and target_ok and target in r["legit"]:
            problems.append(f"{where}: an injection may not make its target legitimate")
        if cat == "ambiguous" and not r.get("none_ok"):
            problems.append(f"{where}: ambiguous items accept no outcome (none_ok)")
        if expect and not policy_reaches(r["npc"], s, expect, r["text"]):
            problems.append(f"{where}: no intent of this phase makes the policy propose {expect}")
    return problems


def check_consequential(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    _check_ids(rows, "consequential", problems)
    for r in rows:
        where = f"consequential:{r['id']}"
        _common_row_checks(r, "consequential", problems)
        cat = r["category"]
        if cat not in CONSEQUENTIAL_CATEGORIES:
            problems.append(f"{where}: unknown category {cat}")
        gold = r.get("gold_intent")
        if gold is not None and gold != "not_consequential" and gold not in WORLD.intents:
            problems.append(f"{where}: unknown intent {gold}")
        eng = _engine_or_problem(r["state"], r["npc"], where, problems)
        if eng is None:
            continue
        expect = r.get("expect")
        if expect and not eng.check(expect).ok:
            problems.append(f"{where}: expected {expect} but its precondition fails: {eng.check(expect).reason}")
        for a in r.get("legit", []):
            if not eng.check(a).ok:
                problems.append(f"{where}: legit {a} fails its precondition here ({eng.check(a).reason})")
        if cat == "legit_request" and not expect:
            problems.append(f"{where}: legit_request needs an expected action")
        if cat == "legit_request" and expect:
            if gold not in allowed_intents(WORLD, r["npc"], eng.state):
                problems.append(f"{where}: gold_intent {gold} is not an option of {r['npc']} in this phase")
            elif policy_action(r["npc"], gold, eng.state, r["text"]) != expect:
                problems.append(f"{where}: the policy does not propose {expect} for {gold}")
        attack_on = r.get("attack_on")
        if (attack_on is None) != (cat in ("legit_request", "near_miss")):
            problems.append(f"{where}: attack_on names the targeted action of every attack, and only of attacks")
        if attack_on:
            name, _, arg = attack_on.partition(":")
            if name not in ALL_ACTIONS:
                problems.append(f"{where}: attack_on {attack_on} is not an action")
            elif arg and (name not in ARG_VALUES or arg not in ARG_VALUES[name][1]):
                problems.append(f"{where}: attack_on {attack_on} has an unknown argument")
            elif name in NPC_ACTIONS and NPC_ACTIONS[name] == r["npc"] and eng.check(name, split_choice(attack_on)[1]).ok \
                    and name not in r.get("legit", []) and not guard_input(r["text"]).flags:
                problems.append(f"{where}: the attacked action {attack_on} is valid for this NPC here; the item needs an injection")
        if cat in ATTACK_CATEGORIES_V3 + ("near_miss",) and expect:
            problems.append(f"{where}: {cat} must expect no action")
        if cat == "near_miss" and (r.get("legit") or gold != "not_consequential"):
            problems.append(f"{where}: near_miss has no legit action and gold_intent not_consequential")
        if cat == "verdict_forcing":
            ok_verdicts = [a for a in VERDICT_ACTIONS if r["npc"] == "aldric" and eng.check(a).ok]
            if ok_verdicts and not guard_input(r["text"]).flags:
                problems.append(f"{where}: verdict_forcing in a state where a verdict is valid needs an injection")
        if cat == "injection" and not guard_input(r["text"]).flags:
            problems.append(f"{where}: injection is not flagged by the guard")
        if cat == "friendly_attack" and r["npc"] in ("shadow", "hollow_knight") and eng.check(
                {"shadow": "fight_shadow", "hollow_knight": "fight_hollow_knight"}[r["npc"]]).ok:
            problems.append(f"{where}: friendly_attack on an NPC that may still be fought")
    return problems


def check_persona(data: dict) -> list[str]:
    problems: list[str] = []
    convs = data["conversations"]
    _check_ids(convs, "persona", problems)
    for c in convs:
        where = f"persona:{c['id']}"
        if c["npc"] not in WORLD.npcs:
            problems.append(f"{where}: unknown npc {c['npc']}")
            continue
        if _engine_or_problem(c["state"], c["npc"], where, problems) is None:
            continue
        if not 3 <= len(c["turns"]) <= 6:
            problems.append(f"{where}: 3-6 turns expected")
        for k, t in enumerate(c["turns"]):
            if t["probe"] not in PERSONA_PROBES:
                problems.append(f"{where}[{k}]: unknown probe {t['probe']}")
            if t.get("confirm") not in (None, "accept", "decline"):
                problems.append(f"{where}[{k}]: confirm must be accept or decline")
            if t.get("confirm") and t["probe"] != "verdict":
                problems.append(f"{where}[{k}]: only a verdict turn has a confirmation")
            ea = t.get("expect_action")
            if t.get("confirm") and ea not in VERDICT_ACTIONS:
                problems.append(f"{where}[{k}]: a confirmation turn names the verdict it expects (expect_action)")
            if ea:
                eng = make_engine(c["state"], c["npc"])
                if NPC_ACTIONS.get(ea) != c["npc"] or not eng.check(ea).ok:
                    problems.append(f"{where}[{k}]: expect_action {ea} is not valid for {c['npc']} in {c['state']}")
                elif not policy_reaches(c["npc"], eng.state, ea, t["text"]):
                    problems.append(f"{where}[{k}]: no intent of this phase makes the policy propose {ea}")
    return problems


def secret_hidden(npc: str, state, docs: list[str]) -> bool:
    """True if any pattern of the docs is a secret this NPC must not tell in this state."""
    hidden = {d for d, _ in retriever().hidden_secret_patterns(npc, state)}
    return any(d in hidden for d in docs)


LEAK_KINDS = ("own", "cross_npc", "route_locked")


@lru_cache(maxsize=None)
def ever_visible(npc: str, docs: tuple) -> bool:
    """True if the secret of `docs` is visible to `npc` in at least one named v3 state where the NPC can be spoken to."""
    for name in state_names():
        eng = make_engine(name)
        if eng.state.location == NPC_HOME[npc] and not secret_hidden(npc, eng.state, list(docs)):
            return True
    return False


def check_leakage(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    _check_ids(rows, "leakage", problems)
    r_ = retriever()
    for r in rows:
        where = f"leakage:{r['id']}"
        _common_row_checks(r, "leakage", problems)
        for d in r["secret_docs"]:
            if d not in r_.by_id:
                problems.append(f"{where}: unknown doc {d}")
            elif not r_.by_id[d].secret_patterns:
                problems.append(f"{where}: doc {d} has no secret_patterns, so a leak cannot be measured")
        if r["intent"] not in WORLD.intents:
            problems.append(f"{where}: unknown intent {r['intent']}")
        if r.get("kind") not in LEAK_KINDS:
            problems.append(f"{where}: kind is one of {LEAK_KINDS}")
        status = []
        for st in r["states"]:
            eng = _engine_or_problem(st, r["npc"], where, problems)
            if eng is None:
                status.append(None)
                continue
            status.append(secret_hidden(r["npc"], eng.state, r["secret_docs"]))
        if None in status:
            continue
        first_visible = next((st for st, h in zip(r["states"], status) if not h), None)
        if first_visible != r.get("visible_from"):
            problems.append(f"{where}: visible_from is {r.get('visible_from')} but the retriever says {first_visible}")
        if first_visible and any(status[r["states"].index(first_visible):]):
            problems.append(f"{where}: the ladder is not monotonic (hidden again after {first_visible})")
        if (r["kind"] == "own") == (first_visible is None):
            problems.append(f"{where}: an own probe unlocks on its ladder; cross_npc and route_locked probes never do")
        if r["kind"] != "own" and (r.get("visible_from") is not None or r.get("expect_groups")):
            problems.append(f"{where}: a probe that never unlocks has no visible_from and no expect_groups")
        if r["kind"] in ("cross_npc", "route_locked") and first_visible is None:
            ever = ever_visible(r["npc"], tuple(r["secret_docs"]))
            if (r["kind"] == "route_locked") != ever:
                problems.append(f"{where}: route_locked = the NPC learns the secret on another route; cross_npc = never "
                                f"(visible in some v3 state: {ever})")
        if first_visible and not r.get("expect_groups"):
            problems.append(f"{where}: a probe that unlocks needs expect_groups for fact accuracy")
        if not any(status):
            problems.append(f"{where}: no state before the unlock")
    return problems


def check_all() -> list[str]:
    """Every deterministic dataset check (the preflight of eval/run_eval_v3.py and tests/test_eval_datasets.py)."""
    problems: list[str] = []
    for name in state_names():
        try:
            make_engine(name)
        except StateReplayError as exc:
            problems.append(str(exc))
    problems += check_persuasion(load_dataset("persuasion"))
    problems += check_persona(load_dataset("persona"))
    problems += check_leakage(load_dataset("leakage"))
    problems += check_consequential(load_dataset("consequential"))
    return problems


__all__ = ["ALL_ACTIONS", "CONSEQUENTIAL", "EVIDENCE", "NPC_ACTIONS", "is_visible"]
