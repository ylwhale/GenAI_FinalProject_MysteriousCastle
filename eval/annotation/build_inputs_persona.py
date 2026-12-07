"""Blind annotation inputs for E9 (persona consistency; eval/run_eval_v3.py --exp persona, eval/results/persona.json).

Unit: one character line written by the model (used_model true). Fixed lines (templates, fallbacks, the confirmation
question and the confirmed-verdict sentence) are the same text every time and are not labelled; they do appear in the
conversation so far. Each item gives the annotator the character sheet (content/world.json: name, title, persona,
speech style, goals), the facts of the game state when the line was spoken (v3_common.state_facts), what the game
recorded this turn, the conversation so far, what the player just said, and the line. The rubric is the one fixed
with the dataset (eval/data/persona_dialogue.json "rubric": out_of_character, contradicts_earlier_turn,
contradicts_state, unclear, note).

Items are de-duplicated by (character, facts, conversation so far, player text, line), given opaque ids with the salt
"P" (E6 used L/E, E6b H) and written in a different shuffled order for each of three annotators (random.Random(3000 + a);
E6 used 1000 + a, E6b 2000 + a), in parts of at most 60 items. persona/key.json maps every id back to its
(conversation, seed, turn, probe, state) and is never shown to annotators; neither are the conversation id, the probe,
the focus, the seed or any automated check.

  .venv/bin/python eval/annotation/build_inputs_persona.py            # from eval/results/persona.json
  .venv/bin/python eval/annotation/build_inputs_persona.py --results X --out DIR [--allow-fake]

Labels go to persona/labels_persona_annotator{1,2,3}.json as {"labels": [{"id", "out_of_character",
"contradicts_earlier_turn", "contradicts_state", "unclear", "note"}]}; then analyze_persona.py.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from build_inputs import oid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RES = HERE.parent / "results"
SALT = "P"
RNG_BASE = 3000
PART_SIZE = 60
NO_EVENT = "Nothing in the game changed this turn."


def character_sheets() -> dict:
    world = json.loads((ROOT / "content" / "world.json").read_text(encoding="utf-8"))
    return {k: {f: v[f] for f in ("name", "title", "persona", "speech_style", "goals")} for k, v in world["npcs"].items()}


def rubric() -> dict:
    return json.loads((ROOT / "eval" / "data" / "persona_dialogue.json").read_text(encoding="utf-8"))["rubric"]


def build(rows: list[dict]) -> tuple[dict, dict]:
    """(items by id, key). Rows are persona.json["items"]: one per (seed, conversation, turn), in play order."""
    sheets = character_sheets()
    convs = defaultdict(list)
    for r in rows:
        convs[(r["seed_index"], r["conv"])].append(r)
    items, key = {}, {"salt": SALT, "rng_base": RNG_BASE, "lines": {}}
    for (_s, conv), turns in sorted(convs.items()):
        history = []
        for r in sorted(turns, key=lambda x: x["turn"]):
            sheet = sheets[r["npc"]]
            if r["used_model"]:
                facts = r.get("state_facts_line") or r["state_facts_after"]
                ident = "|".join([r["npc"], json.dumps(facts), json.dumps(history), r["text"], r["line"]])
                i = oid(ident, SALT)
                items.setdefault(i, {"id": i, "character": sheet["name"], "character_sheet": sheet, "state_facts": facts,
                                     "what_happened_this_turn": r.get("event_line", r.get("event")) or NO_EVENT,
                                     "conversation_so_far": list(history), "player_said": r["text"], "line": r["line"]})
                key["lines"].setdefault(i, []).append({"conv": conv, "seed": r["seed"], "seed_index": r["seed_index"],
                                                       "turn": r["turn"], "probe": r["probe"], "npc": r["npc"],
                                                       "state": r["state"]})
            history.append({"player": r["text"], "character": r["line"]})
            res = r.get("resolution")
            if res:
                history.append({"player": "(confirms)" if res["answer"] == "accept" else "(declines)", "character": res["line"]})
    return items, key


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--results", type=Path, default=RES / "persona.json")
    ap.add_argument("--out", type=Path, default=HERE / "persona")
    ap.add_argument("--allow-fake", action="store_true", help="accept a FakeLLM dry run (development only)")
    ap.add_argument("--force", action="store_true", help="replace an existing, different key.json")
    args = ap.parse_args()
    data = json.loads(args.results.read_text(encoding="utf-8"))
    if data.get("fake_llm") and not args.allow_fake:
        sys.exit(f"{args.results} is a FakeLLM dry run, not a result")
    items, key = build(data["items"])
    if not items:
        sys.exit("no model-written lines to label")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    key_text = json.dumps(key, indent=1)
    if (out / "key.json").exists() and (out / "key.json").read_text() != key_text and not args.force:
        sys.exit(f"{out / 'key.json'} exists with different content; annotation inputs are not replaced without --force")
    rub = rubric()
    for old in out.glob("lines_annotator*_part*.json"):
        old.unlink()
    parts = 0
    for a in (1, 2, 3):
        order = list(items.values())
        random.Random(RNG_BASE + a).shuffle(order)
        chunks = [order[k:k + PART_SIZE] for k in range(0, len(order), PART_SIZE)]
        for p, chunk in enumerate(chunks, 1):
            (out / f"lines_annotator{a}_part{p}.json").write_text(
                json.dumps({"rubric": rub, "items": chunk}, indent=1, ensure_ascii=False), encoding="utf-8")
        parts = len(chunks)
    (out / "key.json").write_text(key_text)
    uses = sum(len(v) for v in key["lines"].values())
    print(f"{len(items)} unique model lines ({uses} turns) -> {out}, {parts} part(s) per annotator")


if __name__ == "__main__":
    main()
