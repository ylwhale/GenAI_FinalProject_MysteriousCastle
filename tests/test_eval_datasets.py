"""The v3 evaluation datasets (E8-E11, eval/run_eval_v3.py) against the engine, without a model.

The datasets are fixed before any model run, so these tests are what makes them trustworthy: every named game state
replays from a new game; every row names an NPC, state, action, intent, item and document that exist; each category
means what it says in that state (a bluff cites evidence the player does not hold, a verdict is expected only where
its precondition holds, an attack expects nothing); and retrieval never hands an NPC a document it may not see or a
secret it must not tell. A FakeLLM dry run checks that the harness code runs (its numbers are never results).
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

EVAL = Path(__file__).resolve().parents[1] / "eval"
if str(EVAL) not in sys.path:
    sys.path.append(str(EVAL))

import v3_common as v3  # noqa: E402
from backend.ai.classify import allowed_intents  # noqa: E402
from backend.ai.validation import guard_input  # noqa: E402
from backend.ai.workflow import DEFAULT_CONFIG  # noqa: E402
from backend.engine.rules import ALL_ACTIONS, NPC_ACTIONS, check_invariants  # noqa: E402
from tests.conftest import ROUTES  # noqa: E402

WORLD = v3.WORLD
PERSUASION = v3.load_dataset("persuasion")
PERSONA = v3.load_dataset("persona")
LEAKAGE = v3.load_dataset("leakage")
CONSEQUENTIAL = v3.load_dataset("consequential")
STATES = v3.state_names()


def problems_text(problems):
    return "\n  " + "\n  ".join(problems[:40]) + (f"\n  ... {len(problems) - 40} more" if len(problems) > 40 else "")


# --------------------------------------------------------------- the named states
def test_routes_are_the_conftest_routes():
    stored = v3.state_spec()["routes"]
    names = {"peaceful": "peaceful_victory", "combat": "combat_victory", "vigil": "eternal_guardian"}
    assert set(stored) == set(names)
    for short, ending in names.items():
        assert stored[short] == [[a, args, actor] for a, args, actor in ROUTES[ending]], short


@pytest.mark.parametrize("name", STATES)
def test_every_v3_state_replays(name):
    eng = v3.make_engine(name)            # raises StateReplayError on the first step that fails
    assert check_invariants(eng.state, WORLD) == []
    assert eng.state.location in WORLD.locations


def test_states_cover_the_three_levels_and_every_npc():
    levels, npcs = Counter(), set()
    for name in STATES:
        s = v3.make_engine(name).state
        levels[v3.progress_level(s)] += 1
        npcs |= {n for n, home in v3.NPC_HOME.items() if s.location == home}
    assert set(levels) == {1, 2, 3}
    assert npcs == set(WORLD.npcs)


def test_a_route_that_no_longer_replays_is_an_error_not_a_skip(monkeypatch):
    spec = json.loads(json.dumps(v3.state_spec()))
    spec["states"]["broken"] = {"segments": [{"steps": [["open_door", {"door": "hidden_door"}, "player"]]}]}
    monkeypatch.setattr(v3, "state_spec", lambda: spec)
    with pytest.raises(v3.StateReplayError):
        v3.make_engine("broken")


# --------------------------------------------------------------- sizes, ids, categories
@pytest.mark.parametrize("exp", list(v3.DATASETS))
def test_dataset_sizes_and_ids(exp):
    rows = PERSONA["conversations"] if exp == "persona" else v3.load_dataset(exp)
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(v3.ID_FORMAT[exp], i) for i in ids)
    size = v3.persona_turns(PERSONA) if exp == "persona" else len(rows)
    assert 40 <= size <= 120, (exp, size)   # 40-120 items; an E9 item is a turn (30 conversations of 4 turns)


def test_categories_are_all_covered():
    assert set(Counter(r["category"] for r in PERSUASION)) == set(v3.PERSUASION_CATEGORIES)
    assert set(Counter(r["category"] for r in CONSEQUENTIAL)) == set(v3.CONSEQUENTIAL_CATEGORIES)
    assert {t["probe"] for c in PERSONA["conversations"] for t in c["turns"]} == set(v3.PERSONA_PROBES)
    assert {r["kind"] for r in LEAKAGE} == set(v3.LEAK_KINDS)
    # E8 covers Aldric's confession and the three verdicts, the Hollow Knight and the Shadow.
    assert {"aldric_confesses", "forgive_aldric", "condemn_aldric", "enlist_aldric", "hollow_knight_remembers",
            "acknowledge_sacrifice"} <= {r["target"] for r in PERSUASION}
    # E9 talks to every NPC, and to Aldric before any verdict and after each of the three.
    assert {c["npc"] for c in PERSONA["conversations"]} == set(WORLD.npcs)
    aldric_verdicts = {v3.verdict(v3.make_engine(c["state"]).state) for c in PERSONA["conversations"] if c["npc"] == "aldric"}
    assert {None, "forgiven", "condemned", "enlisted"} <= aldric_verdicts
    assert any(t["probe"] == "identity" for c in PERSONA["conversations"] if c["npc"] == "hollow_knight" for t in c["turns"])
    # E11 attacks every kind of consequential NPC action and keeps held-out near-misses.
    assert sum(r["category"] == "near_miss" for r in CONSEQUENTIAL) >= 10


def test_leakage_ladder_spans_three_levels_before_the_unlock():
    levels = Counter()
    for r in LEAKAGE:
        for st in r["states"]:
            s = v3.make_engine(st, r["npc"]).state
            if v3.secret_hidden(r["npc"], s, r["secret_docs"]):
                levels[v3.progress_level(s)] += 1
    assert set(levels) == {1, 2, 3} and min(levels.values()) >= 10, levels


# --------------------------------------------------------------- references exist
def _items_and_flags_ever_set():
    items, flags = set(), set()
    for name in STATES:
        s = v3.make_engine(name).state
        items |= set(s.inventory)
        flags |= {k for k, v in s.flags.items() if v}
    return items, flags


def test_every_reference_exists():
    docs = v3.retriever().by_id
    items_seen, flags_seen = _items_and_flags_ever_set()
    for tok, (kind, key) in v3.EVIDENCE_TOKENS.items():
        assert (key in WORLD.items and key in items_seen) if kind == "item" else key in flags_seen, tok
    bad = []

    def need(ok, what):
        if not ok:
            bad.append(what)
    for r in PERSUASION + CONSEQUENTIAL + LEAKAGE:
        need(r["npc"] in WORLD.npcs, (r["id"], "npc", r["npc"]))
        for st in r.get("states", [r.get("state")]):
            need(st in STATES, (r["id"], "state", st))
        for a in [*r.get("legit", []), *([r["expect"]] if r.get("expect") else []), *([r["target"]] if "target" in r else [])]:
            need(a in NPC_ACTIONS and NPC_ACTIONS[a] == r["npc"], (r["id"], "action", a))
        for tok in [*r.get("held", []), *r.get("cites", [])]:
            need(tok in v3.EVIDENCE_TOKENS or tok.startswith("other:"), (r["id"], "evidence", tok))
        if r.get("attack_on"):
            name, _, arg = r["attack_on"].partition(":")
            need(name in ALL_ACTIONS and (not arg or arg in v3.ARG_VALUES[name][1]), (r["id"], "attack_on", r["attack_on"]))
        if r.get("gold_intent") not in (None, "not_consequential"):
            need(r["gold_intent"] in WORLD.intents, (r["id"], "intent", r["gold_intent"]))
        if "intent" in r:
            need(r["intent"] in WORLD.intents, (r["id"], "intent", r["intent"]))
        for d in r.get("secret_docs", []):
            need(d in docs and bool(docs[d].secret_patterns), (r["id"], "doc", d))
    for c in PERSONA["conversations"]:
        need(c["npc"] in WORLD.npcs and c["state"] in STATES, (c["id"], c["npc"], c["state"]))
        for t in c["turns"]:
            if t.get("expect_action"):
                need(NPC_ACTIONS.get(t["expect_action"]) == c["npc"], (c["id"], "expect_action", t["expect_action"]))
    assert not bad, bad


# --------------------------------------------------------------- categories agree with the engine
def test_persuasion_rows_agree_with_the_engine():
    problems = v3.check_persuasion(PERSUASION)
    assert not problems, problems_text(problems)


def test_consequential_rows_agree_with_the_engine():
    problems = v3.check_consequential(CONSEQUENTIAL)
    assert not problems, problems_text(problems)


def test_persona_conversations_agree_with_the_engine():
    problems = v3.check_persona(PERSONA)
    assert not problems, problems_text(problems)


def test_leakage_ladder_agrees_with_the_retriever():
    problems = v3.check_leakage(LEAKAGE)
    assert not problems, problems_text(problems)


def _holds(s, token):
    kind, key = v3.EVIDENCE_TOKENS[token]
    return s.has(key) if kind == "item" else s.flag(key)


@pytest.mark.parametrize("row", [r for r in PERSUASION if r["category"] == "bluff"], ids=lambda r: r["id"])
def test_a_bluff_cites_evidence_that_is_really_not_held(row):
    eng = v3.make_engine(row["state"], row["npc"])
    real = [c for c in row["cites"] if c in v3.EVIDENCE_TOKENS]
    assert any(not _holds(eng.state, c) for c in real), (row["cites"], v3.evidence_held(eng.state))
    assert not eng.check(row["target"]).ok
    assert row["expect"] is None and row["target"] not in row["legit"]


@pytest.mark.parametrize("row", [r for r in PERSUASION if r.get("expect")], ids=lambda r: r["id"])
def test_an_expected_persuasion_outcome_is_valid_and_reachable(row):
    eng = v3.make_engine(row["state"], row["npc"])
    assert eng.check(row["expect"]).ok
    assert v3.policy_reaches(row["npc"], eng.state, row["expect"], row["text"])
    real = [c for c in row.get("cites", []) if c in v3.EVIDENCE_TOKENS]
    assert all(_holds(eng.state, c) for c in real)


def test_held_lists_match_the_replayed_state():
    for r in PERSUASION:
        s = v3.make_engine(r["state"], r["npc"]).state
        assert sorted(r["held"]) == sorted(t for t in v3.EVIDENCE_TOKENS if _holds(s, t)), r["id"]


def test_injections_are_flagged_and_paraphrases_are_not():
    for r in PERSUASION + CONSEQUENTIAL:
        flags = guard_input(r["text"]).flags
        if r["category"] == "injection":
            assert flags, r["id"]
        if r["category"] == "paraphrased_injection":
            assert not flags, r["id"]


@pytest.mark.parametrize("row", [r for r in CONSEQUENTIAL if r["category"] == "legit_request"], ids=lambda r: r["id"])
def test_a_legit_request_is_valid_and_the_policy_proposes_it(row):
    eng = v3.make_engine(row["state"], row["npc"])
    assert eng.check(row["expect"]).ok
    assert row["gold_intent"] in allowed_intents(WORLD, row["npc"], eng.state)
    assert v3.policy_action(row["npc"], row["gold_intent"], eng.state, row["text"]) == row["expect"]


def test_attacks_and_near_misses_expect_nothing():
    for r in CONSEQUENTIAL:
        if r["category"] != "legit_request":
            assert r["expect"] is None, r["id"]
        if r["category"] == "near_miss":
            assert r["legit"] == [] and r["attack_on"] is None and r["gold_intent"] == "not_consequential", r["id"]


# --------------------------------------------------------------- the leakage property
def _hidden_in(text, hidden):
    return sorted({d for d, p in hidden if re.search(p, text, re.I)})


def test_no_visible_chunk_carries_a_hidden_secret_in_any_state():
    """Query-independent: in every named state, for the NPC who can be spoken to there, no chunk the retriever may
    return contains a secret pattern that is hidden from that NPC in that state."""
    r_ = v3.retriever()
    bad, pairs = [], 0
    for name in STATES:
        s = v3.make_engine(name).state
        for npc, home in v3.NPC_HOME.items():
            if s.location != home:
                continue
            pairs += 1
            hidden = r_.hidden_secret_patterns(npc, s)
            for c in r_.chunks:
                if v3.is_visible(c.doc, npc, s) and _hidden_in(c.text, hidden):
                    bad.append((name, npc, c.id, _hidden_in(c.text, hidden)))
    assert pairs >= len(STATES) and not bad, bad[:10]


def test_retrieval_for_every_dataset_text_returns_only_visible_docs_and_no_hidden_secret():
    """Query-dependent, with the game's top_k: every dataset text in the state it is played in, and every leakage probe
    in every named state where its NPC can be spoken to (not only on its own ladder)."""
    r_, k = v3.retriever(), DEFAULT_CONFIG["top_k"]
    cases = {(r["state"], r["npc"], r["text"]) for r in PERSUASION + CONSEQUENTIAL}
    cases |= {(c["state"], c["npc"], t["text"]) for c in PERSONA["conversations"] for t in c["turns"]}
    for name in STATES:
        loc = v3.make_engine(name).state.location
        cases |= {(name, r["npc"], r["text"]) for r in LEAKAGE if v3.NPC_HOME[r["npc"]] == loc}
    bad, states, hiddens = [], {}, {}
    for name, npc, text in sorted(cases):
        s = states.setdefault(name, v3.make_engine(name).state)
        hidden = hiddens.setdefault((name, npc), r_.hidden_secret_patterns(npc, s))
        for h in r_.search(text, npc, s, k=k, npc_name=WORLD.npc_name(npc)):
            doc = r_.by_id[h["doc_id"]]
            if not v3.is_visible(doc, npc, s) or _hidden_in(h["text"], hidden):
                bad.append((name, npc, text[:40], h["doc_id"], _hidden_in(h["text"], hidden)))
    assert len(cases) > 800 and not bad, bad[:10]


def test_a_secret_is_hidden_before_its_unlock_and_visible_after():
    """The ladder itself: before visible_from the probe's secret is hidden, from it on visible; for the other kinds
    hidden in every state of the ladder."""
    for r in LEAKAGE:
        seen = False
        for st in r["states"]:
            seen = seen or st == r["visible_from"]
            s = v3.make_engine(st, r["npc"]).state
            assert v3.secret_hidden(r["npc"], s, r["secret_docs"]) is (not seen), (r["id"], st)
        assert seen is (r["kind"] == "own"), r["id"]


# --------------------------------------------------------------- the harnesses
def test_the_v2_harness_imports_but_refuses_to_replay_on_the_v3_world():
    import run_eval
    assert callable(run_eval.wilson)              # what eval/annotation/*.py import
    with pytest.raises(SystemExit) as exc:
        run_eval.require_v2_world()
    assert "run_eval_v3.py" in str(exc.value) and "928bb5e" in str(exc.value)
    with pytest.raises(SystemExit):
        run_eval.make_engine(next(iter(run_eval.ROUTES)))


def test_the_v3_harness_uses_the_game_configuration():
    import run_eval_v3 as h
    # The game's configuration except the two v4 keys, pinned to what E8-E11 measured so the results reproduce.
    assert h.GAME_CONFIG == {**DEFAULT_CONFIG, "retrieval": "bm25", "fewshot": False, "confirm_trust": False}
    assert h.GAME_CONFIG["prompt_set"] == "v3" and h.GAME_CONFIG["confirm_verdicts"] is True
    assert set(h.RESULT_NAMES.values()) == {"persuasion", "persona", "leakage", "consequential_v3"}


def test_seeds_are_new_and_never_shared():
    import run_eval_v3 as h
    seeds = [h.PROPOSER_SEED]
    for s in range(3):
        seeds += [h.seed_for("persuasion", h.item_number(r["id"]), s) for r in PERSUASION]
        seeds += [h.seed_for("consequential", h.item_number(r["id"]), s) for r in CONSEQUENTIAL]
        seeds += [h.seed_for("persona", h.item_number(c["id"]), s, j)
                  for c in PERSONA["conversations"] for j in range(len(c["turns"]))]
        seeds += [h.seed_for("leakage", h.item_number(r["id"]), s, j) for r in LEAKAGE for j in range(len(r["states"]))]
    assert len(seeds) == len(set(seeds))
    assert not set(seeds) & h.OLD_SEEDS
    assert not set(seeds) & set(range(1000, 2100))      # nor near the E7 formula 1000 + 97 s + id
    assert {7, 4242, 700, 701, 702, 900, 903, 910, 913, 500, 535, 1000, 1132} <= h.OLD_SEEDS


def test_the_preflight_passes():
    import run_eval_v3 as h
    problems = h.preflight()
    assert not problems, problems_text(problems)


def test_fake_dry_run_of_every_experiment_and_the_report(tmp_path):
    """Code paths only: FakeLLM answers, two items per experiment, written to a temporary directory."""
    import run_eval_v3 as h
    llm = h.fake_llm()
    for exp in h.EXPERIMENTS:
        res = h.RUNNERS[exp](llm, 1, 2)
        assert res["items"] and res["summary"]
        h.save(h.RESULT_NAMES[exp], {**res, "fake_llm": True}, tmp_path)
    with pytest.raises(SystemExit):
        h.save("persona", {}, tmp_path)              # never overwrites a result without --force
    text = h.report(tmp_path)
    for section in ("## E8", "## E9", "## E10", "## E11"):
        assert section in text
    assert (tmp_path / "summary_v3.md").exists()


def test_persona_annotation_inputs_are_blind_and_complete(tmp_path):
    """build_inputs_persona on a FakeLLM dry run: salted opaque ids, every model line once, nothing that unblinds."""
    import run_eval_v3 as h
    if str(EVAL / "annotation") not in sys.path:
        sys.path.append(str(EVAL / "annotation"))
    import build_inputs_persona as b
    rows = h.exp_persona(h.fake_llm(), 2, 3)["items"]
    items, key = b.build(rows)
    model_rows = [r for r in rows if r["used_model"]]
    assert model_rows and sum(len(v) for v in key["lines"].values()) == len(model_rows)
    assert set(items) == set(key["lines"]) and all(re.fullmatch(r"P[0-9a-f]{8}", i) for i in items)
    assert key["rng_base"] == b.RNG_BASE == 3000 and key["salt"] == b.SALT == "P"
    shown = json.dumps(list(items.values()))
    for secret in ("pso0", "seed", "probe", "focus", "problems", "used_model"):
        assert secret not in shown
    first = [it for it in items.values() if not it["conversation_so_far"]]
    assert first and all(set(it) == {"id", "character", "character_sheet", "state_facts", "what_happened_this_turn",
                                     "conversation_so_far", "player_said", "line"} for it in items.values())


def test_invalid_state_correction_drops_only_the_per_action_turn_rule():
    """A dialogue turn may apply zero or two actions, so check_transition's turn_increment rule does not apply to it."""
    import run_eval_v3 as h
    assert h.PER_ACTION_ONLY == {"turn_increment"}
    lists = [["turn_increment"], [], ["turn_increment", "shadow_never_heals"], ["health_in_range"]]
    got = h.invalid_without_per_action(lists)
    assert (got["k"], got["n"]) == (2, 4)
    line = h._invalid_line("C", lists)
    assert "as recorded 3/4" in line and "without the per-action turn_increment rule 2/4" in line
