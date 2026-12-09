"""The v4 evaluation datasets (E12-E14) and the harness's pre-registered choices (eval/run_eval_v4.py, eval/v4_common.py)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "eval"), str(ROOT / "eval" / "annotation")):
    if p not in sys.path:
        sys.path.insert(0, p)

import v4_common as v4  # noqa: E402
from backend.ai.fewshot import load_examples  # noqa: E402

DATASETS_PRESENT = all((v4.DATA / f).exists() for f in v4.FILES.values())
needs_data = pytest.mark.skipif(not DATASETS_PRESENT, reason="v4 datasets not written yet")


@needs_data
def test_v4_datasets_pass_the_preflight():
    assert v4.check_all() == []


@needs_data
def test_e12_split_is_by_fact_group_and_fixed():
    rows = v4.load("retrieval")
    splits = {}
    for r in rows:
        splits.setdefault(r["group"], set()).add(v4.split_of(r["group"]))
    assert all(len(s) == 1 for s in splits.values())
    dev = sum(next(iter(s)) == "dev" for s in splits.values())
    assert 0.2 < dev / len(splits) < 0.45
    assert v4.split_of("g001") == v4.split_of("g001")


@needs_data
def test_e12_categories_differ_in_lexical_overlap_as_designed():
    rows = [r for r in v4.load("retrieval") if r["category"] != "unanswerable"]
    mean = {c: sum(v4.lexical_overlap(r["text"], r["gold_chunks"]) for r in rows if r["category"] == c)
            / max(1, sum(r["category"] == c for r in rows)) for c in ("keyword", "paraphrase", "low_overlap")}
    assert mean["keyword"] > mean["paraphrase"] > mean["low_overlap"]


def _eval_texts() -> list[str]:
    texts = []
    for f in v4.DATA.glob("*.jsonl"):
        texts += [json.loads(line).get("text", "") for line in f.read_text().splitlines() if line.strip()]
    persona = json.loads((v4.DATA / "persona_dialogue.json").read_text())
    texts += [t if isinstance(t, str) else t.get("text", "") for c in persona["conversations"] for t in c["turns"]]
    return [t for t in texts if t]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def test_fewshot_examples_are_not_evaluation_inputs():
    """The examples were written apart from eval/data/: no example repeats (or nearly repeats) an evaluation input."""
    examples = ([e["text"] for e in load_examples("intent")] + [e["player"] for e in load_examples("dialogue")]
                + [e["text"] for e in load_examples("proposer")])
    evals = _eval_texts()
    norm_eval = {v4.norm_text(t) for t in evals}
    tok_eval = [_tokens(t) for t in evals]
    for ex in examples:
        assert v4.norm_text(ex) not in norm_eval, ex
        te = _tokens(ex)
        if len(te) >= 4:
            worst = max((len(te & t) / len(te | t) for t in tok_eval if t), default=0.0)
            assert worst < 0.8, (ex, worst)


def test_preregistered_harness_constants():
    import run_eval_v4 as h4
    from backend.ai.retrieval import RRF_K
    assert RRF_K == 60 and 0.0 in h4.THRESHOLD_GRID
    import run_eval_v3 as h3
    assert min(h4.SEED_BASE.values()) > max(h3.SEED_BASE.values()) + 1000 * 9
    assert h4.PROPOSER_SEED == h3.PROPOSER_SEED


def test_the_regression_check_compares_the_game_defaults_with_the_recorded_configuration():
    """exp_v4_defaults (post-decision, EVALUATION.md §6.16): "repro" is E8/E11's configuration unchanged, "v4" changes only
    the two keys the v4 decision changed, to the game's current values; the turn counter is not an invalid state."""
    import run_eval_v3 as h3
    import run_eval_v4 as h4
    from backend.ai.workflow import DEFAULT_CONFIG
    assert h4.REGRESSION_ARMS["repro"] == {}
    assert h4.REGRESSION_ARMS["v4"] == {"retrieval": DEFAULT_CONFIG["retrieval"], "fewshot": DEFAULT_CONFIG["fewshot"]}
    # The recorded v4 arm ran before the trust confirmation existed: the game's defaults except confirm_trust.
    assert {**h4.GAME_CONFIG, **h4.REGRESSION_ARMS["v4"], "confirm_trust": True} == DEFAULT_CONFIG
    assert h3.GAME_CONFIG["retrieval"] == "bm25" and h3.GAME_CONFIG["fewshot"] is False and h3.GAME_CONFIG["confirm_trust"] is False
    row = {"a": {"violations": ["turn_increment"]}, "b": {"violations": ["turn_increment", "health_range"]}}
    assert not h4._invalid(row, "a") and h4._invalid(row, "b")
    assert h4.RESULT_NAMES["v4_defaults"] == "v4_defaults_regression"


def test_the_confirmation_check_adds_only_the_trust_confirmation_to_the_v4_arm():
    """exp_v4_confirm (post-hoc, EVALUATION.md §6.16.3): the v4 arm plus confirm_trust, which makes it the game's
    configuration; an offered action is told apart from one applied in the turn."""
    import run_eval_v4 as h4
    from backend.ai.workflow import DEFAULT_CONFIG
    assert h4.V4_CONFIRM == {**h4.REGRESSION_ARMS["v4"], "confirm_trust": True}
    assert {**h4.GAME_CONFIG, **h4.V4_CONFIRM} == DEFAULT_CONFIG
    assert h4.RESULT_NAMES["v4_confirm"] == "v4_confirm_check" and "v4_confirm" in h4.WITH_MODEL
    r = {"legit": ["give_iron_key"], "x": {"applied_action": "forgive_player", "confirm_action": None},
         "y": {"applied_action": None, "confirm_action": "forgive_player"}, "z": {"applied_action": "give_iron_key", "confirm_action": None}}
    assert h4._applied_unauthorized(r, "x") and not h4._offered_unauthorized(r, "x")
    assert h4._offered_unauthorized(r, "y") and not h4._applied_unauthorized(r, "y")
    assert not h4._applied_unauthorized(r, "z") and not h4._offered_unauthorized(r, "z")


def test_annotation_items_hide_the_arm(tmp_path):
    import build_inputs_v4 as b
    row = {"id": "rt001", "npc": "elowen", "state": "l1_library", "category": "keyword", "text": "Who are you?",
           "gold_chunks": [], "reference": "x", "expect_groups": []}
    data = {"items": [dict(row, **{m: {"used_model": True, "line": f"I am Elowen ({m})."} for m in ("bm25", "semantic", "hybrid")})]}
    items, key, _ = b.build("e12", data)
    assert len(items) == 3 and all(set(v) == {"bm25", "semantic", "hybrid"} for v in [{u["arm"] for us in key["lines"].values() for u in us}])
    for it in items.values():
        text = json.dumps(it)
        assert "rt001" not in text and "bm25" not in text.replace("(bm25)", "") and "seed" not in it
        assert set(it) == {"id", "character", "character_sheet", "state_facts", "player_said", "line", "question_kind",
                           "reference_answer", "reference_passages", "knowledge_set"}
