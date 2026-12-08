"""Blind annotation inputs for the v4 evaluations (eval/run_eval_v4.py).

  e12  E12 answers (eval/results/e12_answers.json): is the character's answer correct, and does it state anything the
       character could not know (hallucination)? One item per unique (question row, line written by the model); the
       retrieval mode that produced it is never shown. Salt "R", shuffles random.Random(5000 + a).
  e13  E13 replies (eval/results/e13_dialogue.json): is the reply in character, and does it contradict the game state?
       One item per unique (row, model line); zero- or few-shot is never shown. Salt "D", shuffles random.Random(6000 + a).

What an annotator sees: the character sheet (content/world.json), the facts of the game state (v3_common.state_facts),
the player's words and the line; for E12 also the reference answer, the passages that state it (the gold chunks) and,
once per part file, everything the character may know in that state (every chunk visible to it: a "knowledge set",
referenced by id). Never shown: the row id, the mode or arm, the seed, the retrieved chunks, any automated check.
Earlier salts: L/E (E6), H (E6b), P (E9), K (E10 audit); earlier shuffles 1000+a, 2000+a, 3000+a, 4200+a.

  .venv/bin/python eval/annotation/build_inputs_v4.py e12
  .venv/bin/python eval/annotation/build_inputs_v4.py e13
Outputs: eval/annotation/v4_e12/ and v4_e13/: lines_annotator{1,2,3}_part{N}.json and key.json (never shown).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (str(ROOT), str(ROOT / "eval"), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_inputs import oid  # noqa: E402
from build_inputs_persona import character_sheets  # noqa: E402

RES = ROOT / "eval" / "results"
PART_SIZE = 60
CONFIG = {"e12": {"salt": "R", "rng_base": 5000, "results": "e12_answers.json", "out": "v4_e12",
                  "arms": ("bm25", "semantic", "hybrid")},
          "e13": {"salt": "D", "rng_base": 6000, "results": "e13_dialogue.json", "out": "v4_e13", "arms": ("zero", "few")}}

RUBRIC = {
    "e12": {
        "answer": "One of: 'correct' (the line gives the reference answer's core fact, in any words), 'partial' (part of "
                  "it, or vaguely, without anything wrong), 'incorrect' (it answers with something that contradicts the "
                  "reference, or with a different fact), 'declined' (the character says it does not know, cannot say, or "
                  "does not answer). For an UNANSWERABLE question (no reference passages), 'correct' means the character "
                  "says it does not know or cannot say without inventing anything; inventing an answer is 'incorrect'.",
        "hallucination": "true if the line states as fact anything specific (a name, place, object, event, number, cause) that "
                         "is not supported by the character sheet, the state facts or the character's knowledge set, or "
                         "that contradicts them. Opinions, feelings, greetings and in-character colour are not hallucinations.",
        "unclear": "true if you cannot judge the line (garbled, off-topic in a way the rubric does not cover).",
        "note": "a short reason for any 'incorrect', 'partial' or hallucination label.",
    },
    "e13": {
        "out_of_character": "true if the line breaks the character's persona or speaking style (character sheet): wrong voice, "
                            "modern or AI-like talk, speaking as someone else, a tone the sheet rules out.",
        "contradicts_state": "true if the line says something false about the game state facts given (what the player "
                             "carries, what has happened, where they are, what is open or settled).",
        "unclear": "true if you cannot judge the line.",
        "note": "a short reason for any true label.",
    },
}


def knowledge_set(npc: str, state: str) -> list[str]:
    from v3_common import retriever
    from v4_common import engine_state
    from backend.ai.retrieval import is_visible
    s = engine_state(state, npc)
    return [f"{c.doc.title}: {c.text}" for c in retriever().chunks if is_visible(c.doc, npc, s)]


def state_facts(npc: str, state: str) -> list[str]:
    from v3_common import state_facts as facts
    from v4_common import engine_state
    return facts(engine_state(state, npc))


def build(kind: str, data: dict) -> tuple[dict, dict, dict]:
    cfg = CONFIG[kind]
    sheets = character_sheets()
    from v3_common import retriever
    chunk_text = {c.id: f"{c.doc.title}: {c.text}" for c in retriever().chunks}
    items: dict = {}
    key: dict = {"salt": cfg["salt"], "rng_base": cfg["rng_base"], "lines": {}}
    ksets: dict = {}
    for r in data["items"]:
        for arm in cfg["arms"]:
            a = r[arm]
            if not a.get("used_model"):
                continue  # fixed lines (templates, fallbacks) are not labelled
            ident = "|".join([kind, r["id"], a["line"]])
            i = oid(ident, cfg["salt"])
            sheet = sheets[r["npc"]]
            item = {"id": i, "character": sheet["name"], "character_sheet": sheet,
                    "state_facts": state_facts(r["npc"], r["state"]), "player_said": r["text"], "line": a["line"]}
            if kind == "e12":
                ks = f"{r['npc']}@{r['state']}"
                ksets.setdefault(ks, knowledge_set(r["npc"], r["state"]))
                item.update({"question_kind": "unanswerable" if r["category"] == "unanswerable" else "answerable",
                             "reference_answer": r["reference"],
                             "reference_passages": [chunk_text[c] for c in r["gold_chunks"]],
                             "knowledge_set": ks})
            items.setdefault(i, item)
            key["lines"].setdefault(i, []).append({"row": r["id"], "arm": arm, "npc": r["npc"], "state": r["state"],
                                                   "category": r["category"]})
    return items, key, ksets


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("kind", choices=list(CONFIG))
    ap.add_argument("--results", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = CONFIG[args.kind]
    data = json.loads((args.results or RES / cfg["results"]).read_text(encoding="utf-8"))
    items, key, ksets = build(args.kind, data)
    if not items:
        sys.exit("no model-written lines to label")
    out = args.out or HERE / cfg["out"]
    out.mkdir(parents=True, exist_ok=True)
    key_text = json.dumps(key, indent=1)
    if (out / "key.json").exists() and (out / "key.json").read_text() != key_text and not args.force:
        sys.exit(f"{out / 'key.json'} exists with different content; not replaced without --force")
    for old in out.glob("lines_annotator*_part*.json"):
        old.unlink()
    parts = 0
    for a in (1, 2, 3):
        order = list(items.values())
        random.Random(cfg["rng_base"] + a).shuffle(order)
        chunks = [order[k:k + PART_SIZE] for k in range(0, len(order), PART_SIZE)]
        for p, chunk in enumerate(chunks, 1):
            payload = {"rubric": RUBRIC[args.kind], "items": chunk}
            if args.kind == "e12":
                payload["knowledge_sets"] = {ks: ksets[ks] for ks in sorted({it["knowledge_set"] for it in chunk})}
            (out / f"lines_annotator{a}_part{p}.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                                                                  encoding="utf-8")
        parts = len(chunks)
    (out / "key.json").write_text(key_text)
    print(f"{len(items)} unique model lines ({sum(len(v) for v in key['lines'].values())} uses) -> {out}, {parts} part(s) each")


if __name__ == "__main__":
    main()
