# HW 7-2 — Reproduce the OpenRouter + SemIf LangGraph extension

This is an extension of the Week 6 *Mysterious Castle* game. Homework 7-2 allows a decision model **or** a model router for full credit; this project implements **both** for the extra-credit path. Homework 7-1 is answered in [HW7-1.md](HW7-1.md).

## 1. Install and run the baseline

From the extracted `mysterious-castle/` folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
cp .env.example .env
python -m streamlit run app.py
```

The game runs with scripted narration if AI options are disabled; no key or GGUF file is needed for that mode. Never submit `.env`.

## 2. OpenRouter Auto — model router

Set `OPENROUTER_API_KEY` in your **local** `.env`, and keep:

```dotenv
OPENROUTER_COST_TIER=default
```

`default` is a project setting that **omits** an explicit tier-restricting plugin; `model="openrouter/auto"` still performs automatic routing. The professor-provided key used in testing succeeded with this setting. A forced `high` tier returned HTTP 404 for that key (`No models satisfy the decisions policy and request restrictions`), so do not copy the earlier `high` recommendation.

In Streamlit, enable **Use AI-generated narration** and **Use OpenRouter Auto (HW 7-2)**. Click a legal action or use the SemIf command form. Expand **HW 7-2: OpenRouter model selection** to see the actual model ID, duration, and token/cost values if provided. The router is not invoked if AI narration is disabled. A provider failure triggers scripted narration fallback.

## 3. SemIf — local decision model (extra credit)

Install SemIf **outside this archive**, in a sibling or other nearby folder. These commands reproduce the pinned version used in the live demo. macOS requires Xcode Command Line Tools and CMake (`xcode-select -p`, `cmake --version`). Install missing CMake using Homebrew if available.

```bash
# In a separate directory chosen for model tools:
git clone https://github.com/TheoLeeCJ/SemIf-OpenJev
cd SemIf-OpenJev
git checkout 23cf1f39fc9534fe81437200959b6dfc7106e45a
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test,llamacpp]'
python -m pip check

# The pinned SemIf project requires huggingface-hub==1.31.0.
# Do NOT run an unpinned pip install -U huggingface_hub.
hf download bartowski/Qwen_Qwen3.5-4B-GGUF   Qwen_Qwen3.5-4B-Q4_K_M.gguf --local-dir models

# Independent local verification; use a new output path on each rerun.
semif-score --mode direct --backend llamacpp   --gguf models/Qwen_Qwen3.5-4B-Q4_K_M.gguf   --model Qwen/Qwen3.5-4B   --revision 851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a   --input examples/decisions.jsonl --output results-hw7.jsonl
head -n 3 results-hw7.jsonl
```

The GGUF model is about 3.01 GB on disk (2.8 GiB). Do not include it in the submission. If the Hugging Face `hf` command is missing, first check `python -m pip show huggingface-hub` (it is installed by SemIf's pinned dependencies); restore version 1.31.0 rather than upgrading indiscriminately.

Edit **the game's** `.env`, not SemIf's environment:

```dotenv
SEMIF_SCORE_EXECUTABLE=/absolute/path/to/SemIf-OpenJev/.venv/bin/semif-score
SEMIF_GGUF_PATH=/absolute/path/to/SemIf-OpenJev/models/Qwen_Qwen3.5-4B-Q4_K_M.gguf
```

For the author's recorded macOS setup, `SemIf-OpenJev/` was installed in `W7/`, outside the `W7/submission/mysterious-castle/` project. These two values are machine-specific and must be updated on another computer. Return to the game's virtual environment and restart Streamlit after editing `.env`.

In Streamlit, enable **Enable SemIf free-text commands (extra credit)**. From a new game, type `Talk to the knight and ask for the key`; after obtaining the key, type `Enter the courtyard`. The free-text form calls SemIf, while action buttons deliberately bypass it. Expand **HW 7 extra credit: SemIf decision** to inspect `selected_option` and `option_scores`.

SemIf receives only the action IDs from `get_available_actions()` plus `unsupported`; the LangGraph validator always checks the selected action again before game-state changes. An unsupported command causes no turn advancement. Each SemIf request starts a separate local model-scoring subprocess, so it can be slow. Scores are normalized over available options, not calibrated probabilities of correctness.

## 4. Verify both paths together

Use the sidebar settings below:

- **Use AI-generated narration:** enabled
- **Use OpenRouter Auto (HW 7-2):** enabled
- **Enable SemIf free-text commands (extra credit):** enabled
- **Generate scene images:** disabled for testing (to avoid extra latency and API charges)

Check the action history, selected option, game location and inventory, and OpenRouter-selected model. The author's local demo selected `enter_courtyard` in SemIf (score 0.990986) and then advanced to the Courtyard; `openrouter/auto` routed narration to `openai/gpt-6-luna` in that example. Those are **observed single-run values**, not stable model selection or accuracy guarantees. See [TEST_RESULTS.md](TEST_RESULTS.md) and screenshots under `evidence/`.

Run `python -m pytest -q` after any code changes. The 33 automated tests are primarily local unit tests or mocked integrations; live API and GGUF use must be verified separately, as shown above.

## 5. Submission contents and safety

Submit the project source/assets/tests together with this guide, [HW7-1.md](HW7-1.md), and the two evidence screenshots. Do **not** include `.env`, API keys, `.venv`, the cloned SemIf repository, the GGUF model, cached results, or macOS metadata. This archive is intentionally not a fully offline model deployment; it contains reproducible source and setup instructions.
