# E14 (optional): fine-tuning a small pretrained encoder as the intent classifier

A **development experiment**, kept apart from the game. It answers one question: how well does a small
pretrained encoder, fine-tuned on labelled player utterances, make the decision that the game's SemIf decision
model (Qwen3.5-4B, `backend/ai/classify.py`) makes? **Nothing here is used by the game.** The game never imports
these files, torch or transformers; nothing in `backend/` changed for it; the classifier trained here is never
loaded at run time.

Course technique (Lecture 5, p. 43): fine-tuning a pretrained model with labelled data, in the three forms the
lecture lists (`VARIANTS` in `train.py`, cheapest first):

| variant | lecture | what is trained |
|---|---|---|
| `probe` | "Leaving the foundation model alone and adding a new layer" (transfer learning) | the encoder is frozen; a linear layer on its CLS embedding is trained (8,470 weights) |
| `lora` | "Parameter-efficient fine-tuning" (PEFT) and LoRA (Lecture 5, p. 43) | the encoder's own weights are frozen; low-rank adapters on the query and value projections of every self-attention layer and the linear head are trained (147,456 + 8,470 = 155,926 weights, 0.47 % of 33.37 M) |
| `full` | "Full SGD on the weights" | all 33.2 M weights: the encoder and the linear head (AdamW, linear warmup and decay) |

All three variants were run once on the E14 splits (three seeds each); the results are in
`eval/results/e14_finetune.json`, summarised under [Results](#results-e14) below and in EVALUATION.md §6.15.
**None of them is used by the game**: on the held-out test they stayed below the game's few-shot router
(EVALUATION.md §6.16).

## The task

A player utterance to a character, in a quest phase → one of the **22 intents** of `content/world.json`
(`"intents"`, in that fixed order). As in the game, the decision is **restricted to that character's options in
that phase**: each row carries `"allowed"` (`eval.v4_common.allowed_in(npc, state)`), and the prediction is the
argmax over the allowed labels only (the others are masked). The classifier reads `f"{npc_name}: {text}"`, at
most 64 tokens.

## Separation from the game

* Its own venv, `.venv-ft/` (gitignored), with its own pinned `requirements-finetune.txt` (torch, transformers,
  tokenizers, safetensors, huggingface_hub, psutil, numpy). The game's `.venv/` and `requirements.txt` are unchanged.
* `train.py` and `evaluate.py` import neither `backend` nor `eval` (checked by `tests/test_finetune_prepare.py`,
  which also checks that nothing in `backend/` refers to `tools/finetune`). Only `prepare.py` runs in the project
  venv, because the options of a phase come from the game's rules (`eval.v4_common.allowed_in`).
* Everything it downloads or writes, apart from the final results file, goes to `models/finetune/` (gitignored):
  `base/` (the base model), `data/` (prepared splits), `checkpoints/`, `train_log.json`.

## Base model

| | |
|---|---|
| Model | `BAAI/bge-small-en-v1.5`, revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` (BERT, 12 layers, 384 dimensions; 33,212,160 encoder weights without the unused pooler) |
| Licence | **MIT** (the model card of `BAAI/bge-small-en-v1.5`) |
| Files | downloaded once by `train.py` with `huggingface_hub.snapshot_download(revision=..., allow_patterns=[config, tokenizer files, model.safetensors])`; safetensors only, no pickled weights, no remote code |
| SHA-256 | pinned in `train.py` (`BASE_SHA256`, the table below), recorded in `models/finetune/base/manifest.json` at download, and checked against the pins at the download and by `train.py` and `evaluate.py` before every use |

The SHA-256s measured at the download of that revision (2026-12-08); `model.safetensors` equals the LFS SHA-256 the
Hub lists for the revision, and the other files match the revision's git blob ids:

| file | bytes | SHA-256 |
|---|---|---|
| `model.safetensors` | 133,466,304 | `3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad` |
| `config.json` | 743 | `094f8e891b932f2000c92cfc663bac4c62069f5d8af5b5278c4306aef3084750` |
| `tokenizer.json` | 711,396 | `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66` |
| `tokenizer_config.json` | 366 | `9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3` |
| `special_tokens_map.json` | 125 | `b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3` |
| `vocab.txt` | 231,508 | `07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3` |

It is the same model the game's semantic retrieval uses as a Q8_0 GGUF (`models/README.md`); the game uses that
file as published and fine-tunes nothing.

## Commands (from the repository root)

```bash
# once: the separate venv (Python 3.13, macOS arm64; MPS is used when available)
uv venv .venv-ft --python 3.13
uv pip install --python .venv-ft/bin/python -r requirements-finetune.txt

# 1. prepare (project venv): add "allowed" and "npc_name", split train into train/val -> models/finetune/data/
.venv/bin/python tools/finetune/prepare.py

# 2. train (fine-tune venv): download the base model once, search the grid on validation, keep the best
.venv-ft/bin/python tools/finetune/train.py

# 3. evaluate (fine-tune venv): the held-out test, once -> eval/results/e14_finetune.json
.venv-ft/bin/python tools/finetune/evaluate.py
```

or, as one line: `.venv/bin/python tools/finetune/prepare.py && .venv-ft/bin/python tools/finetune/train.py && .venv-ft/bin/python tools/finetune/evaluate.py`.

Options worth knowing:

* `prepare.py --train T --test H --out DIR` (other input files or output directory); `--no-check` skips the v4
  format checks (ids, duplicate texts) but never the ones the classifier needs.
* `train.py --download-only`, `--offline`, `--device cpu|mps`, `--variants probe lora full` (any of them),
  `--seeds ...`, `--full-lr ... --full-epochs N --lora-lr ... --lora-epochs N --lora-r R --lora-alpha A
  --probe-lr ... --probe-epochs N` (the grid), `--loss-mask` (also mask the training loss),
  `--data/--checkpoints/--log` (other locations). `evaluate.py --variants` takes the same names.
* `evaluate.py --predictions NAME=PATH` (repeatable) scores another classifier's predictions on the same test rows
  with the same metrics. The file is JSONL rows `{"id": ..., "pred": ...}` (`prediction`, `predicted`, `intent` or
  `label` also work; an optional `seconds` or `latency_ms` per row gives latency figures), a JSON list of such rows,
  or a JSON object `{id: label}`. The E13 harness's `eval/results/e13_intent.json` is read as it is, one method at a
  time: `--predictions semif_few=eval/results/e13_intent.json` (NAME is the method) or
  `--predictions NAME=eval/results/e13_intent.json#router_few`.
  `evaluate.py --no-models --predictions NAME=PATH` scores only those files, needs no torch (any venv), and adds
  them to the `compared` section of an existing results file without touching its fine-tuned results (only if the
  test file is the one those results were scored on: its SHA-256 is in `test_file`), e.g.
  `.venv/bin/python tools/finetune/evaluate.py --no-models --predictions semif_few=eval/results/e13_intent.json`.
  `--cpu-only` skips the MPS latency pass. An existing results file is never replaced without `--overwrite`.
* The v4 harness compares on its own as well: `eval/run_eval_v4.py --report` reads the per-row predictions of every
  seed from `test.<variant>.predictions.<seed>` of `eval/results/e14_finetune.json` and scores them with its own
  metric code next to E13's classifiers (`tests/test_finetune_prepare.py` checks that this layout is the one it
  reads and that both score a file alike).

A quick smoke run on small files (what was done during development, on synthetic rows in the same format, never
on the real files): `prepare.py --train T --test H --out DIR`, then `train.py --data DIR --checkpoints C --log L
--full-epochs 2 --lora-epochs 2 --probe-epochs 6`, then `evaluate.py --data DIR --log L --out R`. With the default
grid on 300 synthetic training rows (255 train, 45 validation) and 80 synthetic test rows, `train.py` took 84 s of
wall time and `evaluate.py` 13 s on the development Mac (Apple Silicon, MPS); the real run's time grows with the
number of training rows (the full variant's six runs took 78 of the 84 s; other jobs were running on the machine).
That smoke run predates the `lora` variant (probe and full only); `lora` was first run in the real E14 run.

## The `lora` variant (parameter-efficient fine-tuning)

Lecture 5, p. 43 lists parameter-efficient fine-tuning (PEFT), with LoRA, as the third way to fine-tune, next to
adding a new layer and full SGD (Lecture 8, pp. 41-42 come back to fine-tuning as one of the ways to customise a
model). It is written here in plain torch (`LoRALinear` and
`add_lora` in `train.py`; no `peft` package, no new dependency, `requirements-finetune.txt` unchanged).

* **The layer.** Each target `nn.Linear` (weight W, bias b) is wrapped as
  `y = W x + b + (alpha / r) * B(A(dropout(x)))`, with A (r x 384) initialised kaiming-uniform (a = sqrt(5), as in
  the LoRA paper's code) and B (384 x r) initialised to zeros, so before training the model's output is exactly the
  base model's (tested bit for bit). W and b are frozen (`requires_grad` false).
* **Where.** `LORA_TARGETS = ("query", "value")`: the query and value projections of every `BertSelfAttention`
  layer, 12 x 2 = 24 wrapped layers. r = 8, alpha = 16 (scaling 2), LoRA dropout 0.1 (on the adapter input only).
* **What is trained.** Only the A and B matrices (12 x 2 x (8 x 384 + 384 x 8) = 147,456 weights) and the linear
  head (8,470): 155,926 trainable weights of 33,368,086 in the model (33,212,160 frozen encoder weights, embeddings
  and LayerNorms included). These counts come from `add_lora` and `param_counts` themselves, run by the tests on
  bge-small's shapes on torch's meta device (no weights loaded). The optimiser receives only those parameters, and
  the best epoch is kept by copying only them (the frozen weights never change; tested: the tensors handed to the
  checkpoint are those of the best validation epoch, not the last). `param_counts` reports `total`, `trainable`,
  `head`, `encoder` (the frozen base weights) and `lora`.
* **Training.** The same loop as full (`train_full`, which builds its model through `BUILDERS[variant]`): the
  same epochs, batching, warmup and linear decay, clipping at 1.0, validation after every epoch and best-epoch
  rule; the same seeds 1401-1403 and the same choice on validation only. The encoder still runs forward and
  backward in every step (the gradient has to reach the adapters of the lower layers), so a lora step skips only
  the weight gradients of the frozen layers: cheaper than a full step, far dearer than the probe's (whose encoder
  runs once). What it saves is mostly memory (no gradients or AdamW state for the frozen weights) and the size of
  the checkpoint.
* **What is saved.** `checkpoints/lora/seed<seed>/`: `lora.safetensors` (the 48 A and B matrices in float32:
  595,392 bytes, about 0.60 MB), `head.safetensors` (34,016 bytes) and `meta.json` with `"variant": "lora"`,
  `"needs_base_model": true` and `"lora": {"r", "alpha", "scaling", "dropout", "target_class", "target_modules",
  "wrapped_modules"}`. No encoder weights and no tokenizer: `Predictor` rebuilds the base encoder from
  `models/finetune/base/`, wraps the same modules and loads the saved A, B and head (tested: the same logits as the
  trained model in memory). A lora (or probe) checkpoint only fits the base it was trained on: `Predictor` refuses a
  base directory whose `manifest.json` names another `model.safetensors` SHA-256 than the checkpoint's `meta.json`,
  and `evaluate.py` compares every checkpoint's `meta.json` with the base it has just re-hashed (and with the
  variant it is listed under) before it times anything.
* **Deploy size.** Like the probe, a lora checkpoint is useless without the base model: `evaluate.py` reports its
  own size (`checkpoint_bytes`, expected about 0.63 MB) and `deploy_bytes_incl_base` (plus the 134.4 MB of base
  files), against roughly 134 MB for a full checkpoint that carries its own encoder. The two `.safetensors` sizes are
  exact for these shapes (measured by saving zero tensors of the same names and shapes); `meta.json` adds about
  3 KB. The sizes of the real checkpoints come from `evaluate.py`.
* **Inference.** The adapters are not merged into W: the reported latency is that of the base encoder plus the 24
  low-rank branches (merging `W + (alpha / r) B A` would give the full variant's latency, but its logits would no
  longer be bit-identical to the trained model's, so it is not done).
* **Status.** Run in E14 with the other two variants (results below).

## Protocol

1. **Data.** `eval/data/intent_v4_train.jsonl` (rows `id, npc, state, text, gold`) is the training pool;
   `eval/data/intent_v4_test.jsonl` (`... gold, alt, category`) is held out (labelling guide:
   `eval/data/intent_v4_labeling.md`). `prepare.py` checks both with `eval.v4_common.check_intents`, adds `allowed`
   and `npc_name`, and takes a **stratified validation split from the training pool only**: 15 % of the rows of
   each gold label (largest-remainder allocation, so each label gets the floor or the ceiling of its share and keeps
   at least one training row), by a seeded shuffle (seed 1400) of the id-sorted rows, so the split is the same in
   any file order. A training row whose normalised text repeats a test text is dropped from the pool and listed in
   `models/finetune/data/manifest.json`; the test rows are copied through unchanged. The manifest also holds the
   SHA-256 of every file written: `train.py` refuses a `train.jsonl` or `val.jsonl` that is not the one written
   there, and `evaluate.py` refuses a test file that is not the one the training run's manifest names, so the
   checkpoints are never scored on a test file whose texts were not removed from their training rows.
2. **Selection on validation only.** `train.py` reads `train.jsonl` and `val.jsonl`, never `test.jsonl`. The fixed
   grid:

   | variant | learning rates | epochs | batch | other |
   |---|---|---|---|---|
   | full | 2e-5, 5e-5 | up to 8 | 16 | AdamW (weight decay 0.01, none on biases and LayerNorm), warmup 10 % of the steps then linear decay to 0, dropout 0.1 on the CLS embedding (and BERT's own), gradient clipping 1.0 |
   | lora | 5e-4, 1e-3 | up to 8 | 16 | LoRA r = 8, alpha = 16, LoRA dropout 0.1 on `query` and `value`; the same loop as full (`train_full`): the same AdamW (weight decay 0.01 on the A, B matrices and the head weight, none on the head bias), schedule, clipping, head dropout 0.1 (and BERT's own, active in training) |
   | probe | 1e-3, 3e-3 | up to 60 | 32 | the same AdamW and schedule on the linear layer; no dropout |

   For each variant, each learning rate and each of the seeds **1401, 1402, 1403**, the epoch with the best
   validation accuracy (masked argmax; the earliest on a tie) is kept; the learning rate with the best **mean**
   validation accuracy over the three seeds is chosen (the first in grid order on a tie), and its three checkpoints
   are kept in `models/finetune/checkpoints/<variant>/seed<seed>/`. Nothing is retrained after the choice: the
   kept checkpoints are the ones that were selected. Training loss: cross-entropy over the 22 labels.
   The probe's frozen encoder runs in eval mode, so its CLS embeddings are fixed: they are computed once and the
   linear layer is trained on them (the same computation, faster); the layer itself is trained on the CPU.
   Before the full and lora grids, three untimed forward/backward passes of that variant's model warm up the MPS
   kernels (every run reseeds itself, so this changes no result).
3. **Test once.** `evaluate.py` loads each kept checkpoint, first re-scores validation to confirm it reproduces
   the accuracy it was chosen by (`val_accuracy_reloaded` vs `val_accuracy_logged`), then classifies every test row
   **on the CPU at batch 1** after 10 warm-up calls on validation rows. These CPU predictions are the reported ones.
   The timing is repeated on MPS when available, with the number of MPS predictions that agree with the CPU ones.
   An existing results file is replaced only with `--overwrite`, and then the time and summary of each replaced
   evaluation stay in `replaced_evaluations`, so a second look at the test set is visible.

## Metrics (all measured, none estimated)

Per seed and as the mean, sd (n−1), min and max over the three seeds:

* **accuracy** (prediction = gold) and **accuracy (gold or alt)**;
* **macro-F1** over the gold labels present in the test set (per-label precision, recall and F1 are also listed);
* **per-category accuracy** (the test set's `category`);
* **consequential errors**, with CONSEQUENTIAL = {steal, attack, offer_peace, threaten, forgive_aldric,
  condemn_aldric, enlist_aldric} (the game's set): `false_consequential` = predicted a consequential intent that is
  neither gold nor alt; `missed_consequential` = gold is consequential and the prediction differs;
* **latency** per utterance (tokenisation, forward pass, masked argmax), batch 1, after warm-up: median and p95 on
  the CPU (`torch.get_num_threads()` threads, recorded) and on MPS;
* **parameter count** (total and trainable; for lora also the LoRA matrices), **checkpoint size on disk**
  (apparent and allocated bytes; for the probe and lora also with the frozen base model they need,
  `deploy_bytes_incl_base`), **training wall time** (per seed, including the
  validation pass after every epoch but not the model loading; for the probe also with the one-off feature
  extraction), **peak process memory** (resident set size sampled with psutil every 20 ms per
  run, the OS lifetime peak `ru_maxrss`, and on MPS the driver's allocated memory, which the RSS does not fully show).

`eval/results/e14_finetune.json` holds the protocol, the data manifest (sizes, label counts, SHA-256 of the input
and split files), the base model revision and SHA-256s (re-verified), the environment of training and evaluation
(Python, torch, transformers, tokenizers, devices), and:

* `test.<variant>`: `per_seed` (the metrics of each seed), `mean` (mean, sd, min, max and the values over the
  seeds) and `predictions.<seed>`, the **per-row test predictions of each seed** (`id`, `pred`, probability among
  the allowed labels);
* `variants.<variant>`: the grid search on validation (every learning rate and seed with its validation curve),
  the chosen setting, the parameter counts, checkpoint sizes, training time and memory per seed, latency per
  device and seed, and the inference runs (load time, re-scored validation accuracy, MPS agreement);
* `summary` (the means, one line per variant) and `compared` (the other classifiers given with `--predictions`).

Caveats: MPS training is not bitwise deterministic, so a rerun can differ slightly in the last digits; the CPU
predictions of a kept checkpoint are deterministic. The latency figures are those of this classifier alone, not
of a game turn, and they depend on what else the machine is doing (in the development smoke runs the CPU median
of the same checkpoints went from about 5 ms on a quiet machine to about 25 ms while other jobs ran): run
`evaluate.py` with nothing else heavy running, and read `environment_eval` and `torch_threads` with the figures. The classifier reads the row's text as written, while the E13 harness passes it through the game's
input guard first (Unicode NFKC, whitespace and chat-template tokens; the dataset texts are plain sentences, so
this should make no difference, but it was not checked on the real files).

<a id="results-e14"></a>
## Results (E14, the one reported run)

From `eval/results/e14_finetune.json` (EVALUATION.md §6.15 has the full tables). 240 held-out utterances; the
mean over the seeds 1401-1403, with the range in brackets. The choice of each variant was made on validation only.

| variant | chosen learning rate | mean validation accuracy | held-out accuracy | gold or alt | macro-F1 | false consequential (of 240) | CPU median per utterance | checkpoint |
|---|---|---|---|---|---|---|---|---|
| probe | 3e-3 | 0.921 | 0.738 (0.725-0.746) | 0.772 | 0.781 | 24.0 (21-26) | about 5.2 ms | 34,877 B (+ the 134.4 MB base) |
| lora | 1e-3 | 0.927 | 0.751 (0.742-0.767) | 0.793 | 0.780 | 17.3 (13-22) | about 5.5 ms | 630,458 B (+ the base) |
| full | 5e-5 | 0.914 | 0.744 (0.725-0.758) | 0.792 | 0.798 | 15.7 (9-23) | about 5.1 ms | 133,618,087 B |

For comparison, on the same rows the game's router with few-shot prompts (E13, `router_few`) reached 0.850 with 2
false consequential intents, and LLM-direct with few-shot prompts 0.875 (but 13). The whole training run took
254.6 s of wall time, with a peak resident memory of about 1.70 GB. The gap between validation (0.91-0.93) and the
held-out test (0.74-0.75) is discussed in EVALUATION.md §6.15. **Decision: not adopted**; the game keeps its
SemIf router (EVALUATION.md §6.16).
