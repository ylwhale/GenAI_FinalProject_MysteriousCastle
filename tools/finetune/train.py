#!/usr/bin/env python3
"""E14 step 2 of 3: fine-tune BAAI/bge-small-en-v1.5 as an intent classifier (runs in the SEPARATE venv .venv-ft).

    .venv-ft/bin/python tools/finetune/train.py                 # download (once), search on val, keep the best
    .venv-ft/bin/python tools/finetune/train.py --download-only # only fetch and hash the base model

Course technique (Lecture 5, p. 43): fine-tuning a pretrained model with labelled data, in its three forms
(VARIANTS, cheapest first)
  probe  "leaving the foundation model alone and adding a new layer" (transfer learning): the encoder is frozen and
         a linear layer on its CLS embedding is trained. With the encoder frozen and in eval mode its CLS embeddings
         are fixed, so they are computed once and the layer is trained on them (the same computation, faster).
  lora   "parameter-efficient fine-tuning" (PEFT), here LoRA (Lecture 8, pp. 41-42): the encoder's own weights stay
         frozen (embeddings and LayerNorms included); every target projection W x + b becomes
             W x + b + (alpha / r) * B(A(dropout(x)))
         with A (r x d_in, kaiming-uniform as in the LoRA paper) and B (d_out x r, zeros, so the model starts out
         exactly as the base model) trained, together with the linear head. LORA_TARGETS = ("query", "value"): the
         query and value projections of every BertSelfAttention layer (12 layers x 2 = 24 wrapped nn.Linear).
         r = 8, alpha = 16, LoRA dropout 0.1: 147,456 LoRA weights + 8,470 head weights trained. Written in plain
         torch (LoRALinear, add_lora), no peft package. It is trained by the same loop as full (train_full).
  full   "full SGD on the weights": all encoder weights and the linear head are trained (AdamW, linear warmup over
         the first 10 % of the steps, then linear decay to 0; dropout 0.1; gradient clipping at 1.0).
train_full builds its model through BUILDERS[variant] (build_full, build_lora); everything else (epochs, batching,
schedule, clipping, validation after every epoch, best-epoch choice) is the same code for full and lora, and the
optimiser receives only the parameters that require gradients.

Task: the player's utterance to a character -> one of the 22 world intents (content/world.json, fixed order).
Input f"{npc_name}: {text}", at most 64 tokens. Prediction: argmax over the row's "allowed" labels only (the
options of that character in that quest phase); the others are masked. Training loss: cross-entropy over the 22
labels (--loss-mask restricts it to the allowed labels as well).

Model selection uses the VALIDATION split only (models/finetune/data/val.jsonl, made by prepare.py); this script
never opens test.jsonl, and it refuses a train.jsonl or val.jsonl that is not the file prepare.py wrote (SHA-256 in
manifest.json). The base model must have the SHA-256s pinned in BASE_SHA256. For every variant and every grid setting it trains the three seeds 1401, 1402, 1403, keeps
for each seed the epoch with the best validation accuracy (masked argmax; the earliest on a tie), and chooses the
setting with the best mean validation accuracy over the seeds (the first in grid order on a tie). The three
checkpoints of the chosen setting are kept in models/finetune/checkpoints/<variant>/seed<seed>/; evaluate.py then
scores the held-out test once. Default grid:
  full   lr {2e-5, 5e-5}, up to 8 epochs, batch 16, weight decay 0.01
  lora   lr {5e-4, 1e-3}, up to 8 epochs, batch 16, weight decay 0.01, head dropout 0.1; r 8, alpha 16, LoRA
         dropout 0.1 on query and value (the same AdamW, schedule and clipping as full)
  probe  lr {1e-3, 3e-3}, up to 60 epochs, batch 32, weight decay 0.01
Checkpoints: full keeps the whole encoder, the tokenizer and the head; probe keeps the head only; lora keeps only
lora.safetensors (the A and B matrices) and head.safetensors, with r, alpha and the target modules in meta.json;
probe and lora need the base model (needs_base_model true), and Predictor rebuilds base + LoRA wrappers + head
(refusing a base whose manifest names another model.safetensors SHA-256 than meta.json's).

The game never imports this file; it does not import backend/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import resource
import shutil
import sys
import threading
import time
from pathlib import Path

import numpy as np
import psutil
import torch
import torch.nn.functional as F
from torch import nn

ROOT = Path(__file__).resolve().parents[2]
FT = ROOT / "models" / "finetune"
DEFAULT_DATA = FT / "data"
DEFAULT_BASE = FT / "base"
DEFAULT_CKPT = FT / "checkpoints"
DEFAULT_LOG = FT / "train_log.json"
WORLD_FILE = ROOT / "content" / "world.json"

BASE_REPO = "BAAI/bge-small-en-v1.5"
BASE_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
BASE_LICENSE = "MIT"
BASE_FILES = ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.txt",
              "model.safetensors"]
# The SHA-256 of every file at BASE_REVISION, pinned here so that a corrupted or substituted download cannot pass
# by writing its own manifest. model.safetensors: the LFS SHA-256 the Hub lists for that revision; the other files
# match the revision's git blob ids. Checked at the download and before every use (verify_base).
BASE_SHA256 = {
    "config.json": "094f8e891b932f2000c92cfc663bac4c62069f5d8af5b5278c4306aef3084750",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "tokenizer_config.json": "9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3",
    "special_tokens_map.json": "b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3",
    "vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3",
    "model.safetensors": "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad",
}
MAX_LENGTH = 64
SEEDS = (1401, 1402, 1403)
WARMUP_FRACTION = 0.1
# LoRA (variant "lora"): the nn.Linear attributes of every LORA_TARGET_CLASS module that are wrapped by LoRALinear.
LORA_TARGET_CLASS = "BertSelfAttention"
LORA_TARGETS = ("query", "value")
LORA_R, LORA_ALPHA, LORA_DROPOUT = 8, 16, 0.1
GRID = {
    "full": {"lr": [2e-5, 5e-5], "max_epochs": 8, "batch_size": 16, "weight_decay": 0.01, "dropout": 0.1},
    "lora": {"lr": [5e-4, 1e-3], "max_epochs": 8, "batch_size": 16, "weight_decay": 0.01, "dropout": 0.1,
             "r": LORA_R, "alpha": LORA_ALPHA, "lora_dropout": LORA_DROPOUT, "target_modules": list(LORA_TARGETS)},
    "probe": {"lr": [1e-3, 3e-3], "max_epochs": 60, "batch_size": 32, "weight_decay": 0.01, "dropout": 0.0},
}
VARIANTS = ("probe", "lora", "full")  # cheapest first
NEEDS_BASE_MODEL = ("probe", "lora")  # their checkpoints hold no encoder weights


# --------------------------------------------------------------- shared helpers (also used by evaluate.py)
def world_labels() -> list[str]:
    return list(json.loads(WORLD_FILE.read_text(encoding="utf-8"))["intents"])


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def input_text(row: dict) -> str:
    return f"{row['npc_name']}: {row['text']}"


def allowed_mask(rows: list[dict], labels: list[str]) -> torch.Tensor:
    index = {lab: i for i, lab in enumerate(labels)}
    mask = torch.zeros(len(rows), len(labels), dtype=torch.bool)
    for i, r in enumerate(rows):
        for lab in r["allowed"]:
            mask[i, index[lab]] = True
    return mask


def pick_device(name: str = "auto") -> torch.device:
    if name == "auto":
        return torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    if name == "mps" and not torch.backends.mps.is_available():
        raise SystemExit("--device mps: MPS is not available here")
    return torch.device(name)


def sync(device: torch.device) -> None:
    if device.type == "mps":
        torch.mps.synchronize()


def dir_size(path: Path) -> dict:
    files = [p for p in Path(path).rglob("*") if p.is_file() and ".cache" not in p.parts]
    return {"files": {str(p.relative_to(path)): p.stat().st_size for p in sorted(files)},
            "bytes": sum(p.stat().st_size for p in files),
            "allocated_bytes": sum(p.stat().st_blocks * 512 for p in files)}


def environment(device: torch.device) -> dict:
    import tokenizers
    import transformers
    return {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
            "processor": platform.processor(), "cpu_count": os.cpu_count(), "torch": torch.__version__,
            "transformers": transformers.__version__, "tokenizers": tokenizers.__version__, "numpy": np.__version__,
            "psutil": psutil.__version__, "torch_threads": torch.get_num_threads(),
            "mps_available": torch.backends.mps.is_available(), "device": str(device)}


class PeakMemory:
    """Peak resident memory of this process, sampled with psutil every 20 ms in a background thread."""

    def __init__(self, interval: float = 0.02):
        self.proc, self.interval, self.peak, self.lifetime_peak = psutil.Process(), interval, 0, 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            self.sample()
            time.sleep(self.interval)

    def sample(self) -> int:
        rss = self.proc.memory_info().rss
        self.peak = max(self.peak, rss)
        self.lifetime_peak = max(self.lifetime_peak, rss)
        return rss

    def reset(self) -> None:
        """Start a new measurement (the lifetime peak is kept)."""
        self.peak = 0
        self.sample()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1)


def ru_maxrss_bytes() -> int:
    """Lifetime peak RSS from the OS (bytes on macOS, kilobytes on Linux)."""
    v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(v if sys.platform == "darwin" else v * 1024)


# --------------------------------------------------------------- base model
def download_base(base_dir: Path = DEFAULT_BASE) -> dict:
    """Fetch the pinned revision once (config, tokenizer and model.safetensors only) and record the SHA-256s."""
    from huggingface_hub import snapshot_download
    base_dir.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=BASE_REPO, revision=BASE_REVISION, local_dir=str(base_dir), allow_patterns=BASE_FILES)
    missing = [f for f in BASE_FILES if not (base_dir / f).is_file()]
    if missing:
        raise SystemExit(f"download: {missing} not in {BASE_REPO}@{BASE_REVISION}")
    files = {f: {"sha256": sha256_file(base_dir / f), "bytes": (base_dir / f).stat().st_size} for f in BASE_FILES}
    wrong = [f for f in BASE_FILES if files[f]["sha256"] != BASE_SHA256[f]]
    if wrong:
        raise SystemExit(f"download: {wrong} do not have the pinned SHA-256 of {BASE_REPO}@{BASE_REVISION}")
    manifest = {"repo": BASE_REPO, "revision": BASE_REVISION, "license": BASE_LICENSE,
                "downloaded": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "files": files}
    (base_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def verify_base(base_dir: Path = DEFAULT_BASE) -> dict:
    """The base manifest, after checking that every base file is there with its pinned SHA-256 (BASE_SHA256)."""
    path = base_dir / "manifest.json"
    if not path.is_file():
        raise SystemExit(f"{base_dir}: no base model (run train.py --download-only first)")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("repo") != BASE_REPO or manifest.get("revision") != BASE_REVISION:
        raise SystemExit(f"{base_dir}: {manifest.get('repo')}@{manifest.get('revision')} is not the pinned "
                         f"{BASE_REPO}@{BASE_REVISION}")
    bad = [f for f in BASE_FILES if not (base_dir / f).is_file() or f not in manifest.get("files", {})
           or sha256_file(base_dir / f) != BASE_SHA256[f] or manifest["files"][f]["sha256"] != BASE_SHA256[f]]
    if bad:
        raise SystemExit(f"{base_dir}: {bad} missing or not the pinned files (SHA-256 mismatch)")
    manifest["sha256_verified"] = True
    return manifest


def _quiet_transformers() -> None:
    from transformers.utils import logging as hf_logging
    hf_logging.set_verbosity_error()  # the expected "pooler weights unused" load report
    hf_logging.disable_progress_bar()


def load_tokenizer(path: Path):
    from transformers import AutoTokenizer
    _quiet_transformers()
    return AutoTokenizer.from_pretrained(str(path))


def load_encoder(path: Path):
    """The BERT encoder without its pooler (bge-small pools the CLS token of the last layer); safetensors only."""
    from transformers import AutoModel
    _quiet_transformers()
    return AutoModel.from_pretrained(str(path), add_pooling_layer=False, use_safetensors=True)


# --------------------------------------------------------------- the classifier
class IntentClassifier(nn.Module):
    """Encoder + dropout + linear layer on the CLS embedding of the last layer (bge-small's own pooling)."""

    def __init__(self, encoder, n_labels: int, dropout: float = 0.1):
        super().__init__()
        self.encoder = encoder
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(encoder.config.hidden_size, n_labels)
        nn.init.normal_(self.head.weight, std=0.02)
        nn.init.zeros_(self.head.bias)

    def cls(self, input_ids, attention_mask):
        return self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state[:, 0]

    def forward(self, input_ids, attention_mask):
        return self.head(self.dropout(self.cls(input_ids, attention_mask)))


class LoRALinear(nn.Module):
    """LoRA around a frozen nn.Linear: y = W x + b + (alpha / r) * B(A(dropout(x))).

    W and b (self.base) are frozen; A (r x in_features) is initialised kaiming-uniform (a = sqrt(5), as in the LoRA
    paper's code and nn.Linear) and B (out_features x r) to zeros, so before training the output is exactly the
    base layer's. The dropout acts on the LoRA branch only."""

    def __init__(self, base: nn.Linear, r: int = LORA_R, alpha: float = LORA_ALPHA, dropout: float = LORA_DROPOUT):
        super().__init__()
        if not isinstance(base, nn.Linear):
            raise TypeError(f"LoRALinear wraps an nn.Linear, not {type(base).__name__}")
        if r < 1:
            raise ValueError(f"LoRA rank must be >= 1, got {r}")
        self.base = base
        for p in self.base.parameters():
            p.requires_grad_(False)
        self.r, self.alpha, self.dropout_p = int(r), float(alpha), float(dropout)
        self.scaling = self.alpha / self.r
        self.lora_dropout = nn.Dropout(dropout) if dropout > 0 else nn.Identity()
        w = base.weight
        self.lora_A = nn.Linear(base.in_features, self.r, bias=False, device=w.device, dtype=w.dtype)
        self.lora_B = nn.Linear(self.r, base.out_features, bias=False, device=w.device, dtype=w.dtype)
        nn.init.kaiming_uniform_(self.lora_A.weight, a=math.sqrt(5))
        nn.init.zeros_(self.lora_B.weight)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.base(x) + self.lora_B(self.lora_A(self.lora_dropout(x))) * self.scaling

    def extra_repr(self) -> str:
        return f"r={self.r}, alpha={self.alpha:g}, scaling={self.scaling:g}, dropout={self.dropout_p:g}"


def _is_lora_param(name: str) -> bool:
    return ".lora_A." in f".{name}" or ".lora_B." in f".{name}"


def add_lora(encoder: nn.Module, r: int = LORA_R, alpha: float = LORA_ALPHA, dropout: float = LORA_DROPOUT,
             targets=LORA_TARGETS) -> list[str]:
    """Wrap the `targets` nn.Linear of every BertSelfAttention module of `encoder` in LoRALinear (in place);
    returns the wrapped module names. Freezing the rest of the encoder is build_lora's job."""
    from transformers.models.bert.modeling_bert import BertSelfAttention
    wrapped = []
    for name, module in list(encoder.named_modules()):
        if not isinstance(module, BertSelfAttention):
            continue
        for attr in targets:
            child = getattr(module, attr)
            if not isinstance(child, nn.Linear):  # also refuses wrapping twice
                raise TypeError(f"{name}.{attr} is a {type(child).__name__}, not an nn.Linear")
            setattr(module, attr, LoRALinear(child, r, alpha, dropout))
            wrapped.append(f"{name}.{attr}")
    expected = len(targets) * encoder.config.num_hidden_layers
    if len(wrapped) != expected:
        raise ValueError(f"LoRA wrapped {len(wrapped)} modules, expected {expected} "
                         f"({len(targets)} per {LORA_TARGET_CLASS} layer)")
    return wrapped


def lora_config(encoder: nn.Module) -> dict:
    """r, alpha, dropout and target modules of the LoRALinear modules in `encoder` (all must share them)."""
    mods = {n: m for n, m in encoder.named_modules() if isinstance(m, LoRALinear)}
    if not mods:
        raise ValueError("no LoRALinear module in the encoder")
    confs = {(m.r, m.alpha, m.dropout_p) for m in mods.values()}
    if len(confs) != 1:
        raise ValueError(f"the LoRA modules differ in (r, alpha, dropout): {sorted(confs)}")
    (r, alpha, dropout), = confs
    found = {n.rsplit(".", 1)[-1] for n in mods}
    targets = [t for t in LORA_TARGETS if t in found] + sorted(found - set(LORA_TARGETS))
    return {"r": r, "alpha": alpha, "scaling": alpha / r, "dropout": dropout, "target_class": LORA_TARGET_CLASS,
            "target_modules": targets, "wrapped_modules": len(mods)}


def lora_state(encoder: nn.Module) -> dict[str, torch.Tensor]:
    """The LoRA A and B matrices of `encoder` (state-dict names), and nothing else."""
    return {n: p for n, p in encoder.named_parameters() if _is_lora_param(n)}


def load_lora_state(encoder: nn.Module, state: dict[str, torch.Tensor]) -> None:
    """Load saved A and B matrices into an encoder wrapped by add_lora; the names must match exactly."""
    expected = set(lora_state(encoder))
    if set(state) != expected:
        raise ValueError(f"LoRA weights do not fit the model: missing {sorted(expected - set(state))[:3]}, "
                         f"unexpected {sorted(set(state) - expected)[:3]}")
    result = encoder.load_state_dict(state, strict=False)
    if result.unexpected_keys:
        raise ValueError(f"unexpected LoRA keys {result.unexpected_keys[:3]}")


def build_full(encoder, n_labels: int, cfg: dict) -> IntentClassifier:
    """full: every weight of the encoder and of the head is trained."""
    return IntentClassifier(encoder, n_labels, cfg["dropout"])


def build_lora(encoder, n_labels: int, cfg: dict) -> IntentClassifier:
    """lora: the encoder's own weights frozen (embeddings and LayerNorms included), LoRA on cfg["target_modules"]
    (LORA_TARGETS) of every self-attention layer, and the head; only the A, B matrices and the head are trained.
    The head is made first, so a seed gives it the same initial weights as in full."""
    model = IntentClassifier(encoder, n_labels, cfg["dropout"])
    for p in model.encoder.parameters():
        p.requires_grad_(False)
    add_lora(model.encoder, r=cfg.get("r", LORA_R), alpha=cfg.get("alpha", LORA_ALPHA),
             dropout=cfg.get("lora_dropout", LORA_DROPOUT), targets=tuple(cfg.get("target_modules", LORA_TARGETS)))
    return model


BUILDERS = {"full": build_full, "lora": build_lora}  # the variants trained by train_full


def trainable_parameters(model: nn.Module) -> list[nn.Parameter]:
    return [p for p in model.parameters() if p.requires_grad]


def masked_argmax(logits: torch.Tensor, mask: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """(label index, its probability among the allowed labels) of each row."""
    probs = torch.softmax(logits.float().masked_fill(~mask, float("-inf")), dim=-1)
    p, idx = probs.max(dim=-1)
    return idx, p


def param_counts(model: nn.Module, trainable_only_head: bool = False) -> dict:
    """total, trainable (requires_grad; for the probe, whose encoder is only run once, the head), head and encoder
    (the base encoder's own weights); for lora also "lora" (the A and B matrices, in total but not in encoder)."""
    total = sum(p.numel() for p in model.parameters())
    head = sum(p.numel() for p in model.head.parameters())
    lora = sum(p.numel() for n, p in model.named_parameters() if _is_lora_param(n))
    trainable = head if trainable_only_head else sum(p.numel() for p in model.parameters() if p.requires_grad)
    out = {"total": total, "trainable": trainable, "head": head, "encoder": total - head - lora}
    if lora:
        out["lora"] = lora
    return out


def check_checkpoint_base(meta: dict, base_sha256: str | None, where) -> None:
    """A probe or lora checkpoint holds no encoder weights, so it only fits the base model it was trained on: refuse
    a base whose model.safetensors SHA-256 is not the one in the checkpoint's meta.json (a full checkpoint carries
    its own encoder and is not checked)."""
    if meta.get("variant") not in NEEDS_BASE_MODEL:
        return
    want = (meta.get("base_model") or {}).get("model.safetensors_sha256")
    if not want or want != base_sha256:
        raise ValueError(f"{where}: this {meta.get('variant')} checkpoint was trained on the base model.safetensors "
                         f"with SHA-256 {str(want)[:12]}..., the base given has {str(base_sha256)[:12]}...; it holds "
                         f"no encoder weights and only fits the base it was trained on")


class Predictor:
    """A trained checkpoint, ready to classify rows (used by evaluate.py). full loads its own encoder and tokenizer;
    probe and lora rebuild them from base_dir (lora: base encoder + add_lora wrappers + the saved A, B and head).
    A base_dir whose manifest.json names another model.safetensors than the checkpoint's meta.json is refused
    (evaluate.py also compares the checkpoint with the base it has just re-hashed).
    `encoder`/`tokenizer` may be given instead of read from base_dir (they must be the base model's)."""

    def __init__(self, ckpt_dir: Path, base_dir: Path = DEFAULT_BASE, device: str | torch.device = "cpu",
                 encoder=None, tokenizer=None):
        from safetensors.torch import load_file
        ckpt_dir = Path(ckpt_dir)
        self.meta = json.loads((ckpt_dir / "meta.json").read_text(encoding="utf-8"))
        self.labels = self.meta["labels"]
        self.device = torch.device(device)
        variant = self.meta["variant"]
        if variant not in VARIANTS:
            raise ValueError(f"{ckpt_dir}: unknown variant {variant!r}")
        if variant == "full":
            if encoder is not None or tokenizer is not None:
                raise ValueError("a full checkpoint holds its own encoder and tokenizer")
            src = ckpt_dir
        else:
            src = Path(base_dir)
            manifest = src / "manifest.json"
            if encoder is None and manifest.is_file():
                files = json.loads(manifest.read_text(encoding="utf-8")).get("files") or {}
                check_checkpoint_base(self.meta, (files.get("model.safetensors") or {}).get("sha256"), ckpt_dir)
        self.tokenizer = tokenizer if tokenizer is not None else load_tokenizer(src)
        encoder = encoder if encoder is not None else load_encoder(src)
        if variant == "lora":
            lc = self.meta["lora"]
            add_lora(encoder, r=lc["r"], alpha=lc["alpha"], dropout=lc["dropout"], targets=tuple(lc["target_modules"]))
            load_lora_state(encoder, load_file(str(ckpt_dir / "lora.safetensors")))
        self.model = IntentClassifier(encoder, len(self.labels), dropout=0.0)
        self.model.head.load_state_dict(load_file(str(ckpt_dir / "head.safetensors")))
        self.model.to(self.device).eval()
        self.index = {lab: i for i, lab in enumerate(self.labels)}

    @torch.inference_mode()
    def predict(self, rows: list[dict]) -> list[tuple[str, float]]:
        enc = self.tokenizer([input_text(r) for r in rows], padding=True, truncation=True, max_length=MAX_LENGTH,
                             return_tensors="pt")
        logits = self.model(enc["input_ids"].to(self.device), enc["attention_mask"].to(self.device))
        idx, p = masked_argmax(logits, allowed_mask(rows, self.labels).to(self.device))
        idx, p = idx.cpu().tolist(), p.cpu().tolist()
        return [(self.labels[i], float(q)) for i, q in zip(idx, p)]


# --------------------------------------------------------------- training
def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def linear_schedule(optimizer, total_steps: int, warmup_steps: int):
    def factor(step: int) -> float:
        if step < warmup_steps:
            return (step + 1) / max(1, warmup_steps)
        return max(0.0, (total_steps - step) / max(1, total_steps - warmup_steps))
    return torch.optim.lr_scheduler.LambdaLR(optimizer, factor)


def adamw(model: nn.Module, lr: float, weight_decay: float):
    decay, no_decay = [], []
    for name, p in model.named_parameters():
        if p.requires_grad:
            (no_decay if p.ndim < 2 or "LayerNorm" in name or "layernorm" in name else decay).append(p)
    return torch.optim.AdamW([{"params": decay, "weight_decay": weight_decay},
                              {"params": no_decay, "weight_decay": 0.0}], lr=lr)


def loss_fn(logits, gold, mask, use_mask: bool):
    if use_mask:
        logits = logits.masked_fill(~mask, -1e4)
    return F.cross_entropy(logits.float(), gold)


class Split:
    """Tokenised rows of one split with their gold indices and allowed masks (kept on the CPU)."""

    def __init__(self, rows: list[dict], tokenizer, labels: list[str]):
        self.rows = rows
        enc = tokenizer([input_text(r) for r in rows], padding="max_length", truncation=True, max_length=MAX_LENGTH,
                        return_tensors="pt")
        self.input_ids, self.attention = enc["input_ids"], enc["attention_mask"]
        self.gold = torch.tensor([labels.index(r["gold"]) for r in rows])
        self.mask = allowed_mask(rows, labels)
        self.truncated = int(sum(len(tokenizer(input_text(r))["input_ids"]) > MAX_LENGTH for r in rows))

    def __len__(self):
        return len(self.rows)

    def batch(self, idx, device):
        width = int(self.attention[idx].sum(dim=1).max())  # trim the padding to the longest row of the batch
        return (self.input_ids[idx, :width].to(device), self.attention[idx, :width].to(device),
                self.gold[idx].to(device), self.mask[idx].to(device))


@torch.inference_mode()
def score_split(model: IntentClassifier, split: Split, device, batch_size: int = 64) -> dict:
    model.eval()
    correct, loss_sum = 0, 0.0
    for start in range(0, len(split), batch_size):
        idx = torch.arange(start, min(start + batch_size, len(split)))
        ids, att, gold, mask = split.batch(idx, device)
        logits = model(ids, att)
        loss_sum += F.cross_entropy(logits.float(), gold, reduction="sum").item()
        pred, _ = masked_argmax(logits, mask)
        correct += int((pred == gold).sum())
    return {"val_accuracy": correct / len(split), "val_loss": loss_sum / len(split)}


@torch.inference_mode()
def cls_features(encoder_model: IntentClassifier, split: Split, device, batch_size: int = 64) -> torch.Tensor:
    encoder_model.eval()
    out = []
    for start in range(0, len(split), batch_size):
        idx = torch.arange(start, min(start + batch_size, len(split)))
        ids, att, _, _ = split.batch(idx, device)
        out.append(encoder_model.cls(ids, att).float().cpu())
    return torch.cat(out)


def warm_up(base_dir: Path, data: dict, labels: list[str], device, variant: str = "full",
            cfg: dict | None = None) -> float:
    """A few untimed forward/backward passes (of the variant's own model), so the first timed run does not pay for
    building the MPS kernels. Every run reseeds itself, so this does not change any result."""
    t0 = time.perf_counter()
    model = BUILDERS[variant](load_encoder(base_dir), len(labels), cfg or GRID[variant]).to(device)
    model.train()
    idx = torch.arange(min(16, len(data["train"])))
    for _ in range(3):
        ids, att, gold, _ = data["train"].batch(idx, device)
        F.cross_entropy(model(ids, att), gold).backward()
    sync(device)
    del model
    if device.type == "mps":
        torch.mps.empty_cache()
    return round(time.perf_counter() - t0, 3)


def trainable_state(model: nn.Module) -> dict[str, torch.Tensor]:
    """A CPU copy of the parameters that are trained (all of them for full; the A, B matrices and the head for lora:
    the frozen weights never change, so the best epoch is kept without copying them)."""
    return {n: p.detach().to("cpu", copy=True) for n, p in model.named_parameters() if p.requires_grad}


def restore_trainable(model: nn.Module, state: dict[str, torch.Tensor]) -> None:
    result = model.load_state_dict(state, strict=False)
    trained = {n for n, p in model.named_parameters() if p.requires_grad}
    if result.unexpected_keys or trained - set(state):
        raise RuntimeError(f"best-epoch state does not fit the model: unexpected {result.unexpected_keys[:3]}, "
                           f"missing {sorted(trained - set(state))[:3]}")


def train_full(lr: float, seed: int, cfg: dict, data: dict, base_dir: Path, labels: list[str], device,
               use_mask: bool, mem: PeakMemory, save, variant: str = "full") -> dict:
    """The training loop of the variants whose encoder runs in every step (full, lora): the model comes from
    BUILDERS[variant]; AdamW on the trainable parameters only, warmup then linear decay, clipping at 1.0, and the
    epoch with the best validation accuracy (the earliest on a tie) is kept and handed to `save`."""
    set_seed(seed)
    model = BUILDERS[variant](load_encoder(base_dir), len(labels), cfg).to(device)
    trainable = trainable_parameters(model)
    train, val = data["train"], data["val"]
    bs, epochs = cfg["batch_size"], cfg["max_epochs"]
    steps_per_epoch = math.ceil(len(train) / bs)
    total = steps_per_epoch * epochs
    opt = adamw(model, lr, cfg["weight_decay"])
    sched = linear_schedule(opt, total, int(WARMUP_FRACTION * total))
    gen = torch.Generator().manual_seed(seed)
    mem.reset()
    rss_start = mem.sample()
    mps_peak = 0
    started = time.perf_counter()
    curve, best, best_state = [], None, None
    for epoch in range(1, epochs + 1):
        model.train()
        perm, loss_sum = torch.randperm(len(train), generator=gen), 0.0
        for start in range(0, len(train), bs):
            ids, att, gold, mask = train.batch(perm[start:start + bs], device)
            loss = loss_fn(model(ids, att), gold, mask, use_mask)
            loss.backward()
            nn.utils.clip_grad_norm_(trainable, 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            loss_sum += loss.item() * len(gold)
            if device.type == "mps":
                mps_peak = max(mps_peak, torch.mps.driver_allocated_memory())
        sync(device)
        point = {"epoch": epoch, "train_loss": loss_sum / len(train), **score_split(model, val, device),
                 "seconds": round(time.perf_counter() - started, 3)}
        curve.append(point)
        if best is None or point["val_accuracy"] > best["val_accuracy"]:
            best = point
            best_state = trainable_state(model)
    seconds = time.perf_counter() - started
    run = {"lr": lr, "seed": seed, "best_epoch": best["epoch"], "val_accuracy": best["val_accuracy"],
           "val_loss": best["val_loss"], "curve": curve, "train_seconds": round(seconds, 3),
           "steps": total, "warmup_steps": int(WARMUP_FRACTION * total), "rss_at_start_bytes": rss_start,
           "peak_rss_bytes": mem.peak, "mps_driver_peak_bytes": mps_peak or None,
           "params": param_counts(model)}
    del opt
    restore_trainable(model, best_state)
    del best_state
    run["checkpoint"] = save(model, run)
    del model
    if device.type == "mps":
        torch.mps.empty_cache()
    return run


def train_probe(lr: float, seed: int, cfg: dict, feats: dict, labels: list[str], hidden: int,
                use_mask: bool, mem: PeakMemory, save) -> dict:
    """The linear layer on the frozen CLS embeddings (trained on the CPU: it is 384 x 22 weights)."""
    set_seed(seed)
    head = nn.Linear(hidden, len(labels))
    nn.init.normal_(head.weight, std=0.02)
    nn.init.zeros_(head.bias)
    xtr, ytr, mtr = feats["train"]
    xva, yva, mva = feats["val"]
    bs, epochs = cfg["batch_size"], cfg["max_epochs"]
    total = math.ceil(len(xtr) / bs) * epochs
    opt = torch.optim.AdamW([{"params": [head.weight], "weight_decay": cfg["weight_decay"]},
                             {"params": [head.bias], "weight_decay": 0.0}], lr=lr)
    sched = linear_schedule(opt, total, int(WARMUP_FRACTION * total))
    gen = torch.Generator().manual_seed(seed)
    mem.reset()
    rss_start = mem.sample()
    started = time.perf_counter()
    curve, best, best_state = [], None, None
    for epoch in range(1, epochs + 1):
        head.train()
        perm, loss_sum = torch.randperm(len(xtr), generator=gen), 0.0
        for start in range(0, len(xtr), bs):
            idx = perm[start:start + bs]
            loss = loss_fn(head(xtr[idx]), ytr[idx], mtr[idx], use_mask)
            loss.backward()
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            loss_sum += loss.item() * len(idx)
        with torch.inference_mode():
            logits = head(xva)
            pred, _ = masked_argmax(logits, mva)
            point = {"epoch": epoch, "train_loss": loss_sum / len(xtr),
                     "val_accuracy": int((pred == yva).sum()) / len(yva),
                     "val_loss": float(F.cross_entropy(logits, yva)),
                     "seconds": round(time.perf_counter() - started, 3)}
        curve.append(point)
        if best is None or point["val_accuracy"] > best["val_accuracy"]:
            best = point
            best_state = {k: v.detach().clone() for k, v in head.state_dict().items()}
    seconds = time.perf_counter() - started
    run = {"lr": lr, "seed": seed, "best_epoch": best["epoch"], "val_accuracy": best["val_accuracy"],
           "val_loss": best["val_loss"], "curve": curve, "train_seconds": round(seconds, 3), "steps": total,
           "warmup_steps": int(WARMUP_FRACTION * total), "rss_at_start_bytes": rss_start, "peak_rss_bytes": mem.peak}
    head.load_state_dict(best_state)
    run["checkpoint"] = save(head, run)
    return run


def save_checkpoint(out: Path, variant: str, module: nn.Module, run: dict, labels: list[str], tokenizer,
                    base_manifest: dict, use_mask: bool) -> dict:
    """full: the whole IntentClassifier (encoder as safetensors + tokenizer + head); probe: the linear layer only;
    lora: the A and B matrices (lora.safetensors) and the head, with r, alpha and the targets in meta.json."""
    from safetensors.torch import save_file

    def tensors(state):
        return {k: v.detach().to("cpu").contiguous() for k, v in state.items()}
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    lora = None
    if variant == "full":
        module.encoder.save_pretrained(str(out), safe_serialization=True)
        tokenizer.save_pretrained(str(out))
        head = module.head.state_dict()
    elif variant == "lora":
        lora = lora_config(module.encoder)
        save_file(tensors(lora_state(module.encoder)), str(out / "lora.safetensors"))
        head = module.head.state_dict()
    else:
        head = module.state_dict()
    save_file(tensors(head), str(out / "head.safetensors"))
    meta = {"variant": variant, "labels": labels, "seed": run["seed"], "lr": run["lr"], "best_epoch": run["best_epoch"],
            "val_accuracy": run["val_accuracy"], "max_length": MAX_LENGTH, "input_format": "{npc_name}: {text}",
            "prediction": "argmax over the row's allowed labels", "loss_mask": use_mask,
            "base_model": {"repo": base_manifest["repo"], "revision": base_manifest["revision"],
                           "model.safetensors_sha256": base_manifest["files"]["model.safetensors"]["sha256"]},
            "needs_base_model": variant in NEEDS_BASE_MODEL}
    if lora is not None:
        meta["lora"] = lora
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    size = dir_size(out)
    return {"dir": str(out), "bytes": size["bytes"], "allocated_bytes": size["allocated_bytes"], "files": size["files"]}


def mean(xs):
    return sum(xs) / len(xs)


def run_variant(variant: str, cfg: dict, data: dict, base_dir: Path, base_manifest: dict, tokenizer,
                labels: list[str], device, seeds, ckpt_root: Path, use_mask: bool, mem: PeakMemory) -> dict:
    report = {"grid": cfg, "search": [], "feature_seconds": None}
    feats, hidden = None, None
    if variant == "probe":
        mem.reset()
        t0 = time.perf_counter()
        encoder = IntentClassifier(load_encoder(base_dir), len(labels), 0.0).to(device)
        feats = {s: (cls_features(encoder, data[s], device), data[s].gold, data[s].mask) for s in ("train", "val")}
        sync(device)
        report["feature_seconds"] = round(time.perf_counter() - t0, 3)
        report["feature_peak_rss_bytes"] = mem.peak
        report["feature_device"] = str(device)
        hidden = encoder.encoder.config.hidden_size
        report["params"] = param_counts(encoder, trainable_only_head=True)
        del encoder
    if variant in BUILDERS:  # full, lora: the encoder runs in every training step
        report["warmup_seconds_untimed"] = warm_up(base_dir, data, labels, device, variant, cfg)
    # Every run's best epoch goes to a staging folder at once (so no run holds another's weights in memory);
    # the chosen setting's checkpoints are moved into place at the end and the rest deleted.
    staging = ckpt_root / ".search" / variant
    best_cfg = None
    for lr in cfg["lr"]:
        runs = []
        for seed in seeds:
            def save(module, run, _dir=staging / f"lr{lr:g}" / f"seed{seed}"):
                return save_checkpoint(_dir, variant, module, run, labels, tokenizer, base_manifest, use_mask)
            if variant in BUILDERS:
                run = train_full(lr, seed, cfg, data, base_dir, labels, device, use_mask, mem, save, variant)
            else:
                run = train_probe(lr, seed, cfg, feats, labels, hidden, use_mask, mem, save)
            runs.append(run)
            print(f"  {variant} lr={lr:g} seed={seed}: best epoch {run['best_epoch']}, "
                  f"val accuracy {run['val_accuracy']:.4f} ({run['train_seconds']:.1f} s)", flush=True)
        entry = {"lr": lr, "mean_val_accuracy": mean([r["val_accuracy"] for r in runs]),
                 "mean_best_epoch": mean([r["best_epoch"] for r in runs]), "runs": runs}
        report["search"].append(entry)
        if best_cfg is None or entry["mean_val_accuracy"] > best_cfg["mean_val_accuracy"]:
            best_cfg = entry
    if variant in BUILDERS:
        report["params"] = best_cfg["runs"][0]["params"]
    report["chosen"] = {"lr": best_cfg["lr"], "max_epochs": cfg["max_epochs"], "batch_size": cfg["batch_size"],
                        "weight_decay": cfg["weight_decay"], "dropout": cfg["dropout"],
                        **{k: cfg[k] for k in ("r", "alpha", "lora_dropout", "target_modules") if k in cfg},
                        "mean_val_accuracy": best_cfg["mean_val_accuracy"],
                        "rule": "best mean validation accuracy over the seeds (first in grid order on a tie); "
                                "per seed the epoch with the best validation accuracy (earliest on a tie)"}
    report["seeds"] = {}
    for run in best_cfg["runs"]:
        final = ckpt_root / variant / f"seed{run['seed']}"
        if final.exists():
            shutil.rmtree(final)
        final.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(run["checkpoint"]["dir"]), str(final))
        size = dir_size(final)
        ck = {"dir": str(final), "bytes": size["bytes"], "allocated_bytes": size["allocated_bytes"], "files": size["files"]}
        report["seeds"][str(run["seed"])] = {"best_epoch": run["best_epoch"], "val_accuracy": run["val_accuracy"],
                                      "train_seconds": run["train_seconds"],
                                      "train_seconds_incl_features": round(run["train_seconds"] + (report["feature_seconds"] or 0), 3),
                                      "rss_at_start_bytes": run["rss_at_start_bytes"],
                                      "peak_rss_bytes": run["peak_rss_bytes"],
                                      "mps_driver_peak_bytes": run.get("mps_driver_peak_bytes"), "checkpoint": ck}
    for entry in report["search"]:  # the staged checkpoints are gone: keep only their sizes in the log
        for run in entry["runs"]:
            run["checkpoint"] = {"bytes": run["checkpoint"]["bytes"]}
    shutil.rmtree(staging)
    if not any((ckpt_root / ".search").iterdir()):
        (ckpt_root / ".search").rmdir()
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="prepare.py output (train.jsonl, val.jsonl)")
    ap.add_argument("--base", default=str(DEFAULT_BASE), help="base model directory (downloaded here once)")
    ap.add_argument("--checkpoints", default=str(DEFAULT_CKPT), help="where the chosen checkpoints are kept")
    ap.add_argument("--log", default=str(DEFAULT_LOG), help="training log (search on validation), read by evaluate.py")
    ap.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    ap.add_argument("--device", default="auto", choices=("auto", "cpu", "mps"), help="training device (default MPS if available)")
    ap.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    ap.add_argument("--full-lr", nargs="+", type=float, default=GRID["full"]["lr"])
    ap.add_argument("--full-epochs", type=int, default=GRID["full"]["max_epochs"])
    ap.add_argument("--lora-lr", nargs="+", type=float, default=GRID["lora"]["lr"])
    ap.add_argument("--lora-epochs", type=int, default=GRID["lora"]["max_epochs"])
    ap.add_argument("--lora-r", type=int, default=GRID["lora"]["r"], help="LoRA rank")
    ap.add_argument("--lora-alpha", type=float, default=GRID["lora"]["alpha"], help="LoRA alpha (scaling alpha / r)")
    ap.add_argument("--probe-lr", nargs="+", type=float, default=GRID["probe"]["lr"])
    ap.add_argument("--probe-epochs", type=int, default=GRID["probe"]["max_epochs"])
    ap.add_argument("--loss-mask", action="store_true", help="also restrict the training loss to the allowed labels")
    ap.add_argument("--download-only", action="store_true", help="fetch and hash the base model, then stop")
    ap.add_argument("--offline", action="store_true", help="never download (fail if the base model is missing)")
    args = ap.parse_args(argv)

    t_start = time.perf_counter()
    base_dir, data_dir = Path(args.base), Path(args.data)
    if not (base_dir / "manifest.json").is_file():
        if args.offline:
            raise SystemExit(f"{base_dir}: no base model and --offline")
        print(f"downloading {BASE_REPO}@{BASE_REVISION} into {base_dir}", flush=True)
        download_base(base_dir)
    base_manifest = verify_base(base_dir)
    if args.download_only:
        print(json.dumps(base_manifest, indent=1))
        return 0

    torch.set_float32_matmul_precision("highest")
    device = pick_device(args.device)
    labels = world_labels()
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"{data_dir}: no manifest.json; make the splits with prepare.py (it also removes the "
                         f"training rows that repeat a held-out text)")
    data_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data_manifest.get("labels") != labels:
        raise SystemExit("the label order of content/world.json changed since prepare.py ran; run it again")
    # Train only on the very files prepare.py wrote (and checked against the held-out rows).
    changed = [s for s in ("train", "val")
               if sha256_file(data_dir / f"{s}.jsonl") != data_manifest["files"][s]["sha256"]]
    if changed:
        raise SystemExit(f"{data_dir}: {changed} differ from what prepare.py wrote (SHA-256 in manifest.json); "
                         f"run prepare.py again")
    rows = {s: read_jsonl(data_dir / f"{s}.jsonl") for s in ("train", "val")}  # never test.jsonl
    if not rows["val"]:
        raise SystemExit(f"{data_dir}/val.jsonl is empty")
    tokenizer = load_tokenizer(base_dir)
    data = {s: Split(r, tokenizer, labels) for s, r in rows.items()}
    grid = {"full": dict(GRID["full"], lr=args.full_lr, max_epochs=args.full_epochs),
            "lora": dict(GRID["lora"], lr=args.lora_lr, max_epochs=args.lora_epochs, r=args.lora_r,
                         alpha=args.lora_alpha),
            "probe": dict(GRID["probe"], lr=args.probe_lr, max_epochs=args.probe_epochs)}
    mem = PeakMemory()
    log = {"experiment": "E14", "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "data": {"dir": str(data_dir), "manifest": data_manifest,
                    "train": {"rows": len(rows["train"]), "sha256": sha256_file(data_dir / "train.jsonl"),
                              "truncated_at_64_tokens": data["train"].truncated},
                    "val": {"rows": len(rows["val"]), "sha256": sha256_file(data_dir / "val.jsonl"),
                            "truncated_at_64_tokens": data["val"].truncated}},
           "base_model": base_manifest, "environment": environment(device), "labels": labels,
           "protocol": {"input": "{npc_name}: {text}", "max_length": MAX_LENGTH,
                        "prediction": "argmax over the row's allowed labels (the others masked)",
                        "loss": "cross-entropy over the allowed labels" if args.loss_mask else "cross-entropy over the 22 labels",
                        "optimizer": "AdamW, linear warmup (10 % of the steps) then linear decay to 0",
                        "selection": "validation split only; the test split is not read by train.py",
                        "seeds": args.seeds, "loss_mask": args.loss_mask},
           "variants": {}}
    for variant in args.variants:
        print(f"{variant}: grid lr {grid[variant]['lr']}, up to {grid[variant]['max_epochs']} epochs, seeds {args.seeds}",
              flush=True)
        log["variants"][variant] = run_variant(variant, grid[variant], data, base_dir, base_manifest, tokenizer, labels,
                                               device, args.seeds, Path(args.checkpoints), args.loss_mask, mem)
        c = log["variants"][variant]["chosen"]
        print(f"{variant}: chosen lr {c['lr']:g} (mean val accuracy {c['mean_val_accuracy']:.4f})", flush=True)
    mem.stop()
    log["process"] = {"wall_seconds": round(time.perf_counter() - t_start, 3), "ru_maxrss_bytes": ru_maxrss_bytes(),
                      "peak_rss_bytes_sampled": mem.lifetime_peak}
    Path(args.log).parent.mkdir(parents=True, exist_ok=True)
    Path(args.log).write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")
    print(f"training log -> {args.log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
