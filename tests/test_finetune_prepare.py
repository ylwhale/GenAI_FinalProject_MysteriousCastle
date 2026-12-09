"""E14 (optional fine-tuning experiment, tools/finetune/): the data preparation, run in the project venv.

prepare.py must give every row the options the game would offer (eval.v4_common.allowed_in) and the character's
name, take a stratified and deterministic validation split from the TRAINING file only, and never let a held-out
row into train or val. The tiny synthetic datasets are built here in tmp_path; the real eval/data files are not read.
Also checked: the fine-tuning tools do not import the game, train.py never names the test split, evaluate.py's
metrics on a hand-worked example, and its results layout is the one eval/run_eval_v4.py's E14 comparison reads;
the base model's pinned SHA-256s are the README's, and other classifiers are compared only on the same test file.
The lora variant (LoRA adapters, plain torch): its output equals the base model's before training, only the adapters
and the head are trained and given to the optimiser, the base weights stay bit-identical through training, the best
validation epoch (not the last) is what gets saved, a saved checkpoint rebuilds to the same logits and refuses another
base, and evaluate.py handles it; these torch checks run on a tiny random BERT in the fine-tuning venv (skipped when
there is none), and the parameter counts also on bge-small's shapes on the meta device (no weights). Also the variant
order, the lora grid and the README.
"""
import ast
import importlib.util
import json
import math
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from backend.ai.classify import CONSEQUENTIAL
from eval.v4_common import WORLD, allowed_in, check_intents, norm_text, states_for

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "finetune"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"finetune_{name}", TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


prepare_mod = _load("prepare")

# gold label -> how many training rows (uneven on purpose, including labels too small to give a validation row)
TRAIN_SIZES = {"greeting": 20, "ask_lore": 13, "threaten": 7, "farewell": 3, "small_talk": 2, "steal": 1,
               "present_evidence": 6, "offer_peace": 5}
TEST_LABELS = ["greeting", "ask_lore", "threaten", "request_item", "offer_peace", "attack", "present_evidence",
               "steal", "farewell", "manipulation"]
CATEGORIES = ["direct", "paraphrase", "indirect", "ambiguous", "negated", "evidence", "peaceful", "combat", "social",
              "refusal"]


def _places(label):
    """Every (npc, state) in which `label` is an option, in a fixed order."""
    return [(npc, st) for npc in WORLD.npcs for st in states_for(npc) if label in allowed_in(npc, st)]


def _rows(sizes, prefix, width, test=False):
    rows, k = [], 0
    for label, n in sizes:
        places = _places(label)
        for j in range(n):
            k += 1
            npc, st = places[(7 * j + k) % len(places)]
            row = {"id": f"{prefix}{k:0{width}d}", "npc": npc, "state": st,
                   "text": f"{'Test' if test else 'Train'} utterance {k} meaning {label.replace('_', ' ')}.", "gold": label}
            if test:
                row["alt"] = []
                row["category"] = CATEGORIES[k % len(CATEGORIES)]
            rows.append(row)
    return rows


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def synthetic(tmp_path):
    train = _rows(list(TRAIN_SIZES.items()), "itr", 4)
    test = _rows([(lab, 1) for lab in TEST_LABELS], "ite", 3, test=True)
    assert not check_intents(train, "intent_train") and not check_intents(test, "intent_test")
    return {"train": train, "test": test, "train_path": _write(tmp_path / "train_in.jsonl", train),
            "test_path": _write(tmp_path / "test_in.jsonl", test), "tmp": tmp_path}


def _run(syn, out_name="out", **kw):
    out = syn["tmp"] / out_name
    manifest = prepare_mod.prepare(kw.pop("train_path", syn["train_path"]), kw.pop("test_path", syn["test_path"]), out, **kw)
    return manifest, {s: _read(out / f"{s}.jsonl") for s in ("train", "val", "test")}, out


def test_rows_get_the_options_of_that_phase_and_the_character_name(synthetic):
    _, out, _ = _run(synthetic)
    for split, rows in out.items():
        assert rows
        for r in rows:
            assert r["allowed"] == allowed_in(r["npc"], r["state"]), r["id"]
            assert r["gold"] in r["allowed"]
            assert r["npc_name"] == WORLD.npcs[r["npc"]]["name"]
            assert r["split"] == split
    # the restriction really differs between phases (the verdict and combat options come and go)
    assert len({tuple(r["allowed"]) for rows in out.values() for r in rows}) > 1
    assert prepare_mod.LABELS == list(WORLD.intents) and len(prepare_mod.LABELS) == 22


def test_validation_split_is_stratified_and_comes_only_from_train(synthetic):
    manifest, out, _ = _run(synthetic)
    train_ids = {r["id"] for r in synthetic["train"]}
    got_train, got_val = {r["id"] for r in out["train"]}, {r["id"] for r in out["val"]}
    assert got_train | got_val == train_ids and not got_train & got_val
    total = len(synthetic["train"])
    assert len(got_val) == int(0.15 * total + 0.5)
    val_c = Counter(r["gold"] for r in out["val"])
    train_c = Counter(r["gold"] for r in out["train"])
    for label, n in TRAIN_SIZES.items():
        quota = 0.15 * n
        assert math.floor(quota) <= val_c[label] <= math.ceil(quota), (label, val_c[label], quota)
        assert train_c[label] >= 1, label  # a label never loses all its training rows
    assert val_c["greeting"] == 3 and val_c["steal"] == 0
    assert manifest["sizes"] == {"train": len(got_train), "val": len(got_val), "test": len(synthetic["test"])}
    assert manifest["split"]["seed"] == 1400 and manifest["split"]["validation_fraction"] == 0.15


def test_split_is_deterministic_and_independent_of_file_order(synthetic):
    _, first, out1 = _run(synthetic, "a")
    _, again, out2 = _run(synthetic, "b")
    shuffled = _write(synthetic["tmp"] / "train_reversed.jsonl", list(reversed(synthetic["train"])))
    _, reordered, out3 = _run(synthetic, "c", train_path=shuffled)
    for split in ("train", "val"):
        assert (out1 / f"{split}.jsonl").read_bytes() == (out2 / f"{split}.jsonl").read_bytes()
        assert (out1 / f"{split}.jsonl").read_bytes() == (out3 / f"{split}.jsonl").read_bytes()
    _, other_seed, _ = _run(synthetic, "d", seed=1401)
    assert {r["id"] for r in other_seed["val"]} != {r["id"] for r in first["val"]}
    assert len(other_seed["val"]) == len(first["val"])


def test_test_rows_are_never_in_train_or_val(synthetic):
    # a training row that repeats a held-out text (up to case and punctuation) must not be trained on
    leak = dict(synthetic["train"][0], id="itr0999", text=synthetic["test"][2]["text"].upper().rstrip("."))
    leaky = _write(synthetic["tmp"] / "train_leaky.jsonl", synthetic["train"] + [leak])
    manifest, out, _ = _run(synthetic, "leak", train_path=leaky)
    assert manifest["dropped_from_train_as_test_overlap"] == ["itr0999"]
    test_ids = {r["id"] for r in synthetic["test"]}
    test_texts = {norm_text(r["text"]) for r in synthetic["test"]}
    for split in ("train", "val"):
        assert not {r["id"] for r in out[split]} & test_ids
        assert not {norm_text(r["text"]) for r in out[split]} & test_texts
    # the held-out rows are copied through unchanged, in order, apart from the three added fields
    assert [{k: v for k, v in r.items() if k not in ("allowed", "npc_name", "split")} for r in out["test"]] == synthetic["test"]
    assert manifest["sizes"]["train"] + manifest["sizes"]["val"] == len(synthetic["train"])


def test_rows_the_classifier_cannot_use_are_refused(synthetic):
    bad = dict(synthetic["train"][0], id="itr0998", text="I strike you down!", npc="aldric", state="l1_gate_start",
               gold="attack")  # Sir Aldric is no foe: attack is not one of his options at the gate
    path = _write(synthetic["tmp"] / "train_bad.jsonl", synthetic["train"] + [bad])
    with pytest.raises(SystemExit, match="not an option"):
        _run(synthetic, "bad", train_path=path)
    with pytest.raises(SystemExit, match="not an option"):
        _run(synthetic, "bad2", train_path=path, check=False)


def test_command_line(synthetic):
    out = synthetic["tmp"] / "cli"
    proc = subprocess.run([sys.executable, str(TOOLS / "prepare.py"), "--train", str(synthetic["train_path"]),
                           "--test", str(synthetic["test_path"]), "--out", str(out)],
                          capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert proc.returncode == 0, proc.stderr
    assert {p.name for p in out.iterdir()} == {"train.jsonl", "val.jsonl", "test.jsonl", "manifest.json"}
    assert json.loads((out / "manifest.json").read_text())["labels"] == list(WORLD.intents)


def test_finetune_tools_are_separate_from_the_game():
    for name in ("train", "evaluate"):
        tree = ast.parse((TOOLS / f"{name}.py").read_text(encoding="utf-8"))
        imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not imported & {"backend", "eval"}, (name, imported)
    # nothing in the game refers to the experiment
    for path in (ROOT / "backend").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "tools.finetune" not in text and "tools/finetune" not in text, path
    evaluate = _load("evaluate")  # importable without torch: its metrics need nothing but the standard library
    assert set(evaluate.CONSEQUENTIAL) == set(CONSEQUENTIAL)


def test_evaluate_metrics_by_hand():
    evaluate = _load("evaluate")
    rows = [{"id": "a", "gold": "greeting", "alt": [], "category": "direct", "allowed": ["greeting", "attack"]},
            {"id": "b", "gold": "attack", "alt": [], "category": "combat", "allowed": ["greeting", "attack"]},
            {"id": "c", "gold": "ask_lore", "alt": ["ask_hint"], "category": "ambiguous",
             "allowed": ["ask_lore", "ask_hint", "steal"]},
            {"id": "d", "gold": "small_talk", "alt": [], "category": "direct", "allowed": ["small_talk", "steal"]}]
    m = evaluate.metrics(rows, {"a": "greeting", "b": "greeting", "c": "ask_hint", "d": "steal"})
    assert m["accuracy"] == 0.25 and m["accuracy_gold_or_alt"] == 0.5
    # F1: greeting P=1/2 R=1 -> 2/3; attack, ask_lore, small_talk 0
    assert m["macro_f1"] == pytest.approx((2 / 3) / 4)
    assert m["false_consequential"] == 1 and m["false_consequential_ids"] == ["d"]
    assert m["missed_consequential"] == 1 and m["missed_consequential_ids"] == ["b"]
    assert m["per_category"]["direct"] == {"n": 2, "accuracy": 0.5, "accuracy_gold_or_alt": 0.5}
    assert m["per_category"]["ambiguous"]["accuracy_gold_or_alt"] == 1.0
    assert evaluate.percentile([1, 2, 3, 4], 50) == 2.5 and evaluate.percentile([1, 2, 3, 4, 5], 95) == pytest.approx(4.8)


def test_train_never_names_the_test_split():
    """train.py chooses everything on validation: no string in its code (docstrings aside) names the test split."""
    tree = ast.parse((TOOLS / "train.py").read_text(encoding="utf-8"))
    docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                  if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                  and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    strings = [n.value for n in ast.walk(tree)
               if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings]
    assert "train" in strings and "val" in strings
    assert not [s for s in strings if s == "test" or "test.jsonl" in s or "intent_v4_test" in s]


E13_ROWS = [{"id": "ite001", "npc": "aldric", "state": "l1_gate_start", "category": "direct", "text": "Hello there.",
             "gold": "greeting", "alt": []},
            {"id": "ite002", "npc": "aldric", "state": "l1_gate_start", "category": "ambiguous", "text": "Where now?",
             "gold": "ask_hint", "alt": ["ask_lore"]},
            {"id": "ite003", "npc": "aldric", "state": "l1_gate_start", "category": "direct", "text": "Bye.",
             "gold": "farewell", "alt": []}]


def test_results_layout_is_the_one_the_v4_harness_reads(tmp_path, monkeypatch):
    """evaluate.py keeps the per-row predictions as test[variant]["predictions"][seed], which eval/run_eval_v4.py's
    E14 comparison reads; both score them alike."""
    evaluate = _load("evaluate")
    preds = {"1401": [{"id": "ite001", "pred": "greeting", "p": 0.9}, {"id": "ite002", "pred": "ask_lore", "p": 0.6},
                      {"id": "ite003", "pred": "greeting", "p": 0.5}],
             "1402": [{"id": "ite001", "pred": "greeting", "p": 0.9}, {"id": "ite002", "pred": "ask_hint", "p": 0.7},
                      {"id": "ite003", "pred": "farewell", "p": 0.8}]}
    section = evaluate.held_out_section(E13_ROWS, preds)
    assert section["predictions"] == preds
    assert section["per_seed"]["1401"]["accuracy"] == pytest.approx(1 / 3)
    assert section["per_seed"]["1401"]["accuracy_gold_or_alt"] == pytest.approx(2 / 3)
    assert section["mean"]["accuracy"]["mean"] == pytest.approx((1 / 3 + 1) / 2)
    assert section["mean"]["accuracy"]["values"] == [section["per_seed"][s]["accuracy"] for s in ("1401", "1402")]

    monkeypatch.syspath_prepend(str(ROOT / "eval"))
    import run_eval_v4 as h4
    e13 = {"items": [dict(r, pred={m: {"intent": "greeting", "seconds": 0.5} for m in h4.INTENT_METHODS})
                     for r in E13_ROWS],
           "summary": {m: {"accuracy": None} for m in h4.INTENT_METHODS}}
    (tmp_path / "e13_intent.json").write_text(json.dumps(e13), encoding="utf-8")
    variants = ("probe", "lora", "full")  # every variant in the results file gets its rows, lora included
    (tmp_path / "e14_finetune.json").write_text(json.dumps({"experiment": "E14", "test": {v: section for v in variants}}),
                                                encoding="utf-8")
    table = h4.e14_comparison(tmp_path)
    assert [k for k in table if k not in h4.INTENT_METHODS] == [f"{v}_seed{s}" for v in variants for s in ("1401", "1402")]
    for variant, seed in [(v, s) for v in variants for s in ("1401", "1402")]:
        got, ours = table[f"{variant}_seed{seed}"], section["per_seed"][seed]
        assert got["accuracy"]["k"] == round(ours["accuracy"] * 3)
        assert got["accuracy_gold_or_alt"]["k"] == round(ours["accuracy_gold_or_alt"] * 3)
        assert got["macro_f1"] == round(ours["macro_f1"], 3)

    # and evaluate.py reads the E13 file as it is, one method at a time
    compared = evaluate.score_compared([f"semif_few={tmp_path / 'e13_intent.json'}",
                                        f"kw={tmp_path / 'e13_intent.json'}#keyword"], E13_ROWS)
    for name in ("semif_few", "kw"):
        assert compared[name]["accuracy"] == pytest.approx(1 / 3) and compared[name]["latency"]["median_ms"] == 500.0
    with pytest.raises(SystemExit, match="METHOD"):
        evaluate.score_compared([f"{tmp_path / 'e13_intent.json'}"], E13_ROWS)


def test_validation_counts_stay_between_floor_and_ceiling():
    # a label whose share is a whole number (20 * 0.15 = 3) never gets a fourth row, even when the single-row labels
    # cannot take the rows that round(0.15 * 24) = 4 asks for
    counts = prepare_mod.val_counts({"greeting": 20, "steal": 1, "attack": 1, "threaten": 1, "farewell": 1}, 0.15)
    assert counts == {"greeting": 3, "steal": 0, "attack": 0, "threaten": 0, "farewell": 0}
    # equal remainders (23 * 0.15 = 3.45 and 3 * 0.15 = 0.45) tie exactly; the world's label order breaks the tie
    labels = prepare_mod.LABELS
    first, second = sorted(["ask_lore", "accuse"], key=labels.index)
    counts = prepare_mod.val_counts({"accuse": 3, "ask_lore": 23, "greeting": 1}, 0.15)
    assert sum(counts.values()) == 4  # round(0.15 * 27) = round(4.05)
    assert counts[first] == math.ceil(0.15 * {"accuse": 3, "ask_lore": 23}[first])
    assert counts[second] == math.floor(0.15 * {"accuse": 3, "ask_lore": 23}[second])


def test_base_model_pins_match_the_readme():
    tree = ast.parse((TOOLS / "train.py").read_text(encoding="utf-8"))
    pins = next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "BASE_SHA256" for t in n.targets))
    consts = {t.id: ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign)
              for t in n.targets if isinstance(t, ast.Name) and t.id in ("BASE_FILES", "BASE_REVISION", "BASE_LICENSE")}
    assert set(pins) == set(consts["BASE_FILES"])
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")
    for name, sha in pins.items():
        assert f"| `{name}` |" in readme and f"`{sha}`" in readme, name
    assert consts["BASE_REVISION"] in readme and consts["BASE_LICENSE"] == "MIT"


def test_compared_predictions_need_the_same_test_file(tmp_path):
    """evaluate.py --no-models adds other classifiers to a results file only on the test rows it was scored on."""
    evaluate = _load("evaluate")
    rows = [dict(r, allowed=allowed_in(r["npc"], r["state"]), npc_name=WORLD.npcs[r["npc"]]["name"]) for r in E13_ROWS]
    test_a = _write(tmp_path / "test_a.jsonl", rows)
    test_b = _write(tmp_path / "test_b.jsonl", rows[:2])
    preds = _write(tmp_path / "preds.jsonl", [{"id": r["id"], "pred": "greeting"} for r in rows])
    out = tmp_path / "e14.json"
    out.write_text(json.dumps({"experiment": "E14", "test_file": {"path": str(test_a),
                                                                  "sha256": evaluate.sha256_file(test_a)}}))
    with pytest.raises(SystemExit, match="not the test file"):
        evaluate.main(["--no-models", "--test", str(test_b), "--predictions", f"kw={preds}", "--out", str(out)])
    assert evaluate.main(["--no-models", "--test", str(test_a), "--predictions", f"kw={preds}", "--out", str(out)]) == 0
    got = json.loads(out.read_text())
    assert got["compared"]["kw"]["accuracy"] == pytest.approx(1 / 3)
    assert got["compared_test_file_sha256"] == got["test_file"]["sha256"]


# --------------------------------------------------------------- the lora variant (LoRA, Lecture 5 p. 43)
# The game venv has no torch: the checks that need it run once, as a subprocess, in the fine-tuning venv .venv-ft
# (or in this interpreter if it has torch), on a tiny randomly initialised BERT (hidden 32, 2 layers, 2 heads,
# vocabulary 100) saved with save_pretrained in a temporary folder: CPU only, one thread, offline, a few seconds.
# The bge base model is never loaded. Without such a Python the torch tests are skipped.
FT_PYTHON = ROOT / ".venv-ft" / "bin" / "python"

LORA_CHECKS = r'''
import json, shutil, sys, types
from pathlib import Path
try:
    import numpy, psutil, safetensors, torch, transformers
except ImportError as e:
    print(json.dumps({"skip": f"no fine-tuning packages here ({e})"}))
    sys.exit(0)
torch.set_num_threads(1)
torch.backends.mps.is_available = lambda: False  # CPU only, whatever the machine has
sys.path.insert(0, sys.argv[1])
import train as ft
import evaluate as ev
from safetensors.torch import load_file
from torch import nn
from transformers import BertConfig, BertModel, BertTokenizer

work, CPU, out = Path(sys.argv[2]), torch.device("cpu"), {}
labels = ft.world_labels()
H, L, N, R = 32, 2, len(labels), 4
words = ["sir", "aldric", "hello", "give", "me", "the", "key", "i", "will", "attack", "you", "steal", "what", "is",
         "this", "castle", "please", "help", "goodbye", "ring", "forgive", "him", ":", "."]
vocab = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"] + words
vocab += [f"w{i}" for i in range(100 - len(vocab))]
base = work / "base"
torch.manual_seed(0)
bert_cfg = BertConfig(vocab_size=100, hidden_size=H, num_hidden_layers=L, num_attention_heads=2, intermediate_size=64,
                      max_position_embeddings=80)
BertModel(bert_cfg, add_pooling_layer=False).save_pretrained(str(base))
BertTokenizer(vocab={w: i for i, w in enumerate(vocab)}).save_pretrained(str(base))
tok = ft.load_tokenizer(base)
base_manifest = {"repo": "tiny/random-bert", "revision": "0",
                 "files": {f: {"sha256": ft.sha256_file(base / f), "bytes": b}
                           for f, b in ft.dir_size(base)["files"].items()}}
CFG = dict(ft.GRID["lora"], lr=[1e-2], max_epochs=2, batch_size=4, r=R, alpha=8)
out.update(H=H, L=L, N=N, R=R, base_bytes=sum(f["bytes"] for f in base_manifest["files"].values()))
out["plain_encoder_params"] = sum(p.numel() for p in BertModel(bert_cfg, add_pooling_layer=False).parameters())


def rows(n, prefix):
    texts = ["hello sir", "give me the key", "i will attack you", "what is this castle", "please help me",
             "goodbye", "steal the ring", "forgive him"]
    made = []
    for k in range(n):
        allowed = labels[k % 5: k % 5 + 6]
        made.append({"id": f"{prefix}{k:03d}", "npc_name": "Sir Aldric", "text": f"{texts[k % len(texts)]} w{k}",
                     "gold": allowed[k % len(allowed)], "allowed": allowed, "alt": [], "category": "direct"})
    return made


train_rows, val_rows, test_rows = rows(16, "tr"), rows(8, "va"), rows(6, "te")
data = {"train": ft.Split(train_rows, tok, labels), "val": ft.Split(val_rows, tok, labels)}
ids, att = data["val"].input_ids[:, :20], data["val"].attention[:, :20]

# 1. LoRALinear on a plain nn.Linear: exactly the base output at init, even with its dropout active
lin = nn.Linear(16, 12)
lo = ft.LoRALinear(lin, r=R, alpha=8, dropout=0.5).train()
x = torch.randn(5, 7, 16)
with torch.no_grad():
    out["linear_equal_at_init"] = bool(torch.equal(lo(x), lin(x)))
    out["linear_base_frozen"] = [lin.weight.requires_grad, lin.bias.requires_grad]
    out["linear_lora_trainable"] = [lo.lora_A.weight.requires_grad, lo.lora_B.weight.requires_grad]
    out["linear_B_zero"] = bool(torch.count_nonzero(lo.lora_B.weight) == 0)
    out["linear_A_nonzero"] = bool(torch.count_nonzero(lo.lora_A.weight) == lo.lora_A.weight.numel())
    out["linear_shapes"] = [list(lo.lora_A.weight.shape), list(lo.lora_B.weight.shape)]
    out["linear_scaling"] = lo.scaling
    lo.lora_B.weight.normal_()
    lo.eval()  # the formula y = W x + b + (alpha / r) B A x
    want = lin(x) + (8 / R) * (x @ lo.lora_A.weight.T @ lo.lora_B.weight.T)
    out["linear_formula_max_diff"] = float((lo(x) - want).abs().max())

# 2. the whole encoder and the classifier: wrapping changes nothing before training (eval mode, bitwise)
enc = ft.load_encoder(base).eval()
with torch.inference_mode():
    before = enc(input_ids=ids, attention_mask=att).last_hidden_state.clone()
out["wrapped"] = ft.add_lora(enc, r=R, alpha=8, dropout=0.1)
with torch.inference_mode():
    out["encoder_equal_at_init"] = bool(torch.equal(before, enc(input_ids=ids, attention_mask=att).last_hidden_state))
try:
    ft.add_lora(enc, r=R, alpha=8)
    out["double_wrap_refused"] = False
except TypeError:
    out["double_wrap_refused"] = True
ft.set_seed(7)
full0 = ft.build_full(ft.load_encoder(base), N, CFG).eval()
ft.set_seed(7)
lora0 = ft.build_lora(ft.load_encoder(base), N, CFG).eval()
with torch.inference_mode():
    base_logits = full0(ids, att).clone()
    out["classifier_equal_at_init"] = bool(torch.equal(base_logits, lora0(ids, att)))

# 3. what is trained, what the optimiser holds, and the counts
trainable = {n for n, p in lora0.named_parameters() if p.requires_grad}
out["trainable"] = sorted(trainable)
out["lora_names"] = sorted(ft.lora_state(lora0))
opt = ft.adamw(lora0, 1e-3, 0.01)
in_opt = [p for g in opt.param_groups for p in g["params"]]
out["optimizer_ids_are_trainable_ids"] = sorted(map(id, in_opt)) == sorted(id(p) for p in lora0.parameters()
                                                                            if p.requires_grad)
out["optimizer_tensors"] = len(in_opt)
out["params_lora"], out["params_full"] = ft.param_counts(lora0), ft.param_counts(full0)

# 4. a few gradient steps by hand: the frozen weights get no gradient and do not move, all trained tensors do
lora0.train()
frozen0 = {n: p.detach().clone() for n, p in lora0.named_parameters() if not p.requires_grad}
trained0 = {n: p.detach().clone() for n, p in lora0.named_parameters() if p.requires_grad}
grads_ok = True
for step in range(3):
    i, a, g, m = data["train"].batch(torch.arange(4 * step, 4 * step + 4), CPU)
    ft.loss_fn(lora0(i, a), g, m, False).backward()
    grads_ok &= all((p.grad is None) != p.requires_grad for p in lora0.parameters())
    opt.step()
    opt.zero_grad(set_to_none=True)
out["steps_frozen_get_no_grad"] = bool(grads_ok)
out["steps_frozen_bit_identical"] = all(torch.equal(p, frozen0[n]) for n, p in lora0.named_parameters() if n in frozen0)
out["steps_trained_all_moved"] = all(not torch.equal(p, trained0[n]) for n, p in lora0.named_parameters()
                                     if n in trained0)

# 5. train_full's own loop with variant "lora" (and "full"), recording the optimiser it builds
recorded, seen, RealAdamW = [], {}, torch.optim.AdamW


class RecordingAdamW(RealAdamW):
    def __init__(self, groups, **kw):
        recorded.append([p for grp in groups for p in grp["params"]])
        super().__init__(groups, **kw)


torch.optim.AdamW = RecordingAdamW
mem = ft.PeakMemory()


def save_lora(model, run):
    model.eval()
    fresh = dict(ft.load_encoder(base).named_parameters())
    ft.set_seed(run["seed"])
    init = dict(ft.build_lora(ft.load_encoder(base), N, CFG).named_parameters())
    frozen_ok, moved = True, []
    for n, p in model.named_parameters():
        if p.requires_grad:
            moved.append(not torch.equal(p.detach(), init[n].detach()))
        else:
            frozen_ok &= torch.equal(p.detach(), fresh[n.removeprefix("encoder.").replace(".base.", ".")].detach())
    seen.update(frozen_bit_identical_to_base=bool(frozen_ok), trained_tensors=len(moved), all_moved=all(moved),
                optimizer_ids_are_trainable_ids=sorted(map(id, recorded[-1])) ==
                sorted(id(p) for p in model.parameters() if p.requires_grad))
    with torch.inference_mode():
        seen["logits"] = model(ids, att).clone()
    seen["pred"] = [labels[i] for i in ft.masked_argmax(seen["logits"], data["val"].mask)[0].tolist()]
    return ft.save_checkpoint(work / "ckpt_lora", "lora", model, run, labels, tok, base_manifest, False)


run = ft.train_full(1e-2, 1401, CFG, data, base, labels, CPU, False, mem, save_lora, "lora")
out["train_full_lora"] = {k: v for k, v in seen.items() if k not in ("logits", "pred")}
out["train_full_lora"].update(params=run["params"], epochs=len(run["curve"]))


def save_full(model, run):
    seen["full_optimizer_is_all"] = sorted(map(id, recorded[-1])) == sorted(id(p) for p in model.parameters())
    return ft.save_checkpoint(work / "ckpt_full", "full", model, run, labels, tok, base_manifest, False)


run = ft.train_full(1e-3, 1401, dict(ft.GRID["full"], lr=[1e-3], max_epochs=1, batch_size=8), data, base, labels,
                    CPU, False, mem, save_full)
out["train_full_full"] = {"optimizer_is_all": seen["full_optimizer_is_all"], "params": run["params"]}
torch.optim.AdamW = RealAdamW

# 5b. the epoch kept is the best one, the earliest on a tie: validation is made to score the 3 epochs 0.5, 0.9, 0.9, and
# the model handed to save must hold the trained tensors of epoch 2 (a copy taken then, not a view of the live
# parameters), which differ from those of epochs 1 and 3
real_score, snaps = ft.score_split, []


def fake_score(model, split, device, batch_size=64):
    snaps.append({n: p.detach().clone() for n, p in model.named_parameters() if p.requires_grad})
    return {"val_accuracy": [0.5, 0.9, 0.9][len(snaps) - 1], "val_loss": 0.0}


def save_best(model, run):
    kept = {n: p.detach() for n, p in model.named_parameters() if p.requires_grad}
    seen["kept_equals_epoch"] = [set(kept) == set(s) and all(torch.equal(kept[n], s[n]) for n in kept) for s in snaps]
    return {"dir": None}


ft.score_split = fake_score
out["best_epoch_restore"] = {}
for v, c, lr in (("lora", dict(CFG, max_epochs=3), 1e-2),
                 ("full", dict(ft.GRID["full"], max_epochs=3, batch_size=8), 1e-3)):
    snaps.clear()
    r = ft.train_full(lr, 1401, c, data, base, labels, CPU, False, mem, save_best, v)
    out["best_epoch_restore"][v] = {"best_epoch": r["best_epoch"], "kept_equals_epoch": seen["kept_equals_epoch"]}
ft.score_split = real_score
try:
    ft.restore_trainable(lora0, {})
    out["restore_refuses_partial"] = False
except RuntimeError:
    out["restore_refuses_partial"] = True

# 6. the checkpoint holds only the A, B matrices and the head; rebuilt, it gives the very same logits
ck = work / "ckpt_lora"
meta = json.loads((ck / "meta.json").read_text(encoding="utf-8"))
out["ckpt_files"] = sorted(p.name for p in ck.iterdir())
out["ckpt_meta"] = {k: meta[k] for k in ("variant", "needs_base_model", "lora")}
saved = load_file(str(ck / "lora.safetensors"))
out["ckpt_lora_keys"] = sorted(saved)
out["ckpt_lora_numel"] = sum(t.numel() for t in saved.values())
out["ckpt_head_keys"] = sorted(load_file(str(ck / "head.safetensors")))
pr = ft.Predictor(ck, base, "cpu")
with torch.inference_mode():
    again = pr.model(ids, att)
out["reload_logits_equal"] = bool(torch.equal(again, seen["logits"]))
out["reload_differs_from_base"] = not bool(torch.equal(again, base_logits))
out["reload_predict_equal"] = [p for p, _ in pr.predict(val_rows)] == seen["pred"]
injected = ft.Predictor(ck, device="cpu", encoder=ft.load_encoder(base), tokenizer=tok)
with torch.inference_mode():
    out["reload_injected_equal"] = bool(torch.equal(injected.model(ids, att), seen["logits"]))
try:
    ft.load_lora_state(ft.load_encoder(base), saved)
    out["load_into_unwrapped_refused"] = False
except ValueError:
    out["load_into_unwrapped_refused"] = True
with torch.inference_mode():
    plain = ft.load_encoder(base).eval()(input_ids=ids, attention_mask=att).last_hidden_state
    adapted = pr.model.encoder(input_ids=ids, attention_mask=att).last_hidden_state
    out["reload_encoder_differs_from_base"] = not bool(torch.equal(adapted, plain))
out["ckpt_B_nonzero"] = all(bool(t.abs().sum() > 0) for n, t in saved.items() if ".lora_B." in n)
other = work / "base_other"  # the same files, with a manifest.json: first the right SHA-256, then another one
shutil.copytree(base, other)
(other / "manifest.json").write_text(json.dumps({"files": {"model.safetensors": {
    "sha256": ft.sha256_file(base / "model.safetensors")}}}), encoding="utf-8")
with torch.inference_mode():
    out["reload_with_manifest_equal"] = bool(torch.equal(ft.Predictor(ck, other, "cpu").model(ids, att), seen["logits"]))
(other / "manifest.json").write_text(json.dumps({"files": {"model.safetensors": {"sha256": "0" * 64}}}), encoding="utf-8")
try:
    ft.Predictor(ck, other, "cpu")
    out["other_base_refused"] = False
except ValueError as e:
    out["other_base_refused"] = "only fits the base" in str(e)

# 7. run_variant for the three variants, then evaluate.py's per-variant section (CPU only, no MPS pass)
tiny = {"probe": dict(ft.GRID["probe"], lr=[1e-2], max_epochs=2), "lora": CFG,
        "full": dict(ft.GRID["full"], lr=[1e-3], max_epochs=1, batch_size=8)}
(work / "data").mkdir()
(work / "data" / "val.jsonl").write_text("".join(json.dumps(r) + "\n" for r in val_rows), encoding="utf-8")
log = {"labels": labels, "data": {"val": {"sha256": ev.sha256_file(work / "data" / "val.jsonl")}}, "variants": {}}
for v in ft.VARIANTS:
    log["variants"][v] = ft.run_variant(v, tiny[v], data, base, base_manifest, tok, labels, CPU, [1401, 1402],
                                        work / "checkpoints", False, mem)
mem.stop()
ft.verify_base = lambda d: base_manifest  # the tiny base has no pinned SHA-256s
args = types.SimpleNamespace(base=str(base), data=str(work / "data"), variants=list(ev.VARIANTS), warmup=2,
                             cpu_only=True)
res = ev.evaluate_models(args, test_rows, log)
out["eval_test_order"], out["eval_devices"] = list(res["test"]), res["latency_devices"]
out["eval"] = {v: {"description": r["description"], "params": r["params"], "chosen": r["chosen"],
                   "needs_base_model": r["needs_base_model"],
                   "checkpoint_bytes": r["checkpoint_bytes"]["values"], "deploy_bytes": r["deploy_bytes_incl_base"]["values"],
                   "latency_devices": sorted(r["latency"]),
                   "reloaded_vs_logged": [[x["cpu"]["val_accuracy_reloaded"], x["cpu"]["val_accuracy_logged"]]
                                          for x in r["inference_runs"].values()],
                   "files": sorted(next(iter(r["inference_runs"].values()))["checkpoint"]["files"])}
               for v, r in res["variants"].items()}

# 7b. evaluate.py refuses, before timing anything, a lora checkpoint trained on another base, and a checkpoint listed
# under another variant
lora_seed = next(iter(log["variants"]["lora"]["seeds"].values()))
bad = work / "ckpt_other_base"
shutil.copytree(lora_seed["checkpoint"]["dir"], bad)
m = json.loads((bad / "meta.json").read_text(encoding="utf-8"))
m["base_model"]["model.safetensors_sha256"] = "0" * 64
(bad / "meta.json").write_text(json.dumps(m), encoding="utf-8")
out["eval_refuses"] = {}
for name, v, d in (("other_base", "lora", bad), ("wrong_variant", "full", lora_seed["checkpoint"]["dir"])):
    bad_log = dict(log, variants={v: dict(log["variants"]["lora"],
                                          seeds={"1401": dict(lora_seed, checkpoint={"dir": str(d)})})})
    try:
        ev.evaluate_models(types.SimpleNamespace(**dict(vars(args), variants=[v])), test_rows, bad_log)
        out["eval_refuses"][name] = None
    except SystemExit as e:
        out["eval_refuses"][name] = str(e)

# 8. bge-small's shapes (12 layers, hidden 384, 22 intents) on the meta device (no weights, nothing downloaded or
# loaded): the wrapped modules and the parameter counts the README gives, from the code itself
bge = BertConfig(vocab_size=30522, hidden_size=384, num_hidden_layers=12, num_attention_heads=12, intermediate_size=1536,
                 max_position_embeddings=512, type_vocab_size=2)
with torch.device("meta"):
    bge_full = ft.build_full(BertModel(bge, add_pooling_layer=False), N, ft.GRID["full"])
    bge_lora = ft.build_lora(BertModel(bge, add_pooling_layer=False), N, ft.GRID["lora"])
out["bge_params"] = {"full": ft.param_counts(bge_full), "lora": ft.param_counts(bge_lora)}
out["bge_lora_config"] = ft.lora_config(bge_lora.encoder)
print(json.dumps(out))
'''


@pytest.fixture(scope="module")
def lora_checks(tmp_path_factory):
    if importlib.util.find_spec("torch") and importlib.util.find_spec("transformers"):
        python = sys.executable
    elif FT_PYTHON.is_file():
        python = str(FT_PYTHON)
    else:
        pytest.skip("needs torch: no fine-tuning venv .venv-ft/ and no torch in this venv")
    work = tmp_path_factory.mktemp("lora")
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HUB_DISABLE_PROGRESS_BARS="1", TOKENIZERS_PARALLELISM="false")
    proc = subprocess.run([python, "-c", LORA_CHECKS, str(TOOLS), str(work)], capture_output=True, text=True,
                          cwd=ROOT, timeout=300, env=env)
    assert proc.returncode == 0, proc.stderr[-4000:]
    got = json.loads(proc.stdout.strip().splitlines()[-1])
    if "skip" in got:
        pytest.skip(got["skip"])
    return got


def _lora_count(c):
    """A, B of every target projection: r x hidden + hidden x r, twice per layer (query and value)."""
    return c["L"] * 2 * (c["R"] * c["H"] + c["H"] * c["R"])


def test_lora_output_equals_the_base_output_at_init(lora_checks):
    c = lora_checks
    assert c["linear_equal_at_init"] and c["encoder_equal_at_init"] and c["classifier_equal_at_init"]
    assert c["linear_base_frozen"] == [False, False] and c["linear_lora_trainable"] == [True, True]
    assert c["linear_B_zero"] and c["linear_A_nonzero"]  # B = 0 (the identity at init), A random
    assert c["linear_shapes"] == [[c["R"], 16], [12, c["R"]]] and c["linear_scaling"] == 8 / c["R"]
    assert c["linear_formula_max_diff"] < 1e-5
    assert c["wrapped"] == [f"encoder.layer.{i}.attention.self.{t}" for i in range(c["L"]) for t in ("query", "value")]
    assert c["double_wrap_refused"]


def test_lora_trains_only_the_adapters_and_the_head(lora_checks):
    c = lora_checks
    assert c["trainable"] == sorted(c["lora_names"] + ["head.weight", "head.bias"])
    assert len(c["lora_names"]) == 2 * 2 * c["L"]  # A and B of query and value in every layer
    assert not [n for n in c["trainable"] if "embeddings" in n or "LayerNorm" in n or ".base." in n]
    assert c["optimizer_ids_are_trainable_ids"] and c["optimizer_tensors"] == len(c["trainable"])
    head = c["H"] * c["N"] + c["N"]
    assert c["params_lora"] == {"total": c["plain_encoder_params"] + _lora_count(c) + head,
                                "trainable": _lora_count(c) + head, "head": head,
                                "encoder": c["plain_encoder_params"], "lora": _lora_count(c)}
    assert c["params_full"] == {"total": c["plain_encoder_params"] + head, "trainable": c["plain_encoder_params"] + head,
                                "head": head, "encoder": c["plain_encoder_params"]}
    # train_full builds its optimiser from the trainable parameters only (lora), from all of them (full)
    assert c["train_full_lora"]["optimizer_ids_are_trainable_ids"] and c["train_full_full"]["optimizer_is_all"]
    assert c["train_full_lora"]["params"] == c["params_lora"] and c["train_full_full"]["params"] == c["params_full"]


def test_lora_gradient_steps_change_only_the_adapters_and_the_head(lora_checks):
    c = lora_checks
    assert c["steps_frozen_get_no_grad"] and c["steps_frozen_bit_identical"] and c["steps_trained_all_moved"]
    t = c["train_full_lora"]  # train_full's own loop, best epoch restored
    assert t["frozen_bit_identical_to_base"] and t["all_moved"] and t["epochs"] == 2
    assert t["trained_tensors"] == len(c["lora_names"]) + 2


def test_lora_checkpoint_round_trip_gives_identical_logits(lora_checks):
    c = lora_checks
    assert c["ckpt_files"] == ["head.safetensors", "lora.safetensors", "meta.json"]  # no encoder weights
    assert c["ckpt_lora_keys"] == sorted(n.removeprefix("encoder.") for n in c["lora_names"])
    assert c["ckpt_lora_numel"] == _lora_count(c) and c["ckpt_head_keys"] == ["bias", "weight"]
    assert c["ckpt_meta"]["variant"] == "lora" and c["ckpt_meta"]["needs_base_model"] is True
    lora = c["ckpt_meta"]["lora"]
    assert (lora["r"], lora["alpha"], lora["dropout"]) == (c["R"], 8, 0.1)
    assert lora["target_modules"] == ["query", "value"] and lora["wrapped_modules"] == 2 * c["L"]
    assert c["reload_logits_equal"] and c["reload_injected_equal"] and c["reload_predict_equal"]
    assert c["reload_differs_from_base"]
    # the round trip carries trained adapters, not the identity: the reloaded encoder's output is not the base's
    assert c["reload_encoder_differs_from_base"] and c["ckpt_B_nonzero"]
    assert c["load_into_unwrapped_refused"]
    # a base whose manifest names the checkpoint's model.safetensors is used; one that names another is refused
    assert c["reload_with_manifest_equal"] and c["other_base_refused"]


def test_the_best_epoch_is_kept_not_the_last(lora_checks):
    """train_full (lora and full) hands save the trained tensors of the best validation epoch, the earliest on a tie
    (here epoch 2 of 3, scored 0.5, 0.9, 0.9), copied at that epoch: not the first's, not the last's."""
    assert set(lora_checks["best_epoch_restore"]) == {"lora", "full"}
    for v, b in lora_checks["best_epoch_restore"].items():
        assert b == {"best_epoch": 2, "kept_equals_epoch": [False, True, False]}, v
    assert lora_checks["restore_refuses_partial"]


def test_lora_counts_on_bge_small_shapes(lora_checks):
    """The README's figures, from param_counts and add_lora on bge-small's shapes (meta device, no weights)."""
    c = lora_checks
    assert c["bge_params"]["lora"] == {"total": 33_368_086, "trainable": 155_926, "head": 8_470, "encoder": 33_212_160,
                                       "lora": 147_456}
    assert c["bge_params"]["full"] == {"total": 33_220_630, "trainable": 33_220_630, "head": 8_470,
                                       "encoder": 33_212_160}
    assert c["bge_lora_config"] == {"r": 8, "alpha": 16.0, "scaling": 2.0, "dropout": 0.1,
                                    "target_class": "BertSelfAttention", "target_modules": ["query", "value"],
                                    "wrapped_modules": 24}


def test_evaluate_handles_the_lora_variant(lora_checks):
    c = lora_checks
    assert c["eval_test_order"] == ["probe", "lora", "full"] and c["eval_devices"] == ["cpu"]
    ev = c["eval"]
    for v, block in ev.items():
        assert block["latency_devices"] == ["cpu"]
        assert all(reloaded == logged for reloaded, logged in block["reloaded_vs_logged"]), v
        if v in ("probe", "lora"):  # no encoder in the checkpoint: the base model is part of what is deployed
            assert block["needs_base_model"]
            assert block["deploy_bytes"] == [b + c["base_bytes"] for b in block["checkpoint_bytes"]], v
        else:
            assert not block["needs_base_model"] and block["deploy_bytes"] == block["checkpoint_bytes"]
    assert ev["lora"]["files"] == ["head.safetensors", "lora.safetensors", "meta.json"]
    assert ev["lora"]["params"] == c["params_lora"]
    assert "LoRA" in ev["lora"]["description"] and f"r={c['R']}" in ev["lora"]["description"]
    assert ev["lora"]["chosen"]["r"] == c["R"] and ev["lora"]["chosen"]["target_modules"] == ["query", "value"]
    assert max(ev["lora"]["checkpoint_bytes"]) < min(ev["full"]["checkpoint_bytes"])
    refused = c["eval_refuses"]
    assert refused["other_base"] and "only fits the base" in refused["other_base"], refused
    assert refused["wrong_variant"] and "listed as 'full'" in refused["wrong_variant"], refused


def _train_constants(*names):
    tree = ast.parse((TOOLS / "train.py").read_text(encoding="utf-8"))
    found = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                pair = isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple)  # A, B = 1, 2
                targets, values = (t.elts, n.value.elts) if pair else ([t], [n.value])
                for tt, vv in zip(targets, values):
                    if isinstance(tt, ast.Name) and tt.id in names:
                        try:
                            found[tt.id] = ast.literal_eval(vv)
                        except ValueError:
                            found[tt.id] = vv
    return found


def test_variants_order_and_the_lora_grid():
    k = _train_constants("VARIANTS", "NEEDS_BASE_MODEL", "LORA_TARGETS", "LORA_R", "LORA_ALPHA", "LORA_DROPOUT",
                         "SEEDS", "GRID")
    assert k["VARIANTS"] == ("probe", "lora", "full")  # cheapest first
    assert k["NEEDS_BASE_MODEL"] == ("probe", "lora") and k["SEEDS"] == (1401, 1402, 1403)
    assert k["LORA_TARGETS"] == ("query", "value")
    assert (k["LORA_R"], k["LORA_ALPHA"], k["LORA_DROPOUT"]) == (8, 16, 0.1)
    grid = k["GRID"]  # a dict display with names in it: read the lora entry's literal keys
    lora = next(v for kk, v in zip(grid.keys, grid.values) if ast.literal_eval(kk) == "lora")
    entry = {ast.literal_eval(kk): vv for kk, vv in zip(lora.keys, lora.values)}
    assert ast.literal_eval(entry["lr"]) == [5e-4, 1e-3]
    assert [ast.literal_eval(entry[x]) for x in ("max_epochs", "batch_size", "weight_decay", "dropout")] == [8, 16, 0.01, 0.1]
    assert [ast.unparse(entry[x]) for x in ("r", "alpha", "lora_dropout", "target_modules")] == [
        "LORA_R", "LORA_ALPHA", "LORA_DROPOUT", "list(LORA_TARGETS)"]
    evaluate = _load("evaluate")  # its own copy (it imports without torch)
    assert evaluate.VARIANTS == k["VARIANTS"] and evaluate.NEEDS_BASE_MODEL == k["NEEDS_BASE_MODEL"]
    for v in evaluate.VARIANTS:
        assert evaluate.describe(v, {})
    assert evaluate.deploy_bytes("lora", 10, 100) == 110 == evaluate.deploy_bytes("probe", 10, 100)
    assert evaluate.deploy_bytes("full", 10, 100) == 10
    # plain torch, no new dependency
    for name in ("train", "evaluate"):
        tree = ast.parse((TOOLS / f"{name}.py").read_text(encoding="utf-8"))
        imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert "peft" not in imported, name
    # bge-small (12 layers, hidden 384, 22 intents): the counts the README gives
    lora_bge, head_bge = 12 * 2 * (8 * 384 + 384 * 8), 384 * 22 + 22
    assert (lora_bge, head_bge, lora_bge + head_bge) == (147_456, 8_470, 155_926)


def test_readme_documents_lora():
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")
    for needle in ("| `lora` |", "Lecture 5, p. 43", "parameter-efficient", "LoRA",
                   "| lora | 5e-4, 1e-3 | up to 8 | 16 |", "lora.safetensors", "needs_base_model", "147,456",
                   "155,926", "`query`", "`value`", "r = 8", "alpha = 16", "--lora-lr", "--lora-epochs",
                   "## Results (E14", "not adopted"):
        assert needle in readme, needle
    assert "not been run on the real data" not in readme   # E14 ran every variant
