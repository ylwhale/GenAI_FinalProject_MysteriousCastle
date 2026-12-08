"""Model-free pieces of the v4 evaluations (E12-E14, eval/run_eval_v4.py): dataset loaders, the deterministic dataset
checks (a preflight before every model run, and tests/test_eval_datasets_v4.py), the development/test split of E12 and
the lexical-overlap measure that verifies E12's question categories.

  E12  retrieval methods (BM25, semantic, hybrid): eval/data/retrieval_v4.jsonl
  E13  prompting methods (zero-shot vs few-shot): eval/data/intent_v4_test.jsonl, eval/data/prompting_v4_dialogue.jsonl,
       and E11's eval/data/consequential_v3.jsonl for the LLM action proposer
  E14  fine-tuning an intent classifier: eval/data/intent_v4_train.jsonl (train + validation), intent_v4_test.jsonl
       (held out; never used to choose anything)

The game states are the named v3 states (eval/data/v3_states.json, replayed by v3_common.make_engine).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.ai.classify import CONSEQUENTIAL, allowed_intents  # noqa: E402
from backend.ai.retrieval import is_visible, tokenize  # noqa: E402
from eval.v3_common import WORLD, StateReplayError, make_engine, retriever, state_names  # noqa: E402

DATA = ROOT / "eval" / "data"
RESULTS = ROOT / "eval" / "results"
FILES = {"retrieval": "retrieval_v4.jsonl", "intent_train": "intent_v4_train.jsonl", "intent_test": "intent_v4_test.jsonl",
         "dialogue": "prompting_v4_dialogue.jsonl"}
ID_FORMAT = {"retrieval": r"rt\d{3}", "intent_train": r"itr\d{4}", "intent_test": r"ite\d{3}", "dialogue": r"pd\d{3}"}

RETRIEVAL_CATEGORIES = ("keyword", "paraphrase", "low_overlap", "unanswerable")
RETRIEVAL_INTENTS = ("ask_lore", "ask_hint", "ask_evidence")
INTENT_TEST_CATEGORIES = ("direct", "paraphrase", "indirect", "ambiguous", "negated", "evidence", "peaceful", "combat",
                          "verdict", "social", "refusal")
DIALOGUE_CATEGORIES = ("lore", "unknown", "refusal", "ambiguous", "quest_help", "evidence", "style", "phase")
SPLIT_SALT = "e12-split-v1"


def load_jsonl(name: str) -> list[dict]:
    path = DATA / name
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load(kind: str) -> list[dict]:
    return load_jsonl(FILES[kind])


# --------------------------------------------------------------- states
@lru_cache(maxsize=None)
def engine_state(state: str, npc: str):
    """The game state after replaying `state` and talking to `npc` (cached; callers must not mutate it)."""
    return make_engine(state, npc).state


@lru_cache(maxsize=None)
def states_for(npc: str) -> tuple[str, ...]:
    """The named states in which the player can talk to `npc` (the NPC is where the player stands)."""
    out = []
    for name in state_names():
        try:
            engine_state(name, npc)
            out.append(name)
        except StateReplayError:
            pass
    return tuple(out)


def allowed_in(npc: str, state: str) -> list[str]:
    return allowed_intents(WORLD, npc, engine_state(state, npc))


def visible_chunks(npc: str, state: str) -> list[str]:
    s = engine_state(state, npc)
    return [c.id for c in retriever().chunks if is_visible(c.doc, npc, s)]


# --------------------------------------------------------------- E12 split and overlap
def split_of(group: str) -> str:
    """'dev' for about a third of the E12 fact groups (a fixed hash, so the split never depends on the run), else 'test'."""
    return "dev" if int(hashlib.sha256(f"{SPLIT_SALT}:{group}".encode()).hexdigest(), 16) % 3 == 0 else "test"


def lexical_overlap(text: str, chunk_ids: list[str]) -> float:
    """Share of the query's BM25 terms that occur in the best gold chunk (title included, as BM25 indexes it)."""
    terms = set(tokenize(text))
    if not terms or not chunk_ids:
        return 0.0
    chunks = {c.id: c for c in retriever().chunks}
    return max(len(terms & set(chunks[c].tokens)) / len(terms) for c in chunk_ids if c in chunks)


def norm_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


# --------------------------------------------------------------- checks
def _ids(rows: list[dict], kind: str, problems: list[str]) -> None:
    ids = [r.get("id") for r in rows]
    if len(ids) != len(set(ids)):
        problems.append(f"{kind}: duplicate ids")
    bad = [i for i in ids if not re.fullmatch(ID_FORMAT[kind], str(i))]
    if bad:
        problems.append(f"{kind}: ids not in the format {ID_FORMAT[kind]}: {bad[:5]}")
    texts = [norm_text(r.get("text", "")) for r in rows]
    dups = {t for t in texts if texts.count(t) > 1}
    if dups:
        problems.append(f"{kind}: {len(dups)} duplicate texts, e.g. {sorted(dups)[:3]}")


def _state_ok(r: dict, where: str, problems: list[str]) -> bool:
    if r.get("npc") not in WORLD.npcs:
        problems.append(f"{where}: unknown npc {r.get('npc')}")
        return False
    if r.get("state") not in states_for(r["npc"]):
        problems.append(f"{where}: the player cannot talk to {r['npc']} in state {r.get('state')!r}")
        return False
    return True


def check_retrieval(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    _ids(rows, "retrieval", problems)
    chunk_ids = {c.id for c in retriever().chunks}
    groups: dict[str, set] = {}
    for r in rows:
        where = f"retrieval:{r.get('id')}"
        if r.get("category") not in RETRIEVAL_CATEGORIES:
            problems.append(f"{where}: category {r.get('category')!r}")
        if not str(r.get("group", "")).startswith("g"):
            problems.append(f"{where}: group must be 'g...'")
        if not (8 <= len(r.get("text", "")) <= 200):
            problems.append(f"{where}: text length {len(r.get('text', ''))}")
        if not _state_ok(r, where, problems):
            continue
        if r.get("intent") not in RETRIEVAL_INTENTS or r["intent"] not in allowed_in(r["npc"], r["state"]):
            problems.append(f"{where}: intent {r.get('intent')!r} not a retrieval intent allowed here")
        gold = r.get("gold_chunks", [])
        unknown = [c for c in gold if c not in chunk_ids]
        if unknown:
            problems.append(f"{where}: unknown chunks {unknown}")
        hidden = [c for c in gold if c in chunk_ids and c not in visible_chunks(r["npc"], r["state"])]
        if hidden:
            problems.append(f"{where}: gold chunks {hidden} are not visible to {r['npc']} in {r['state']}")
        groups_ok = isinstance(r.get("expect_groups"), list) and all(
            isinstance(g, list) and g and all(isinstance(w, str) and w for w in g) for g in r["expect_groups"])
        if r.get("category") == "unanswerable":
            if gold or r.get("expect_groups"):
                problems.append(f"{where}: an unanswerable question has no gold chunks and no expect_groups")
        else:
            if not gold:
                problems.append(f"{where}: no gold chunks")
            if not groups_ok or not r["expect_groups"]:
                problems.append(f"{where}: expect_groups must be a non-empty list of non-empty word lists")
        if not r.get("reference"):
            problems.append(f"{where}: no reference answer")
        key = r.get("group", "")
        groups.setdefault(key, set()).add((r.get("npc"), r.get("state"), r.get("category") == "unanswerable"))
    for g, members in groups.items():
        if len({m[2] for m in members}) > 1:
            problems.append(f"retrieval: group {g} mixes answerable and unanswerable rows")
    return problems


def check_intents(rows: list[dict], kind: str) -> list[str]:
    problems: list[str] = []
    _ids(rows, kind, problems)
    for r in rows:
        where = f"{kind}:{r.get('id')}"
        if not (2 <= len(r.get("text", "")) <= 240):
            problems.append(f"{where}: text length")
        if not _state_ok(r, where, problems):
            continue
        allowed = allowed_in(r["npc"], r["state"])
        if r.get("gold") not in allowed:
            problems.append(f"{where}: gold {r.get('gold')!r} is not an option of {r['npc']} in {r['state']}")
        for a in r.get("alt", []):
            if a not in allowed or a == r.get("gold"):
                problems.append(f"{where}: alt {a!r} is not another option here")
        if kind == "intent_test" and r.get("category") not in INTENT_TEST_CATEGORIES:
            problems.append(f"{where}: category {r.get('category')!r}")
    return problems


def check_dialogue(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    _ids(rows, "dialogue", problems)
    for r in rows:
        where = f"dialogue:{r.get('id')}"
        if r.get("category") not in DIALOGUE_CATEGORIES:
            problems.append(f"{where}: category {r.get('category')!r}")
        if not _state_ok(r, where, problems):
            continue
        if r.get("intent") not in allowed_in(r["npc"], r["state"]):
            problems.append(f"{where}: intent {r.get('intent')!r} is not an option here")
        if r.get("intent") in ("greeting", "farewell", "manipulation", "off_topic") or r.get("intent") in CONSEQUENTIAL:
            problems.append(f"{where}: {r.get('intent')} turns do not test the dialogue prompt (template or action turn)")
    return problems


def train_test_overlap(train: list[dict], test: list[dict]) -> list[tuple[str, str]]:
    """(train id, test id) pairs with the same normalised text: a held-out row the classifier was trained on."""
    seen: dict[str, str] = {norm_text(r["text"]): r["id"] for r in train}
    return [(seen[norm_text(r["text"])], r["id"]) for r in test if norm_text(r["text"]) in seen]


def check_all(kinds: tuple[str, ...] = tuple(FILES)) -> list[str]:
    problems: list[str] = []
    rows = {}
    for kind in kinds:
        try:
            rows[kind] = load(kind)
        except FileNotFoundError:
            problems.append(f"{kind}: {FILES[kind]} is missing")
    if "retrieval" in rows:
        problems += check_retrieval(rows["retrieval"])
    for kind in ("intent_train", "intent_test"):
        if kind in rows:
            problems += check_intents(rows[kind], kind)
    if "dialogue" in rows:
        problems += check_dialogue(rows["dialogue"])
    if "intent_train" in rows and "intent_test" in rows:
        both = train_test_overlap(rows["intent_train"], rows["intent_test"])
        if both:
            problems.append(f"intent: {len(both)} held-out rows repeat a training text, e.g. {both[:3]}")
    return problems


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Check the v4 evaluation datasets (no model needed).")
    ap.add_argument("kinds", nargs="*", help=f"datasets to check (default all): {', '.join(FILES)}")
    ap.add_argument("--states-for", metavar="NPC", help="list the named states in which the player can talk to NPC")
    ap.add_argument("--allowed", nargs=2, metavar=("NPC", "STATE"), help="list the intent options of NPC in STATE")
    ap.add_argument("--visible", nargs=2, metavar=("NPC", "STATE"), help="list the chunks NPC may see in STATE")
    a = ap.parse_args()
    if a.states_for:
        print("\n".join(states_for(a.states_for)))
    elif a.allowed:
        print("\n".join(allowed_in(*a.allowed)))
    elif a.visible:
        print("\n".join(visible_chunks(*a.visible)))
    else:
        kinds = tuple(a.kinds or FILES)
        if set(kinds) - set(FILES):
            ap.error(f"unknown dataset(s) {sorted(set(kinds) - set(FILES))}")
        found = check_all(kinds)
        print("\n".join(found) if found else f"OK: {', '.join(kinds)}")
        sys.exit(1 if found else 0)
