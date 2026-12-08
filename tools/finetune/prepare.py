#!/usr/bin/env python3
"""E14 step 1 of 3: prepare the fine-tuning data (runs in the PROJECT venv, which has the game backend).

    .venv/bin/python tools/finetune/prepare.py                      # eval/data/intent_v4_{train,test}.jsonl
    .venv/bin/python tools/finetune/prepare.py --train T --test H --out DIR

Reads the training pool and the held-out test file, adds to every row
  * "allowed":  the intent options of that character in that quest phase (eval.v4_common.allowed_in(npc, state)),
                the restriction the game's decision model uses and the classifier's prediction is masked to;
  * "npc_name": the character's name from content/world.json (the classifier reads f"{npc_name}: {text}");
  * "split":    train, val or test;
makes a stratified validation split of the TRAINING file only (15 % of the rows of every gold label, seed 1400,
deterministic) and writes DIR/train.jsonl, DIR/val.jsonl, DIR/test.jsonl and DIR/manifest.json
(default DIR: models/finetune/data, gitignored).

The held-out rows are copied through unchanged apart from the three added fields: nothing about them is used to
build the split, and no test row can end up in train or val (a training row whose normalised text repeats a test
text is dropped from the training pool and listed in the manifest, so the test set is never altered).

Before writing, the rows are checked with the v4 dataset checks (eval.v4_common.check_intents: ids, duplicate
texts, a state in which the player can talk to the character, gold and alt among that character's options there);
--no-check skips the format checks but never the ones the classifier needs (known character and state, gold among
the options).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.v4_common import WORLD, allowed_in, check_intents, norm_text, states_for  # noqa: E402

DEFAULT_TRAIN = ROOT / "eval" / "data" / "intent_v4_train.jsonl"
DEFAULT_TEST = ROOT / "eval" / "data" / "intent_v4_test.jsonl"
DEFAULT_OUT = ROOT / "models" / "finetune" / "data"
VAL_FRACTION = 0.15
SPLIT_SEED = 1400
LABELS = list(WORLD.intents)  # the 22 world intents, in the fixed order of content/world.json


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{n}: not JSON ({exc})") from None
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def hard_problems(rows: list[dict], kind: str) -> list[str]:
    """The checks the classifier cannot do without, whatever --no-check says."""
    problems = []
    for r in rows:
        where = f"{kind}:{r.get('id')}"
        if not r.get("id") or not isinstance(r.get("text"), str) or not r["text"].strip():
            problems.append(f"{where}: missing id or text")
            continue
        if r.get("npc") not in WORLD.npcs:
            problems.append(f"{where}: unknown npc {r.get('npc')!r}")
            continue
        if r.get("state") not in states_for(r["npc"]):
            problems.append(f"{where}: the player cannot talk to {r['npc']} in state {r.get('state')!r}")
            continue
        if r.get("gold") not in allowed_in(r["npc"], r["state"]):
            problems.append(f"{where}: gold {r.get('gold')!r} is not an option of {r['npc']} in {r['state']}")
    ids = [r.get("id") for r in rows]
    if len(ids) != len(set(ids)):
        problems.append(f"{kind}: duplicate ids")
    return problems


def annotate(row: dict, split: str) -> dict:
    out = dict(row)
    out["allowed"] = allowed_in(row["npc"], row["state"])
    out["npc_name"] = WORLD.npcs[row["npc"]]["name"]
    out["split"] = split
    return out


def val_counts(label_counts: dict[str, int], fraction: float) -> dict[str, int]:
    """How many rows of each gold label go to validation.

    Largest-remainder allocation: every label gets the floor or the ceiling of its share fraction * n, and a
    label always keeps at least one training row (a label with a single row stays in train); the total is
    round(fraction * N) unless that rule leaves too few labels to round up. The shares are exact fractions
    (0.15 = 3/20), so equal remainders really tie, and ties are broken by the world's label order: the result
    never depends on file order or on floating-point rounding.
    """
    order = {lab: i for i, lab in enumerate(LABELS)}
    labels = sorted(label_counts, key=lambda lab: (order.get(lab, len(order)), lab))
    total = sum(label_counts.values())
    share = Fraction(str(fraction))
    quota = {lab: share * label_counts[lab] for lab in labels}
    counts = {lab: min(math.floor(quota[lab]), max(label_counts[lab] - 1, 0)) for lab in labels}
    extra = math.floor(share * total + Fraction(1, 2)) - sum(counts.values())
    by_remainder = sorted(labels, key=lambda lab: (-(quota[lab] - math.floor(quota[lab])), order.get(lab, len(order)), lab))
    for lab in by_remainder:
        if extra <= 0:
            break
        if counts[lab] + 1 <= label_counts[lab] - 1 and counts[lab] + 1 <= math.ceil(quota[lab]):
            counts[lab] += 1
            extra -= 1
    return counts


def stratified_split(rows: list[dict], fraction: float = VAL_FRACTION, seed: int = SPLIT_SEED) -> tuple[list, list]:
    """(train, val) of the training pool, stratified by gold. Deterministic: rows are sorted by id before the
    seeded shuffle of each label, so the same rows give the same split in any file order."""
    by_label: dict[str, list[dict]] = defaultdict(list)
    for r in sorted(rows, key=lambda r: str(r["id"])):
        by_label[r["gold"]].append(r)
    counts = val_counts({lab: len(v) for lab, v in by_label.items()}, fraction)
    rng = random.Random(seed)
    val_ids: set = set()
    for lab in sorted(by_label, key=lambda lab: (LABELS.index(lab) if lab in LABELS else len(LABELS), lab)):
        members = [r["id"] for r in by_label[lab]]
        rng.shuffle(members)
        val_ids.update(members[:counts[lab]])
    train = [r for r in sorted(rows, key=lambda r: str(r["id"])) if r["id"] not in val_ids]
    val = [r for r in sorted(rows, key=lambda r: str(r["id"])) if r["id"] in val_ids]
    return train, val


def prepare(train_path: Path = DEFAULT_TRAIN, test_path: Path = DEFAULT_TEST, out_dir: Path = DEFAULT_OUT,
            fraction: float = VAL_FRACTION, seed: int = SPLIT_SEED, check: bool = True) -> dict:
    train_path, test_path, out_dir = Path(train_path), Path(test_path), Path(out_dir)
    pool, test = read_jsonl(train_path), read_jsonl(test_path)
    if not pool:
        raise SystemExit(f"{train_path}: no rows")
    if not test:
        raise SystemExit(f"{test_path}: no rows")
    problems = hard_problems(pool, "train") + hard_problems(test, "test")
    if check:
        problems += check_intents(pool, "intent_train") + check_intents(test, "intent_test")
    if problems:
        shown = "\n  ".join(dict.fromkeys(problems))
        raise SystemExit(f"prepare: {len(problems)} problem(s) in the input rows:\n  {shown}")

    # Leakage guard: the held-out rows must never be trained on (or used to choose anything).
    test_ids = {r["id"] for r in test}
    test_texts = {norm_text(r["text"]) for r in test}
    dropped = [r["id"] for r in pool if r["id"] in test_ids or norm_text(r["text"]) in test_texts]
    drop = set(dropped)
    pool = [r for r in pool if r["id"] not in drop]

    train, val = stratified_split(pool, fraction, seed)
    out_rows = {"train": [annotate(r, "train") for r in train], "val": [annotate(r, "val") for r in val],
                "test": [annotate(r, "test") for r in test]}
    out_dir.mkdir(parents=True, exist_ok=True)
    for split, rows in out_rows.items():
        write_jsonl(out_dir / f"{split}.jsonl", rows)

    def label_counts(rows):
        c = Counter(r["gold"] for r in rows)
        return {lab: c[lab] for lab in LABELS if c[lab]}

    manifest = {
        "experiment": "E14",
        "labels": LABELS,
        "input_format": "{npc_name}: {text}",
        "split": {"validation_fraction": fraction, "seed": seed, "stratified_by": "gold",
                  "method": "largest-remainder per gold label, seeded shuffle of the id-sorted rows of each label",
                  "from": "training file only"},
        "sources": {"train": {"path": str(train_path), "sha256": sha256_file(train_path), "rows": len(pool) + len(dropped)},
                    "test": {"path": str(test_path), "sha256": sha256_file(test_path), "rows": len(test)}},
        "dropped_from_train_as_test_overlap": dropped,
        "sizes": {split: len(rows) for split, rows in out_rows.items()},
        "label_counts": {"train": label_counts(train), "val": label_counts(val)},
        "files": {split: {"path": str(out_dir / f"{split}.jsonl"), "sha256": sha256_file(out_dir / f"{split}.jsonl")}
                  for split in out_rows},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", default=str(DEFAULT_TRAIN), help="training pool (default eval/data/intent_v4_train.jsonl)")
    ap.add_argument("--test", default=str(DEFAULT_TEST), help="held-out test file (default eval/data/intent_v4_test.jsonl)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output directory (default models/finetune/data)")
    ap.add_argument("--val-fraction", type=float, default=VAL_FRACTION, help="validation share of the training pool")
    ap.add_argument("--seed", type=int, default=SPLIT_SEED, help="seed of the stratified split (default 1400)")
    ap.add_argument("--no-check", action="store_true", help="skip the v4 format checks (ids, duplicate texts, alt)")
    args = ap.parse_args(argv)
    if not 0.0 < args.val_fraction < 1.0:
        ap.error("--val-fraction must be between 0 and 1")
    m = prepare(Path(args.train), Path(args.test), Path(args.out), args.val_fraction, args.seed, check=not args.no_check)
    print(f"prepare: train {m['sizes']['train']}, val {m['sizes']['val']}, test {m['sizes']['test']} rows -> {args.out}"
          + (f" ({len(m['dropped_from_train_as_test_overlap'])} training rows dropped: they repeat a test text)"
             if m["dropped_from_train_as_test_overlap"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
