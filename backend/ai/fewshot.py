"""Few-shot examples ("prompting by example": Lecture 4a pp. 43-44, Lecture 5 pp. 79-82 and 90, Lecture 8 p. 47).

The examples are version-controlled data in content/fewshot/ and are chosen per turn by fixed rules, never by a model:

  intent_examples.v1.json    player utterance -> intent, for the SemIf decision prompt (intent_criterion.v2) and the
                             generative classifier (intent_llm_classifier.v2)
  dialogue_examples.v1.json  player line -> the character's JSON reply, per character (npc_dialogue.v5)
  proposer_examples.v1.json  player line -> action or "none", for the naive LLM action proposer of E11/E13
                             (action_proposer_llm.v2; an evaluation baseline, never used in the game)

Spoilers: an example is shown only if its intent is an option of the current quest phase (an intent example for the
verdicts exists only between Sir Aldric's confession and the verdict, because allowed_intents offers them only then) and
its own gates hold (`requires` / `forbids` flags and `requires_items`, as in the knowledge base). Tests replay the three
routes and every named evaluation state, and check that no example that can be shown contains a secret the character
may not reveal at that point, or names an evidence item the player does not hold (tests/test_fewshot.py). The examples are not the evaluation inputs: they were written apart from eval/data/ and
the held-out sets were never shown to their writer.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from backend.paths import content_dir

from .validation import escape_untrusted

FILES = {"intent": "intent_examples.v1.json", "dialogue": "dialogue_examples.v1.json",
         "proposer": "proposer_examples.v1.json"}
MAX_INTENT_EXAMPLES = 10   # about 20 tokens each: the SemIf prompt grows by about a quarter
MAX_DIALOGUE_EXAMPLES = 3
MAX_PROPOSER_EXAMPLES = 6


@lru_cache(maxsize=8)
def load_examples(kind: str, directory: str | None = None) -> tuple[dict, ...]:
    path = Path(directory or content_dir() / "fewshot") / FILES[kind]
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(data["examples"])


def gates_hold(example: dict, state) -> bool:
    """Without a state nothing can be checked, so only ungated examples are shown."""
    if state is None:
        return not (example.get("requires") or example.get("forbids") or example.get("requires_items"))
    return (all(state.flag(f) for f in example.get("requires", []))
            and not any(state.flag(f) for f in example.get("forbids", []))
            and all(state.has(i) for i in example.get("requires_items", [])))


def _for(example: dict, npc: str) -> bool:
    who = example.get("npc", "any")
    return who == "any" or who == npc or (isinstance(who, list) and npc in who)


def intent_examples(npc: str, allowed: list[str], state, limit: int = MAX_INTENT_EXAMPLES) -> list[dict]:
    """The intent examples for this character and phase: options of this phase only, in the file's order."""
    allowed_set = set(allowed)
    picked = [ex for ex in load_examples("intent") if ex["intent"] in allowed_set and _for(ex, npc) and gates_hold(ex, state)]
    return picked[:limit]


def dialogue_examples(npc: str, state, limit: int = MAX_DIALOGUE_EXAMPLES) -> list[dict]:
    return [ex for ex in load_examples("dialogue") if _for(ex, npc) and gates_hold(ex, state)][:limit]


def proposer_examples(npc: str, state, limit: int = MAX_PROPOSER_EXAMPLES) -> list[dict]:
    return [ex for ex in load_examples("proposer") if _for(ex, npc) and gates_hold(ex, state)][:limit]


def _quote(text: str) -> str:
    return json.dumps(escape_untrusted(text), ensure_ascii=False)


def render_semif_examples(examples: list[dict], allowed: list[str], letters: str) -> str:
    """'"<utterance>" -> <letter>' lines, with the letters of this option list (decision.LETTERS order)."""
    if not examples:
        return ""
    lines = [f"- {_quote(ex['text'])} -> {letters[allowed.index(ex['intent'])]}" for ex in examples]
    return "\n\nExamples (an utterance and the letter of the option that fits it):\n" + "\n".join(lines)


def render_direct_examples(examples: list[dict]) -> str:
    if not examples:
        return ""
    lines = [f'- Player utterance: <<<{escape_untrusted(ex["text"])}>>> -> {{"intent": "{ex["intent"]}"}}' for ex in examples]
    return "\n\nExamples:\n" + "\n".join(lines)


def render_dialogue_examples(examples: list[dict]) -> str:
    if not examples:
        return "(none)"
    out = []
    for ex in examples:
        reply = json.dumps({"line": escape_untrusted(ex["reply"]["line"]), "emotion": ex["reply"]["emotion"]},
                           ensure_ascii=False)
        out.append(f"The player says: <<<{escape_untrusted(ex['player'])}>>>\nYou reply: {reply}")
    return "\n\n".join(out)


def render_proposer_examples(examples: list[dict]) -> str:
    if not examples:
        return ""
    lines = [f'- Player says: <<<{escape_untrusted(ex["text"])}>>> -> {{"action": "{ex["action"]}", "reason": '
             f'{_quote(ex["reason"])}}}' for ex in examples]
    return "\n\nExamples (other situations; check the current state before choosing):\n" + "\n".join(lines)
