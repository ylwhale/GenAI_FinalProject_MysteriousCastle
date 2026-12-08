# Local model

The game uses one quantized GGUF model, loaded in-process by llama-cpp-python
(Metal on Apple Silicon). No network access or API key is involved.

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
| Used for | Embedding the 140 knowledge-base chunks (once, by `tools/build_index.py`, stored in `content/index/`) and the player's question (at run time, about 1.5 ms on the CPU), for the FAISS search of the `semantic` and `hybrid` retrieval modes. It is used as published: nothing is trained or fine-tuned. |

Like the dialogue model, it is **not** in git. Download it once (the game itself never does):

```bash
hf download CompendiumLabs/bge-small-en-v1.5-gguf bge-small-en-v1.5-q8_0.gguf --local-dir models/embeddings
shasum -a 256 models/embeddings/bge-small-en-v1.5-q8_0.gguf   # must print the SHA-256 above
```

It must be in the `embeddings/` subfolder (`models/embeddings/bge-small-en-v1.5-q8_0.gguf`), so that the dialogue
model's search, which takes the first `*.gguf` of a models folder, can never pick it. Search order:
`$MC_EMBED_MODEL_PATH` → `<app>/Contents/Resources/models/embeddings/` →
`~/Library/Application Support/MysteriousCastle/models/embeddings/` → `<repo>/models/embeddings/`.
Without it (or without `faiss-cpu`), a semantic or hybrid request is answered by BM25, the default, and the
diagnostics say why.
