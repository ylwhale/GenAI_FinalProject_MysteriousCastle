# The Mysterious Castle — Generative AI, Homework 7

A Week 7 extension of my Week 6 LangGraph/Streamlit adventure game, implementing **both** Homework 7-2 approaches: an OpenRouter model router for narration and a local SemIf decision model for natural-language player actions (extra credit). The Week 6 game rules, art assets, and optional image generation remain in place.

**For TA/graders:** See [START_HERE.md](START_HERE.md) for a short verification checklist, a no-credentials run path, and optional live steps for both extra credit integrations.

**Assignment deliverables:**

- [HW 7-1: Jev and hallucinations](docs/HW7-1.md) — written response.
- [HW 7-2: installation, configuration, and reproduction](docs/HW7-2_SETUP.md) — run instructions for both AI integrations.
- [Observed test and live-demo evidence](docs/TEST_RESULTS.md) — reported tests and screenshots.

## What changed in Week 7

| Component | Implementation | Role |
|---|---|---|
| Decision model (extra credit) | SemIf with Qwen3.5-4B GGUF via local `semif-score` / `llama.cpp` | Scores currently legal game actions plus `unsupported` |
| Model router | OpenRouter `openrouter/auto` | Chooses the model for story narration |
| LangGraph | `interpret -> validate -> apply_rules -> narrate -> describe_scene -> [illustrate]` | Coordinates interpretation, validation, gameplay, and output |
| Deterministic rules | `game/rules.py` | Sole authority for health, inventory, location, and endings |
| UI | Streamlit with Pillow artwork | Action buttons, free-text command form, and diagnostic panels |

`interpret` is bypassed for regular action buttons; SemIf runs only for submitted free-text commands. Any selected option must still pass Python's action validator. An `unsupported` result does not advance the game. The OpenRouter router runs only when AI narration **and** the OpenRouter checkbox are enabled. Both LLM paths are optional.

## Quick start (game only)

Use Python 3.13 on macOS or a compatible Python environment.

```bash
cd mysterious-castle
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
cp .env.example .env
python -m streamlit run app.py
```

Open the local Streamlit URL and click **Start Adventure**. Without API keys, leave **Use AI-generated narration**, **Enable SemIf free-text commands**, and **Generate scene images** unchecked. Scripted narration and the game buttons work offline.

For HW 7-2, configure your own OpenRouter key in `.env`, enable **Use AI-generated narration** and **Use OpenRouter Auto (HW 7-2)**, and take a valid action. To enable the SemIf extra-credit form, install SemIf and the GGUF model in a **separate directory and virtual environment** and set `SEMIF_SCORE_EXECUTABLE` and `SEMIF_GGUF_PATH` in `.env`. See [the detailed setup guide](docs/HW7-2_SETUP.md).

The verified OpenRouter configuration is `OPENROUTER_COST_TIER=default`. It avoids applying an explicit cost-tier restriction that was incompatible with the tested key. It still uses real `openrouter/auto` model routing, and the returned model ID appears in the UI.

## Architecture and gameplay

```text
Player action button ------------------------------> [Validate]
                                                       ^
Player natural-language command -> [SemIf Interpret] --+
                                                       |
                                     [Apply deterministic game rules]
                                                       |
                                     [Narrate: script / OpenAI / OpenRouter]
                                                       |
                                     [Describe scene]
                                                       |
                                     [Optional image generation] -> END
```

The game has three locations—Castle Gate, Courtyard, and Crypt—with an Iron Key, Healing Potion, and Magical Rune. The player can interact with the Knight and Shadow Creature and reach peaceful victory, combat victory, or defeat. `game/rules.py` determines legal actions and all state transitions; AI-generated narration is descriptive only.

### Relevant files

```text
mysterious-castle/
  app.py                    # Streamlit UI and diagnostic expanders
  game/workflow.py          # LangGraph orchestration with Week 7 decision node
  game/rules.py             # Deterministic validation and game-state updates
  ai/decision_model.py      # SemIf command -> legal action ID or unsupported
  ai/narration.py           # Baseline OpenAI and OpenRouter Auto narration
  ai/image_generator.py     # Optional scene illustrations
  ui/                      # Pillow renderer and Streamlit styling
  assets/                  # Six character and inventory image assets
  tests/                   # Unit tests and mocked integration tests
  docs/HW7-1.md             # Written response
  docs/HW7-2_SETUP.md       # Reproducibility guide
  docs/TEST_RESULTS.md      # Local and live verification evidence
  docs/evidence/            # Screenshots of working integrations
  .env.example              # Placeholder configuration; never real keys
```

## Verification and limitations

The user's local game environment reported **33 tests passing** (`python -m pytest -q`). The tests use mocks for paid/network AI services; they do not replace live integration testing. A live SemIf command successfully selected `enter_courtyard` and advanced the game, and OpenRouter Auto returned a narration-model ID. Details and images are documented in [TEST_RESULTS.md](docs/TEST_RESULTS.md).

Important limitations: SemIf is invoked as a separate CLI process for each submitted free-text command and loads a local GGUF model, so decisions can take multiple seconds; conditional option scores are not calibrated confidence. OpenRouter model selection and latency depend on provider policy, model availability, and API key limits. Image generation may incur additional charges. If narration fails, the game falls back to its original event text rather than altering state.

## Submission safety

This archive contains **source code, documentation, static art assets, tests, and UI screenshots only**. It intentionally excludes `.env`, API keys, `.venv`, compiled caches, local SemIf checkouts, and the multi-gigabyte GGUF model. Install runtime dependencies and model files locally following the setup guide. Do not commit or submit actual API credentials.
