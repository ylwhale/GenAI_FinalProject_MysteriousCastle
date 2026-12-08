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
