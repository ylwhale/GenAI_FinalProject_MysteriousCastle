"""NPC policies: map a classified intent (plus retrieval and judgements) to a
*proposed* engine action. A proposal is only a request; Engine.apply decides.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .decision import decide
from .llm import LLMBusy, LLMUnavailable
from .prompts import load_prompt

POLITE = ("please", "kindly", "may i", "would you", "could you", "sir", "good knight", "i beg", "with respect", "humbly")
PURPOSE = ("curse", "shadow", "free", "help", "save", "end", "lift", "castle", "crypt", "quest", "rune", "isolde", "peace", "darkness")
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


def propose(npc: str, intent: str, state, retrieved_ids: set[str], llm, world, player_texts: list[str]) -> Proposal:
    f = state.flag
    if npc == "aldric":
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
        about_key = bool(retrieved_ids & {"fountain_key", "library_locked"})
        if intent in ("ask_hint", "request_item", "offer_help") or (intent == "ask_lore" and about_key):
            return Proposal("reveal_fountain_hint", reason="asked_for_help")
    elif npc == "elowen":
        about_rune = bool(retrieved_ids & {"brazier_puzzle", "rune_of_dawn"})
        if intent in ("ask_hint", "request_item", "offer_help") or (intent == "ask_lore" and about_rune):
            return Proposal("reveal_brazier_order", reason="sincere_seeker")
    elif npc == "shadow":
        if intent == "offer_peace":
            return Proposal("negotiate_shadow", reason="player_offers_peace")
        if intent == "attack":
            return Proposal("fight_shadow", reason="player_attacks")
    return Proposal(None, reason="no_action_for_intent")


# NPC-perspective description of the authoritative outcome, inserted into the prompt.
def outcome_text(npc: str, proposal: Proposal, outcome: dict | None, state) -> tuple[str, str]:
    """Return (outcome_key, description) where outcome_key selects fallback lines."""
    if proposal.action is None:
        mapping = {
            "already_given": "The player already carries your iron key. Do not give anything.",
            "offended": "You refuse to help: the player threatened you earlier. You would accept a sincere apology. Do NOT give the key.",
            "needs_purpose": "You refuse to give your key for now: the player has not asked respectfully with an honest purpose. Ask them why they have come. Do NOT give the key.",
        }
        if proposal.reason in mapping:
            return f"outcome:{proposal.reason}", mapping[proposal.reason]
        return "none", "Nothing in the world has changed. Simply answer the player."
    if not outcome or not outcome.get("ok"):
        reason = (outcome or {}).get("reason", "")
        if reason == "already_done":
            return "outcome:already_done", "What the player wants has already happened earlier. Remind them; do not repeat it as new."
        if reason == "not_needed":
            return "outcome:not_needed", "There is nothing to forgive. Nothing changes."
        if reason == "offended":
            return "outcome:offended", "You refuse to help: the player threatened you earlier. Do NOT give the key."
        msg = (outcome or {}).get("message", "it is not possible")
        return "none", f"The player wanted something that cannot happen ({msg}). Do not pretend it happened."
    action = proposal.action
    texts = {
        "give_iron_key": "You have just handed the player your iron key because they asked with respect and an honest purpose. Say that you give it.",
        "steal_key": "The player just snatched the iron key from your belt and you struck them with your gauntlet. You are angry and no longer trust them.",
        "offend_aldric": "The player insulted or threatened you. You are offended and will not help until they apologize.",
        "forgive_player": "The player apologized and you accept the apology." + (" Your trust returns." if state.flag("knight_trust") else ""),
        "reveal_fountain_hint": "You sheepishly admit you dropped the brass library key into the broken fountain years ago. Tell the player to search the fountain.",
        "reveal_brazier_order": "You recite the Vigil Verse, which gives the brazier order: first the Sun, then the Moon, last the Star.",
    }
    if action == "negotiate_shadow":
        if outcome["effects"].get("ending") == "peaceful_victory":
            return ("outcome:negotiate_shadow:peace",
                    "The player offered the Rune of Dawn and the gate-knight trusts them. You remember that you were Warden Corvin and accept peace; you are finally released. Say farewell.")
        return ("outcome:negotiate_shadow:rejected",
                f"The player offered peace but it failed ({outcome['message']}). You reject them and strike.")
    if action == "fight_shadow":
        final = state.shadow_hp == 0
        return ("outcome:fight_shadow:final" if final else "outcome:fight_shadow",
                ("The player dealt the final blow; you are fading away." if final else f"The player attacked you. {outcome['message']}"))
    return f"outcome:{action}", texts.get(action, outcome.get("message", ""))
