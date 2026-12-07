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


# ---------------------------------------------------------------- v3 knowledge (A11)
def _route_states():
    from backend.engine import Engine
    from tests.conftest import ROUTES, play
    yield GameState()
    for route in ROUTES.values():
        eng = Engine()
        for step in route:
            play(eng, [step])
            yield eng.state.clone()


def test_every_secret_is_gated():
    # A document with secret patterns that everyone may read at once would make its secret no secret at all.
    for d in get_retriever().docs:
        if d.secret_patterns:
            assert "all" not in d.known_by or d.requires or d.requires_items or d.requires_any, d.id


def test_visible_documents_never_carry_a_secret_the_character_must_not_tell():
    # Retrieval and the fallback lore line pass a visible document to the character; none may contain a hidden secret.
    import re
    r = get_retriever()
    from backend.engine import load_world
    for state in _route_states():
        for npc in load_world().npcs:
            hidden = r.hidden_secret_patterns(npc, state)
            for d in r.visible_docs(npc, state):
                for text in [d.summary] + d.paragraphs:
                    leaks = [doc for doc, p in hidden if re.search(p, text, re.I)]
                    assert not leaks, (npc, d.id, leaks, state.location)


def test_each_character_sees_its_secrets_only_in_their_phase():
    from backend.engine import Engine
    from tests.conftest import PEACEFUL_ROUTE, VIGIL_ROUTE, play
    r = get_retriever()

    def at(route, action):
        eng = Engine()
        play(eng, route[:[s[0] for s in route].index(action)])
        return eng.state

    def vis(npc, state):
        return {d.id for d in r.visible_docs(npc, state)}
    start = GameState()
    # The captain's name is learned only from the Roll of the Guard (review AI-9): before it, the captain without his name.
    assert "aldric_guilt" not in vis("aldric", start) and "guard_captain" not in vis("aldric", start)
    assert "guard_captain_public" in vis("aldric", start)
    roll = Engine()
    play(roll, PEACEFUL_ROUTE[:PEACEFUL_ROUTE.index(("read_book", {"book": "guard_roll"}, "player")) + 1])
    assert "guard_captain" in vis("aldric", roll.state) and "guard_captain_public" not in vis("aldric", roll.state)
    before_confession = at(PEACEFUL_ROUTE, "aldric_confesses")
    # All three fragments are held, but he confesses only when the engine records it (review AI-3, STORY.md §4).
    assert "aldric_guilt" not in vis("aldric", before_confession) and "aldric_confession" not in vis("aldric", before_confession)
    assert "aldric_guilt" in vis("aldric", at(PEACEFUL_ROUTE, "forgive_aldric"))
    assert "aldric_guilt" not in vis("tomas", before_confession) and "aldric_confession" not in vis("tomas", before_confession)
    after = at(PEACEFUL_ROUTE, "forgive_aldric")
    assert "aldric_confession" in vis("tomas", after) and "aldric_confession" in vis("elowen", after)
    # The Hollow Knight does not know his own name until he remembers it.
    knight = at(PEACEFUL_ROUTE, "hollow_knight_remembers")
    assert "hollow_knight_self" not in vis("hollow_knight", knight)
    assert {"guard_captain", "hollow_knight_self"} <= {d for d, _ in r.hidden_secret_patterns("hollow_knight", knight)}
    assert "hollow_knight_self" in vis("hollow_knight", at(PEACEFUL_ROUTE, "take_decree"))
    # Tomas's stair: only with the decree in hand; everyone else only once he has told it.
    assert "tomas_passage" not in vis("tomas", knight) and "tomas_passage" in vis("tomas", at(PEACEFUL_ROUTE, "reveal_passage"))
    assert "hidden_stair_known" not in vis("aldric", at(PEACEFUL_ROUTE, "reveal_passage"))
    assert "hidden_stair_known" in vis("aldric", at(PEACEFUL_ROUTE, "aldric_confesses"))
    # The vigil: the Shadow speaks of it only to one it trusts.
    assert "ending_vigil" not in vis("shadow", at(VIGIL_ROUTE, "acknowledge_sacrifice"))
    assert "ending_vigil" in vis("shadow", at(VIGIL_ROUTE, "take_up_vigil"))
    assert "ending_vigil" not in vis("aldric", at(VIGIL_ROUTE, "take_up_vigil"))
    # Rooms of the upper floor and below are known once visited.
    assert "location_catacombs" not in vis("tomas", knight) and "location_catacombs" in vis("tomas", at(PEACEFUL_ROUTE, "activate_seal"))


def test_new_gating_keys(tmp_path):
    from backend.ai.retrieval import Retriever
    (tmp_path / "a.md").write_text("---\nid: a\ntitle: A\nknown_by: [all]\nrequires: []\nrequires_items: [royal_decree]\n"
                                   "requires_any: [memory_seen, hidden_open]\nforbids: [heart_destroyed]\nsummary: s\n---\nText.\n")
    r = Retriever(tmp_path)
    s = GameState()
    assert not r.visible_docs("tomas", s)
    s.inventory.append("royal_decree")
    assert not r.visible_docs("tomas", s)                 # requires_any: none of the flags
    s.flags["hidden_open"] = True
    assert [d.id for d in r.visible_docs("tomas", s)] == ["a"]
    s.flags["heart_destroyed"] = True
    assert not r.visible_docs("tomas", s)                 # forbids


def test_rewritten_documents_carry_the_v3_facts():
    r = get_retriever()
    text = {d.id: " ".join([d.summary] + d.paragraphs) for d in r.docs}
    assert "three hundred years" in text["castle_morvane"] and "forty" not in text["castle_morvane"].lower()
    assert "three seals" in text["peace_condition"] and "trust" not in text["peace_condition"]
    assert "Corvin's Prison" in text["location_crypt"]
    assert "Seals of Truth, Courage and Mercy" in text["game_rules"] and "Eternal Guardian" in text["game_rules"]
    assert not any("forty years" in t for t in text.values())
    new_rooms = {"barracks", "chapel", "east_stair", "royal_gallery", "royal_hall", "bedchamber", "alchemy_lab",
                 "hall_of_memories", "throne_room", "hidden_stair", "catacombs", "lost_souls", "guardians_hall", "heart_chamber"}
    assert {f"location_{room}" for room in new_rooms} <= set(text)


def test_v3_prompts_exist_and_the_old_versions_stay_selectable():
    from backend.ai.prompts import all_prompts
    tags = {p.tag for p in all_prompts()}
    assert {"npc_dialogue.v4", "npc_action_followup.v3", "narrator_area_intro.v3", "narrator_epilogue.v4"} <= tags
    assert {"npc_dialogue.v2", "npc_dialogue.v3", "npc_action_followup.v1", "npc_action_followup.v2",
            "narrator_area_intro.v1", "narrator_area_intro.v2", "narrator_epilogue.v2", "narrator_epilogue.v3"} <= tags
    with pytest.raises(KeyError):
        load_prompt("npc_dialogue.v4").render("system", npc_name="x")
