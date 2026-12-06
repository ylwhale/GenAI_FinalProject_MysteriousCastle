import pytest

from backend.ai.prompts import all_prompts, load_prompt
from backend.ai.retrieval import get_retriever
from backend.engine import GameState


def test_all_prompts_parse_and_have_ids():
    prompts = all_prompts()
    assert {p.id for p in prompts} >= {"npc_dialogue", "npc_dialogue_basic", "decision_semif_direct", "narrator_epilogue"}
    for p in prompts:
        assert p.version >= 1 and p.sections


def test_prompt_missing_placeholder_raises():
    with pytest.raises(KeyError):
        load_prompt("npc_dialogue.v2").render("system", npc_name="x")


def test_character_knowledge_scope():
    r = get_retriever()
    s = GameState()
    s.flags["visited_library"] = True
    aldric_docs = {d.id for d in r.visible_docs("aldric", s)}
    elowen_docs = {d.id for d in r.visible_docs("elowen", s)}
    assert "brazier_puzzle" not in aldric_docs and "brazier_puzzle" in elowen_docs
    assert "hollow_night_truth" not in aldric_docs and "fountain_key" not in aldric_docs
    hits = r.search("what order do I light the braziers", "aldric", s)
    assert all(h["doc_id"] != "brazier_puzzle" for h in hits)
    hits = r.search("what order do I light the braziers", "elowen", s)
    assert hits[0]["doc_id"] == "brazier_puzzle"


def test_progression_gate():
    r = get_retriever()
    s = GameState()
    assert "fountain_key" not in {d.id for d in r.visible_docs("tomas", s)}
    s.flags["visited_courtyard"] = True
    assert "fountain_key" in {d.id for d in r.visible_docs("tomas", s)}


def test_self_reference_and_hidden_secrets():
    r = get_retriever()
    s = GameState()
    hits = r.search("Who are you?", "tomas", s, npc_name="Old Tomas")
    assert hits and hits[0]["doc_id"] == "npc_tomas"
    hidden = {doc for doc, _ in r.hidden_secret_patterns("aldric", s)}
    assert {"brazier_puzzle", "fountain_key", "hollow_night_truth"} <= hidden
