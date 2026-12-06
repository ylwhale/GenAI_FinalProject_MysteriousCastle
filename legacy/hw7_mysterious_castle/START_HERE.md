# Homework 7 — Quick Review Guide

Thanks for taking a look at **The Mysterious Castle**! This is an extension of my Week 6 LangGraph adventure game. For Homework 7-2, I added **OpenRouter automatic model selection** for story narration and **a local SemIf decision model** for natural-language player actions. Both features are included for the extra-credit option.

The Homework 7-1 written response is in [`docs/HW7-1.md`](docs/HW7-1.md). You can explore the game and review its code without any API keys or downloaded AI models.

## 1. Try the game and run the tests (no API key needed)

From the project folder (the one containing `app.py`), use Python 3.13 on macOS or a compatible Python environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
cp .env.example .env
python -m streamlit run app.py
```

Open the local Streamlit URL and click **Start Adventure**. For an offline walkthrough, leave **Use AI-generated narration**, **Enable SemIf free-text commands**, and **Generate scene images** unchecked. The regular game buttons, scripted narration, and state transitions work without external services.

On my local Mac, the full suite reported **33 passing tests**. The tests mock external AI requests, so they check the application's behavior and integration code but do not replace a live API or local-model run.

## 2. Where to find the project(hw7) work

| Area | File | What it demonstrates |
| --- | --- | --- |
| **HW 7-1** | [`docs/HW7-1.md`](docs/HW7-1.md) | What “no hallucinations” means for a decision model, its limits, and how I would use it |
| **LangGraph workflow** | `game/workflow.py` | Action interpretation, validation, game rules, narration, and conditional flow |
| **SemIf decision model** | `ai/decision_model.py` | Scores legal actions and an `unsupported` option from free-text input |
| **OpenRouter routing** | `ai/narration.py` | Uses `openrouter/auto` and records the model selected for narration |
| **Game UI** | `app.py` | Settings, natural-language action form, and diagnostics |
| **Tests and demonstration** | `tests/`, [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md), `docs/evidence/` | Automated checks and screenshots from a live run |

A small detail that matters when testing: **the ordinary action buttons do not call SemIf**. To see the decision model in action, enable its checkbox and use the **Natural-language Actions (SemIf)** input.

## 3. If you'd like to try both AI features live

The full installation instructions are in [`docs/HW7-2_SETUP.md`](docs/HW7-2_SETUP.md). Live testing needs two things that aren't included in the submission:

- A working `OPENROUTER_API_KEY` in a local `.env` file, with `OPENROUTER_COST_TIER=default`.
- A separate SemIf installation and the approximately 3 GB Qwen3.5-4B GGUF model, with `SEMIF_SCORE_EXECUTABLE` and `SEMIF_GGUF_PATH` set to the local paths.

After setup, turn on **Use AI-generated narration**, **Use OpenRouter Auto (HW 7-2)**, and **Enable SemIf free-text commands (extra credit)**. I recommend leaving scene image generation off for this check.

Click **Start Adventure**, then enter these commands in the SemIf text field, one turn at a time:

1. `Talk to the knight and ask for the key`
2. `Enter the courtyard`

The **HW 7 extra credit: SemIf decision** expander shows the chosen action and its option scores. The **HW 7-2: OpenRouter model selection** expander shows the model returned by OpenRouter. The Courtyard scene and Adventure History show that the action was applied to the game state.

## 4. If live setup isn't practical

I've included a record of a successful local demonstration in [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md), along with screenshots in `docs/evidence/`. In that run, SemIf selected `enter_courtyard`, LangGraph advanced the game, and OpenRouter returned a selected narration model. The precise scores and selected model can vary across runs; SemIf's option scores are not calibrated probabilities of correctness.

Source review, the automated tests, and the screenshots provide several ways to evaluate the implementation without installing the local GGUF model. They document the previous live run, though they aren't a substitute for independently repeating it.

**Thank you for reviewing the project!** I've kept API keys, virtual environments, and large model files out of this ZIP; `.env.example` and the setup guide explain how to configure them locally.
