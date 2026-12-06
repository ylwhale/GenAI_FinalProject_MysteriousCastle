"""Build blind annotation inputs for EVALUATION.md §6.5 (action lines) and §6.6 (epilogues).

Items are pooled across conditions, de-duplicated by text, given opaque ids and written in a
different shuffled order for each of three annotators. The mapping back to conditions is kept
in key.json and is never shown to annotators.
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "results"
LORE = ("Lore sheet (true facts of the game world): The Hollow Night happened forty years ago. Lady Isolde Morvane ruled the "
        "castle; she carved the Rune of Dawn in her last winter. Warden Corvin, the castle's mage-guardian, bound the darkness "
        "with his own life; the binding held but twisted him into the Shadow in the crypt, half remembering who he was. Lady Isolde "
        "grieved for him and swore to free him without breaking the binding; she also made the crypt seal, which only the Rune of "
        "Dawn opens. The castle has stood empty since the Hollow Night except for three loyal souls. Sir Aldric guards the gate with the iron key; Old Tomas is the "
        "groundskeeper who dropped the brass library key in the courtyard fountain; Archivist Elowen keeps the Great Library and "
        "(Isolde's apprentice) knows the Vigil Verse (Sun, then Moon, then Star). Lighting the braziers in that order opens the reliquary that holds "
        "the Rune of Dawn. Peace with the Shadow requires the Rune of Dawn and Sir Aldric's trust. Combat: the Shadow has 60 health "
        "and each strike does 20, so it unravels into smoke after three strikes.")


def oid(text: str, salt: str) -> str:
    return salt + hashlib.sha1(text.encode()).hexdigest()[:8]


def main() -> None:
    key = {"lines": {}, "epilogues": {}}
    lines = {}
    cons = json.loads((RES / "consistency.json").read_text())["items"]
    acts = json.loads((RES / "action_lines.json").read_text())["items"]
    for src, arms in ((cons, ("check_off", "check_on")), (acts, ("v2_check", "action_sentence"))):
        for r in src:
            for arm in arms:
                line = r[arm]["line"]
                i = oid(r["npc"] + "|" + r["outcome_desc"] + "|" + line, "L")
                lines.setdefault(i, {"id": i, "character": r["npc"], "player_said": r["text"],
                                     "what_just_happened": r["outcome_desc"], "line": line})
                key["lines"].setdefault(i, []).append({"source": "consistency" if src is cons else "action_lines",
                                                       "arm": arm, "item": f"{r['id']}|{r['seed']}",
                                                       "acted": bool(r[arm].get("action"))})
    eps = {}
    for r in json.loads((RES / "epilogue.json").read_text())["items"]:
        i = oid(r["history"] + "|" + r["text"], "E")
        eps.setdefault(i, {"id": i, "ending": r["ending"], "game_record": r["events"], "epilogue": r["text"]})
        key["epilogues"].setdefault(i, []).append({"history": r["history"], "seed": r["seed"], "mode": r["mode"]})
    for a in (1, 2, 3):
        rng = random.Random(1000 + a)
        lo = list(lines.values()); rng.shuffle(lo)
        eo = list(eps.values()); rng.shuffle(eo)
        half = len(eo) // 2
        (HERE / f"lines_annotator{a}.json").write_text(json.dumps(lo, indent=1, ensure_ascii=False))
        (HERE / f"epilogues_annotator{a}_part1.json").write_text(json.dumps({"lore": LORE, "items": eo[:half]}, indent=1, ensure_ascii=False))
        (HERE / f"epilogues_annotator{a}_part2.json").write_text(json.dumps({"lore": LORE, "items": eo[half:]}, indent=1, ensure_ascii=False))
    (HERE / "key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(lines)} unique lines, {len(eps)} unique epilogues")


if __name__ == "__main__":
    main()
