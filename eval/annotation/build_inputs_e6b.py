"""Blind annotation inputs for E6b (EVALUATION.md §6.7): grounded epilogue v2 vs. v3 on the held-out histories.

Same rubric and lore sheet as E6 (build_inputs.py). Items are de-duplicated by text, given opaque ids and written in a
different shuffled order for each of three annotators, in two parts each. key.json maps ids back to (history, seed,
version) and is never shown to annotators.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from build_inputs import LORE, oid

HERE = Path(__file__).resolve().parent
OUT = HERE / "e6b"
RES = HERE.parent / "results"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    key, eps = {"epilogues": {}}, {}
    for r in json.loads((RES / "epilogue_heldout.json").read_text())["items"]:
        i = oid(r["history"] + "|" + r["text"], "H")
        eps.setdefault(i, {"id": i, "ending": r["ending"], "game_record": r["events"], "epilogue": r["text"]})
        key["epilogues"].setdefault(i, []).append({"history": r["history"], "seed": r["seed"], "mode": r["mode"]})
    for a in (1, 2, 3):
        rng = random.Random(2000 + a)
        eo = list(eps.values())
        rng.shuffle(eo)
        half = len(eo) // 2
        for part, chunk in ((1, eo[:half]), (2, eo[half:])):
            (OUT / f"epilogues_annotator{a}_part{part}.json").write_text(
                json.dumps({"lore": LORE, "items": chunk}, indent=1, ensure_ascii=False))
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(eps)} unique epilogues")


if __name__ == "__main__":
    main()
