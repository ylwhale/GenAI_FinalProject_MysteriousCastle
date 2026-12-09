# Local models

The game uses quantized GGUF models, loaded in-process by llama-cpp-python. No network
access or API key is involved. Up to v3 there was one, the dialogue model below (Metal on
Apple Silicon). v4 adds a small embedding model for semantic retrieval, which runs on the CPU
([Embedding model](#embedding-model-v4-semantic-and-hybrid-retrieval)). The base model of the
fine-tuning experiment E14 is not used by the game
([last section](#base-model-of-the-fine-tuning-experiment-v4-e14-only)).

| | |
|---|---|
| Model | Qwen3.5-4B, quantized Q4_K_M, file `Qwen_Qwen3.5-4B-Q4_K_M.gguf` (3,013,027,808 bytes; SHA-256 `13c16f426047e2de38cd075bdade4a7bcbc8c774384876f677740cda65f8a983`) |
| Licence | Apache-2.0 (`general.license = apache-2.0` in the GGUF metadata; licence text: https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/LICENSE) |
| Source | Hugging Face `bartowski/Qwen_Qwen3.5-4B-GGUF` (quantization of `Qwen/Qwen3.5-4B`), the same file used in HW7 |
| Used for | SemIf intent/judgement scoring (one forward pass, logits only) and NPC lines, area intros and epilogues (grammar-constrained generation) |

Weights are **not** in git. For development, download once (needs internet; the game itself never does):

```bash
pip install -U huggingface_hub   # provides the `hf` command (not a game dependency, so not in requirements.txt)
hf download bartowski/Qwen_Qwen3.5-4B-GGUF Qwen_Qwen3.5-4B-Q4_K_M.gguf --local-dir models
shasum -a 256 models/Qwen_Qwen3.5-4B-Q4_K_M.gguf   # must print the SHA-256 above
```

The file must end up at `models/Qwen_Qwen3.5-4B-Q4_K_M.gguf`. The exported app embeds it at
`MysteriousCastle.app/Contents/Resources/models/` (tools/build_app.sh).

Search order used by the backend: `--model` argument → `$MC_MODEL_PATH` →
`<app>/Contents/Resources/models/` → `~/Library/Application Support/MysteriousCastle/models/`
→ `<repo>/models/`. Without a model, the game is still completable with
deterministic fallback dialogue.

## Embedding model (v4, semantic and hybrid retrieval)

| | |
|---|---|
| Model | BAAI bge-small-en-v1.5 (33M parameters, 384 dimensions, CLS pooling), quantized Q8_0, file `bge-small-en-v1.5-q8_0.gguf` (36,806,944 bytes; SHA-256 `ec38e8da142596baa913124ae50550de284b6916bf59577ef2f0cb9660c2f514`) |
| Licence | MIT (both the original `BAAI/bge-small-en-v1.5`, revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`, and the GGUF conversion) |
| Source | Hugging Face `CompendiumLabs/bge-small-en-v1.5-gguf`, revision `d32f8c040ea3b516330eeb75b72bcc2d3a780ab7`: the small sibling of the `CompendiumLabs/bge-base-en-v1.5-gguf` model in the Lecture 5 RAG demo |
| Used for | Embedding the 140 knowledge-base chunks (once, by `tools/build_index.py`, stored in `content/index/`) and the player's question (at run time, on the CPU: embedding and searching one question took 2.27 ms at the median in E12, EVALUATION.md §6.13), for the FAISS search of the `semantic` and `hybrid` retrieval modes. `semantic` is the game's default for dialogue turns since E12 (`workflow.DEFAULT_CONFIG["retrieval"]`, EVALUATION.md §6.16). It is used as published: nothing is trained or fine-tuned. |
| Runtime | llama-cpp-python (the dialogue model's library, so no new runtime), `embedding=True`, `n_ctx` 512, `n_gpu_layers=0` (CPU only, so it does not compete with the dialogue model for the GPU), four threads (`backend/ai/embeddings.py`), for the batch decode too (`n_threads_batch` 4): llama-cpp-python's default for it is every core (10 on the M4), whose threads stall together when one core is busy, so next to the running game a query's retrieval took 0.56–1.64 s in the first two final v4 runs, and 7.8 ms at the median in the third, with this set (DEVELOPMENT_LOG.md 11.8). Queries carry the model's retrieval instruction (`embeddings.QUERY_INSTRUCTION`, kept after the E12 development split); every vector is L2-normalised. |
| Index | `content/index/knowledge.faiss` and its manifest `knowledge.json` (in git) record this file's name and SHA-256. With another file, or with edited knowledge documents, the stored index is stale: the backend embeds the chunks again in memory and never writes the index. `tools/build_index.py` rebuilds it, and `tools/build_index.py --check` checks it. |
| Not for | Dialogue, classification or any generation. It is never fine-tuned (E14 fine-tunes its PyTorch weights in a separate experiment; see the last section). |

Like the dialogue model, it is **not** in git. Download it once (the game itself never does):

```bash
hf download CompendiumLabs/bge-small-en-v1.5-gguf bge-small-en-v1.5-q8_0.gguf --local-dir models/embeddings
shasum -a 256 models/embeddings/bge-small-en-v1.5-q8_0.gguf   # must print the SHA-256 above
```

It must be in the `embeddings/` subfolder (`models/embeddings/bge-small-en-v1.5-q8_0.gguf`), so that the dialogue
model's search, which takes the first `*.gguf` of a models folder, can never pick it. Search order:
`$MC_EMBED_MODEL_PATH` → `<app>/Contents/Resources/models/embeddings/` →
`~/Library/Application Support/MysteriousCastle/models/embeddings/` → `<repo>/models/embeddings/`
(`backend/paths.find_embedding_model`; `tools/build_index.py --model` takes a path first). The exported app
embeds it at `MysteriousCastle.app/Contents/Resources/models/embeddings/` when the file is present
(tools/build_app.sh; without it the build prints a note).

Without it (or without `faiss-cpu`), nothing fails: a `semantic` request (the game's default) or a `hybrid` one is
answered by BM25 as in v3, and the turn's trace and `/diagnostics` say why (`mode_used`, `fallback`). A failed load
is not retried on every turn.

## Base model of the fine-tuning experiment (v4, E14 only)

E14 fine-tunes the original PyTorch weights of the same model as an intent classifier
(`tools/finetune/README.md`, EVALUATION.md §6.15). The result was not adopted, and **the game never loads
these weights or any checkpoint trained from them**. They are not in git and not in the app.

| | |
|---|---|
| Model | `BAAI/bge-small-en-v1.5`, revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` (BERT, 12 layers, 384 dimensions), six files: `model.safetensors` (133,466,304 bytes), `config.json` and the tokenizer files; 134,410,442 bytes in all |
| Licence | MIT (`base_model.license` in `eval/results/e14_finetune.json`; the model card of `BAAI/bge-small-en-v1.5`) |
| SHA-256 | `model.safetensors`: `3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad`. All six are pinned in `tools/finetune/train.py` (`BASE_SHA256`), listed in `tools/finetune/README.md`, recorded at the download in `eval/results/e14_finetune.json` (`base_model.files`, `sha256_verified: true`) and checked before every use |
| Download | Once, by `.venv-ft/bin/python tools/finetune/train.py` (or `--download-only`) through `huggingface_hub.snapshot_download` at that revision: safetensors only, no pickled weights, no remote code. Into `models/finetune/base/` (gitignored), with a `manifest.json` of the hashes |
| Used for | E14 only, in its own venv (`.venv-ft`, `requirements-finetune.txt`: torch 2.11.0, transformers 5.27.0): a linear probe on the frozen encoder, LoRA adapters and full fine-tuning. Checkpoints go to `models/finetune/checkpoints/` (gitignored) |
