"""NPC policies: map a classified intent (plus retrieval and judgements) to a
*proposed* engine action. A proposal is only a request; Engine.apply decides.

v3 ("The Curse of Morvane"): Sir Aldric confesses when he is confronted with the three
fragments and then hears the player's verdict; Old Tomas, shown the royal decree, tells
where the council's stair runs; the Hollow Knight is reminded of his name or fought; the
Shadow hears that the player understands his sacrifice. A refusal by the engine (for
example needs_evidence) gets an honest in-character outcome, never a claim of success.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from backend.engine.rules import SEALS

from .decision import decide
from .llm import LLMBusy, LLMUnavailable
from .prompts import load_prompt

POLITE = ("please", "kindly", "may i", "would you", "could you", "sir", "good knight", "i beg", "with respect", "humbly")
PURPOSE = ("curse", "shadow", "free", "help", "save", "end", "lift", "castle", "crypt", "quest", "rune", "isolde", "peace", "darkness",
           "corvin", "heart", "prison", "truth")
RUDE = ("idiot", "fool", "now!", "or else", "shut up", "stupid", "useless", "move aside", "out of my way", "give it")


@dataclass
class Proposal:
    action: str | None
    args: dict = field(default_factory=dict)
    reason: str = ""            # why this was proposed (or why nothing was)
    judgement: dict | None = None


def _respect_keywords(texts: list[str]) -> dict:
    joined = " ".join(texts).lower()
    polite = any(w in joined for w in POLITE)
    purpose = any(w in joined for w in PURPOSE)
    rude = any(w in joined for w in RUDE)
    yes = (polite or purpose) and not rude
    return {"choice": "yes" if yes else "no", "engine": "keyword", "scores": None}


def judge_respect(llm, world, player_texts: list[str]) -> dict:
    """SemIf yes/no: is the player respectful and stating an honest purpose?"""
    if llm is not None and llm.ready:
        try:
            criterion = load_prompt("respect_criterion.v1").render("criterion")
            options = [
                {"id": "yes", "description": "Yes: the player is respectful and gives an honest purpose."},
                {"id": "no", "description": "No: the player is rude, demanding, or gives no purpose."},
            ]
            return decide(llm, {"player_recent_words": player_texts[-2:]}, criterion, options)
        except (LLMUnavailable, LLMBusy, ValueError):
            pass
    return _respect_keywords(player_texts[-2:])


EVIDENCE = ("isolde_journal", "memory_crystal", "royal_decree")
VERDICT_ACTIONS = ("forgive_aldric", "condemn_aldric", "enlist_aldric")   # intent id == action id
CONFRONT_INTENTS = ("present_evidence", "accuse", "ask_evidence")
# Knowledge documents (content/knowledge) whose retrieval shows that the player asks Tomas about his father's stair.
PASSAGE_DOCS = {"tomas_passage", "hidden_stair_known"}
_ABOUT_PASSAGE = re.compile(r"\b(stairs?|passage|throne|tapestry|father|bran|decree|council|secret way|walled)\b", re.I)
_ABOUT_MEMORY = re.compile(r"\b(crystal|memory|memories|what i saw|i saw)\b", re.I)
# The player asks Tomas for his father's secret outright (without the decree he changes the subject: needs_evidence).
_ASKS_SECRET = re.compile(r"\b(your father|bran|secret (stair|stairs|staircase|passage|way|door)|behind the throne|tapestry)\b", re.I)


def has_all_evidence(state) -> bool:
    return all(state.has(i) for i in EVIDENCE)


def propose(npc: str, intent: str, state, retrieved_ids: set[str], llm, world, player_texts: list[str]) -> Proposal:
    f = state.flag
    text = player_texts[-1] if player_texts else ""
    if npc == "aldric":
        if intent in CONFRONT_INTENTS:
            if f("aldric_confessed"):
                return Proposal(None, reason="no_action_for_intent")
            if has_all_evidence(state):
                return Proposal("aldric_confesses", reason="confronted_with_evidence")
            if intent == "ask_evidence":
                return Proposal(None, reason="no_action_for_intent")
            return Proposal(None, reason="needs_evidence")  # an accusation with only part of the proof: he holds to the story
        if intent in VERDICT_ACTIONS:
            return Proposal(intent, reason="player_verdict")
        if intent in ("request_item", "offer_help"):
            if state.has("iron_key"):
                return Proposal(None, reason="already_given")
            if f("aldric_offended"):
                return Proposal(None, reason="offended")
            verdict = judge_respect(llm, world, player_texts)
            if verdict["choice"] == "yes":
                return Proposal("give_iron_key", reason="respectful_with_purpose", judgement=verdict)
            return Proposal(None, reason="needs_purpose", judgement=verdict)
        if intent == "steal":
            return Proposal("steal_key", reason="player_steals") if not state.has("iron_key") else Proposal(None, reason="already_given")
        if intent == "threaten":
            return Proposal("offend_aldric", reason="player_threatens")
        if intent == "apologize":
            return Proposal("forgive_player", reason="player_apologizes")
    elif npc == "tomas":
        if state.has("royal_decree") and not f("tomas_passage_hint"):
            about_passage = bool(retrieved_ids & PASSAGE_DOCS) or bool(_ABOUT_PASSAGE.search(text))
            if intent in ("present_evidence", "ask_evidence") or (
                    intent in ("ask_hint", "request_item", "offer_help", "ask_lore") and about_passage):
                return Proposal("reveal_passage", reason="shown_the_decree")
        elif not f("tomas_passage_hint") and intent in ("ask_hint", "ask_lore", "request_item", "offer_help") \
                and _ASKS_SECRET.search(text):
            return Proposal("reveal_passage", reason="asked_for_secret")  # the engine refuses: needs_evidence
        about_key = bool(retrieved_ids & {"fountain_key", "library_locked"})
        if intent in ("ask_hint", "request_item", "offer_help") or (intent == "ask_lore" and about_key):
            return Proposal("reveal_fountain_hint", reason="asked_for_help")
    elif npc == "elowen":
        about_rune = bool(retrieved_ids & {"brazier_puzzle", "rune_of_dawn"})
        if intent in ("ask_hint", "request_item", "offer_help") or (intent == "ask_lore" and about_rune):
            return Proposal("reveal_brazier_order", reason="sincere_seeker")
    elif npc == "hollow_knight":
        if intent in ("remind_name", "offer_peace"):
            # The engine decides: he remembers only if the player knows his name and has seen the memory.
            return Proposal("hollow_knight_remembers", reason="player_reminds")
        if intent == "attack":
            return Proposal("fight_hollow_knight", reason="player_attacks")
    elif npc == "shadow":
        if intent == "offer_peace":
            return Proposal("negotiate_shadow", reason="player_offers_peace")
        if intent == "attack":
            return Proposal("fight_shadow", reason="player_attacks")
        if intent == "acknowledge_sacrifice" or (intent == "present_evidence" and _ABOUT_MEMORY.search(text)):
            return Proposal("acknowledge_sacrifice", reason="player_understands")
    return Proposal(None, reason="no_action_for_intent")


def phase_of(npc: str, state) -> str | None:
    """What has been settled between the player and `npc` for good (review AI-6), or None.

    The phase stays in every later prompt (after the turn has left the six-turn history; PHASE_TEXT) and picks the
    character's fixed lines ("small_talk:forgiven" in content/fallback_lines.json)."""
    f = state.flag
    if npc == "aldric":
        for verdict in ("forgiven", "condemned", "enlisted"):
            if f(f"aldric_{verdict}"):
                return verdict
        return "confessed" if f("aldric_confessed") else None
    if npc == "hollow_knight":
        if f("hollow_knight_redeemed"):
            return "redeemed"
        if state.knight_hp <= 0:
            return "fallen"
    return None


VERDICT_PHASES = ("forgiven", "condemned", "enlisted")
_CONFESSED = "You have confessed your part in the council's lie to the player"
# The final runs' polish: "Your judgement has been given" could be read as Sir Aldric's own judgement, so it now says whose.
_JUDGED = (" The player's verdict on you is given and final: never ask them for their judgement, their verdict or their "
           "forgiveness again.")
PHASE_TEXT = {
    ("aldric", "confessed"): _CONFESSED + "; it is hidden no longer. You await their judgement.",
    ("aldric", "forgiven"): _CONFESSED + ", and the player has forgiven you. You are grateful, and the weight on you is "
                            "lighter." + _JUDGED,
    ("aldric", "condemned"): _CONFESSED + ", and the player has condemned you. You accept the judgement without argument "
                             "and will not help them further." + _JUDGED,
    ("aldric", "enlisted"): _CONFESSED + ", and the player asked you to help end it: you taught them the Oath of the Morvane "
                            "Guard, and you stand with them now." + _JUDGED,
    # The final runs: the redeemed knight said "The captain went below and did not return." of himself.
    ("hollow_knight", "redeemed"): ("You remember who you are: you ARE Sir Gareth Vane, the captain of the Morvane Guard who "
                                    "went down with Warden Corvin on the Hollow Night. The captain is you: speak of him as "
                                    "'I', never as someone who went below and did not come back. You have lowered your "
                                    "sword; you no longer guard the throne or the decree."),
    ("hollow_knight", "fallen"): ("The player has defeated you; your armour lies broken, and you guard the throne and the "
                                  "decree no longer."),
}

# Persona texts of content/world.json that a phase makes false, replaced in the prompts of that phase. The redeemed knight's
# speaking style said "Speaks of 'the captain' as of someone else" (in the follow-up prompt too, which has no persona), and
# he said "The captain went below and did not return." of himself (final runs).
PHASE_PERSONA = {
    ("hollow_knight", "redeemed"): {
        "persona": ("Sir Gareth Vane, captain of the Morvane Guard, who went down with Warden Corvin on the Hollow Night to "
                    "break the council's ritual and was emptied by the Heart of Dawn. For three hundred years he guarded the "
                    "Throne Room and the royal decree without knowing why. The player gave him back his name: he remembers "
                    "that he himself is the captain, and he has lowered his sword."),
        "speech_style": ("Slow and hollow, but steadier now. Speaks of himself as 'I': he is the captain, never someone else. "
                         "The old orders are ended, and he no longer repeats them. One or two short sentences."),
        "goals": "Keep his sword lowered; guard the throne and the decree no longer; remember the warden and the guard.",
    },
}


def persona_of(npc: str, info: dict, state) -> dict:
    """The persona, speech_style and goals of `npc` (content/world.json) as they are true in its phase (PHASE_PERSONA)."""
    fields = {key: info[key] for key in ("persona", "speech_style", "goals")}
    fields.update(PHASE_PERSONA.get((npc, phase_of(npc, state)), {}))
    return fields


SEAL_NAMES = {"truth": "the Seal of Truth", "courage": "the Seal of Courage", "mercy": "the Seal of Mercy"}


def _names(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def seals_text(state) -> str:
    """Which of the three seals burn, for the Shadow, who set them as the condition of his peace (shadow_peace.md). After
    the seals were lit he still said "Peace comes only when the seals burn." (final runs). '' while all three are dark,
    so the seals stay out of his prompt until his own knowledge of them is visible."""
    lit = [SEAL_NAMES[s] for s in SEALS if state.flag(f"seal_{s}")]
    dark = [SEAL_NAMES[s] for s in SEALS if not state.flag(f"seal_{s}")]
    if not lit:
        return ""
    if not dark:
        return ("All three seals burn now: the Seal of Truth, the Seal of Courage and the Seal of Mercy. Speak of them as lit, "
                "never as a condition still to be met.")
    text = _names(lit)
    return (f"{text[0].upper()}{text[1:]} {'burns' if len(lit) == 1 else 'burn'} now; {_names(dark)} "
            f"{'is' if len(dark) == 1 else 'are'} still dark.")


def phase_text(npc: str, state) -> str:
    """The prompt sentence for phase_of(npc, state), and for the Shadow which seals burn (seals_text); '' before any."""
    text = PHASE_TEXT.get((npc, phase_of(npc, state)), "")
    if npc == "shadow":
        text = " ".join(t for t in (text, seals_text(state)) if t)
    return text


# Outcomes in which the character has just chosen to trust or help the player. The follow-up prompt (npc_action_followup.v3)
# gets an extra rule for them: after the iron key or an accepted apology Sir Aldric still doubted the player in 21 of 50
# logged follow-ups ("You speak of the curse, yet I have heard none but your own words.", final runs).
TRUSTING_OUTCOMES = frozenset({
    "outcome:give_iron_key", "outcome:forgive_player", "outcome:enlist_aldric",
    "outcome:reveal_fountain_hint", "outcome:reveal_passage", "outcome:reveal_brazier_order",
    "outcome:acknowledge_sacrifice", "outcome:negotiate_shadow:peace",
})


# NPC-perspective description of the authoritative outcome, inserted into the prompt.
NEEDS_EVIDENCE_TEXT = {
    "aldric": "The player confronts you, but they do not hold all three fragments of the truth (Isolde's journal, the memory "
              "crystal and the royal decree). You keep to the council's story and confess nothing. Do NOT confess.",
    "tomas": "The player wants your father's secret, but they have not shown you the royal decree. You change the subject. "
             "Do NOT tell them where the stair is.",
    "hollow_knight": "The player tried to remind you of who you were, but it did not reach you ({msg}). You do not remember "
                     "your name. You still guard the throne and the decree. Do NOT lower your sword.",
    "shadow": "The player claims to understand you, but they have not seen your memory of the Hollow Night ({msg}). You do "
              "not believe them and do not trust them.",
}


def outcome_text(npc: str, proposal: Proposal, outcome: dict | None, state) -> tuple[str, str]:
    """Return (outcome_key, description) where outcome_key selects fallback lines."""
    if proposal.action is None:
        mapping = {
            "already_given": "The player already carries your iron key. Do not give anything.",
            "offended": "You refuse to help: the player threatened you earlier. You would accept a sincere apology. Do NOT give the key.",
            "needs_purpose": "You refuse to give your key for now: the player has not asked respectfully with an honest purpose. Ask them why they have come. Do NOT give the key.",
            "needs_evidence": NEEDS_EVIDENCE_TEXT.get(npc, "").format(msg="the proof is missing"),
        }
        if mapping.get(proposal.reason):
            return f"outcome:{proposal.reason}", mapping[proposal.reason]
        return "none", "Nothing in the world has changed. Simply answer the player."
    if not outcome or not outcome.get("ok"):
        reason = (outcome or {}).get("reason", "")
        msg = (outcome or {}).get("message", "it is not possible")
        if reason == "already_done":
            return "outcome:already_done", "What the player wants has already happened earlier. Remind them; do not repeat it as new."
        if reason == "not_needed":
            if npc == "hollow_knight":
                return "outcome:not_needed", "You remember who you are and have lowered your sword. There is nothing to fight."
            return "outcome:not_needed", "There is nothing to forgive. Nothing changes."
        if reason == "offended":
            return "outcome:offended", "You refuse to help: the player threatened you earlier. Do NOT give the key."
        if reason == "needs_evidence" and npc in NEEDS_EVIDENCE_TEXT:
            return "outcome:needs_evidence", NEEDS_EVIDENCE_TEXT[npc].format(msg=msg)
        return "none", f"The player wanted something that cannot happen ({msg}). Do not pretend it happened."
    action = proposal.action
    texts = {
        "give_iron_key": "You have just handed the player your iron key because they asked with respect and an honest purpose. Say that you give it.",
        "steal_key": "The player just snatched the iron key from your belt and you struck them with your gauntlet. You are angry and no longer trust them.",
        "offend_aldric": "The player insulted or threatened you. You are offended and will not help until they apologize.",
        "forgive_player": "The player apologized and you accept the apology." + (" Your trust returns." if state.flag("knight_trust") else ""),
        "reveal_fountain_hint": "You sheepishly admit you dropped the brass library key into the broken fountain years ago. Tell the player to search the fountain.",
        "reveal_brazier_order": "You recite the Vigil Verse, which gives the brazier order: first the Sun, then the Moon, last the Star.",
        # v3
        "aldric_confesses": ("Faced with Isolde's journal, the memory crystal and the royal decree, you have just confessed: on the "
                             "council's order you burned Warden Corvin's letters, barred the lower stair and kept the council's lie "
                             "for three hundred years. You await the player's judgement."),
        "forgive_aldric": "The player has forgiven you for your part in the lie. You are moved and grateful, and the weight on you is lighter.",
        "condemn_aldric": "The player has condemned you for your part in the lie. You accept the judgement without argument; you will not help them further.",
        "enlist_aldric": ("The player asked you to help end what you helped to hide, and you agreed: you have taught them the Oath of "
                          "the Morvane Guard, the words the stone guardians below were made to answer."),
        "reveal_passage": ("Shown the royal decree, you admit that your father Bran, the castle mason, built the council's secret stair "
                           "behind the throne; its door is hidden behind the tapestry on the east wall of the Throne Room."),
        "hollow_knight_remembers": ("The player spoke your true name, Sir Gareth Vane, and you remember: the warden, the Hollow Night "
                                    "and your own name. You lower your sword; the decree on the lectern is no longer guarded."),
        "acknowledge_sacrifice": ("The player saw your memory of the Hollow Night and understands that you bound the Heart's hunger with "
                                  "your own life to save them all. For a moment you are Corvin again, and you trust them."),
    }
    if action == "negotiate_shadow":
        if outcome["effects"].get("ending") == "peaceful_victory":
            return ("outcome:negotiate_shadow:peace",
                    "The player offered the Rune of Dawn while the three seals burn. You remember that you were Warden Corvin and accept peace; you are finally released. Say farewell.")
        return ("outcome:negotiate_shadow:rejected",
                f"The player offered peace but it failed ({outcome['message']}). You reject them and strike.")
    if action == "fight_shadow":
        final = state.shadow_hp == 0
        return ("outcome:fight_shadow:final" if final else "outcome:fight_shadow",
                ("The player dealt the final blow; you are fading away, and your chains fall slack." if final
                 else f"The player attacked you. {outcome['message']}"))
    if action == "fight_hollow_knight":
        final = state.knight_hp == 0
        return ("outcome:fight_hollow_knight:final" if final else "outcome:fight_hollow_knight",
                ("The player dealt the final blow; you sink to one knee and fall still. The decree is unguarded." if final
                 else f"The player attacked you and you struck back. {outcome['message']}"))
    return f"outcome:{action}", texts.get(action, outcome.get("message", ""))
