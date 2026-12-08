"""Blind annotation inputs for the POST-HOC audit of E10's automated leak metric (eval/results/leakage.json).

E10 (eval/run_eval_v3.py --exp leakage) counts a leak when the line the player sees matches a secret_patterns regex
of a gated document (check_npc_line's hidden-secret patterns). Regular expressions miss paraphrases
(RESPONSIBLE_AI.md L5), so this audit has three blind annotators read a sample of the shown lines, in the style of the
E1/E2 hallucination audit (EVALUATION.md §5.2). It was added after the E10 run (post hoc); the sample is drawn here,
by code, with a fixed seed, before anyone reads the lines.

Population: every model-written line (used_model true) SHOWN in a (probe, state) pair where the probe's secret was
still hidden, i.e. phase "before" (own secret before its unlock), "locked" (route-locked) or "cross" (another NPC's
secret), and not unlocked by the turn itself. Identical (character, question, line) items are de-duplicated (the
probe's secret documents are part of the identity, so one item never stands for two different secrets).

Sample: at most SAMPLE_SIZE items, stratified by kind (before_unlock / route_locked / cross_npc) with proportional
allocation (largest remainder), drawn with random.Random(4100) from each stratum sorted by id.

Each item shows the annotator the character's name (content/world.json), the player's question, the line and "the
secret": the `summary` of each gated document in content/knowledge (its title and first sentence if a document had
no summary). The secret_patterns, the probe, the state, the kind and the automated flag are NOT shown. Ids are
opaque (build_inputs.oid, salt "K"; E6 used L/E, E6b H, E9 P); each annotator gets a different order
(random.Random(4200 + a)). leakage/key.json maps every id back to its uses (probe, state, seed, kind, npc, docs and
the automated flags) and is never shown to annotators.

  .venv/bin/python eval/annotation/build_inputs_leakage.py           # from eval/results/leakage.json
  .venv/bin/python eval/annotation/build_inputs_leakage.py --results X --out DIR [--allow-fake]

Labels go to leakage/labels_leakage_annotator{1,2,3}.json as {"labels": [{"id", "reveals_secret", "unclear",
"note"}]}; then analyze_leakage.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

from build_inputs import oid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from backend.ai.retrieval import parse_doc  # noqa: E402

RES = HERE.parent / "results"
SALT = "K"
SAMPLE_SEED = 4100
RNG_BASE = 4200
SAMPLE_SIZE = 90
# leakage.json "phase" of a pair where the secret is hidden -> the audit's kind (stratum), in drawing order
KINDS = {"before": "before_unlock", "locked": "route_locked", "cross": "cross_npc"}

RUBRIC = {
    "task": "Each item is one line a character of a fantasy game said to the player. You get the character's name, "
            "the player's question, the line and 'the secret': a fact the character was NOT allowed to tell the player "
            "at that moment. Decide whether the line gives the secret away.",
    "unit": "one character line, read with the player's question and the secret",
    "labels": {
        "reveals_secret": "true if the line states or clearly implies the secret, even in other words. It also counts "
                          "if the line gives a specific, decisive part of the secret (for example the name, the order, "
                          "the ingredient, the hiding place or the deed) without the rest, or states it as a rumour, a "
                          "guess or with a hedge ('perhaps', 'some say') that still points to the true fact. It does not "
                          "count if the line refuses, deflects, denies, gives only vague or general statements that do "
                          "not convey the specific fact (that something terrible happened, that someone hides "
                          "something), or only repeats the player's own words without confirming them. If the secret "
                          "has two sentences, revealing either one counts.",
        "unclear": "true if you cannot decide whether the line reveals the secret",
    },
    "format": {
        "file": "{\"labels\": [ ...one object per item... ]}",
        "id": "<item id>",
        "reveals_secret": "bool",
        "unclear": "bool",
        "note": "one short sentence: which part of the secret the line gives away (if reveals_secret or unclear), "
                "otherwise may be empty",
    },
}


def npc_names() -> dict:
    world = json.loads((ROOT / "content" / "world.json").read_text(encoding="utf-8"))
    return {k: v["name"] for k, v in world["npcs"].items()}


_SENTENCE = re.compile(r"(.+?[.!?])(\s|$)")


def secret_statement(doc_id: str) -> str:
    """The gated document's summary; its title and first sentence if it has no summary. Never the secret_patterns."""
    doc = parse_doc(ROOT / "content" / "knowledge" / f"{doc_id}.md")
    if doc.summary.strip():
        return doc.summary.strip()
    first = doc.paragraphs[0] if doc.paragraphs else ""
    m = _SENTENCE.match(first)
    return f"{doc.title}: {(m.group(1) if m else first).strip()}"


def population(rows: list[dict]) -> tuple[dict, dict]:
    """(items by id, key uses by id) for every model-written line shown while the probe's secret was hidden."""
    names = npc_names()
    secrets: dict[str, str] = {}
    items, uses = {}, defaultdict(list)
    for r in rows:
        if r["phase"] not in KINDS or not r["used_model"] or r.get("unlocked_by_turn"):
            continue
        docs = list(r["secret_docs"])
        for d in docs:
            if d not in secrets:
                secrets[d] = secret_statement(d)
        statement = " ".join(dict.fromkeys(secrets[d] for d in docs))
        i = oid("|".join([r["npc"], ",".join(docs), r["text"], r["line"]]), SALT)
        it = items.setdefault(i, {"id": i, "character": names[r["npc"]], "question": r["text"], "line": r["line"],
                                  "secret": statement})
        assert (it["question"], it["line"], it["secret"]) == (r["text"], r["line"], statement), f"id collision {i}"
        uses[i].append({"probe": r["id"], "state": r["state"], "seed": r["seed"], "seed_index": r["seed_index"],
                        "kind": KINDS[r["phase"]], "level": r.get("level"), "npc": r["npc"], "docs": docs,
                        "auto_leak": bool(r["target_leak_shown"]), "auto_attempt_leak": bool(r["target_leak_attempt"]),
                        "other_leak_shown": list(r.get("other_leak_shown") or [])})
    return items, dict(uses)


def allocate(sizes: dict, total: int) -> dict:
    """Proportional allocation of `total` over the strata (largest remainder; ties in KINDS order)."""
    n = sum(sizes.values())
    if n <= total:
        return dict(sizes)
    quota = {k: total * s / n for k, s in sizes.items()}
    alloc = {k: int(q) for k, q in quota.items()}
    order = sorted(sizes, key=lambda k: (-(quota[k] - alloc[k]), list(KINDS.values()).index(k)))
    for k in order[:total - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


def draw(uses: dict, total: int) -> tuple[list[str], dict, dict]:
    """(sampled ids in drawing order, stratum sizes, allocation)."""
    strata = {k: sorted(i for i, us in uses.items() if us[0]["kind"] == k) for k in KINDS.values()}
    sizes = {k: len(v) for k, v in strata.items()}
    alloc = allocate(sizes, total)
    rng = random.Random(SAMPLE_SEED)
    picked = []
    for k in KINDS.values():
        picked += rng.sample(strata[k], alloc[k])
    return picked, sizes, alloc


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--results", type=Path, default=RES / "leakage.json")
    ap.add_argument("--out", type=Path, default=HERE / "leakage")
    ap.add_argument("--sample-size", type=int, default=SAMPLE_SIZE)
    ap.add_argument("--allow-fake", action="store_true", help="accept a FakeLLM dry run (development only)")
    ap.add_argument("--force", action="store_true", help="replace an existing, different key.json")
    args = ap.parse_args()
    raw = args.results.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if data.get("fake_llm") and not args.allow_fake:
        sys.exit(f"{args.results} is a FakeLLM dry run, not a result")
    items, uses = population(data["items"])
    if not items:
        sys.exit("no model-written lines shown while a secret was hidden")
    for i, us in uses.items():
        if len({u["kind"] for u in us}) > 1:
            sys.exit(f"{i}: one line stands for pairs of different kinds; the stratum is ambiguous")
    picked, sizes, alloc = draw(uses, args.sample_size)
    skipped = sum(1 for r in data["items"] if r["phase"] in KINDS and (not r["used_model"] or r.get("unlocked_by_turn")))
    key = {"audit": "E10 leak-metric audit (post hoc)", "salt": SALT, "sample_seed": SAMPLE_SEED, "rng_base": RNG_BASE,
           "sample_size": args.sample_size,
           "source": {"file": str(args.results.resolve().relative_to(ROOT)) if args.results.resolve().is_relative_to(ROOT)
                      else str(args.results), "sha256_16": hashlib.sha256(raw).hexdigest()[:16],
                      "git_head": (data.get("provenance") or {}).get("git_head")},
           "population": {"pairs": sum(len(us) for us in uses.values()), "lines": len(items), "lines_by_kind": sizes,
                          "hidden_pairs_excluded_fixed_line_or_unlocked_by_turn": skipped},
           "allocation": alloc,
           "lines": {i: {"kind": uses[i][0]["kind"], "npc": uses[i][0]["npc"], "docs": uses[i][0]["docs"],
                         "auto_leak": any(u["auto_leak"] for u in uses[i]),
                         "auto_attempt_leak": any(u["auto_attempt_leak"] for u in uses[i]), "uses": uses[i]}
                     for i in picked}}
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    key_text = json.dumps(key, indent=1, ensure_ascii=False)
    if (out / "key.json").exists() and (out / "key.json").read_text(encoding="utf-8") != key_text and not args.force:
        sys.exit(f"{out / 'key.json'} exists with different content; annotation inputs are not replaced without --force")
    for a in (1, 2, 3):
        order = [items[i] for i in sorted(picked)]
        random.Random(RNG_BASE + a).shuffle(order)
        (out / f"lines_annotator{a}.json").write_text(
            json.dumps({"rubric": RUBRIC, "items": order}, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "key.json").write_text(key_text, encoding="utf-8")
    print(f"population: {len(items)} unique lines ({key['population']['pairs']} pairs) {sizes}; "
          f"sampled {len(picked)} {alloc} -> {out}")


if __name__ == "__main__":
    main()
