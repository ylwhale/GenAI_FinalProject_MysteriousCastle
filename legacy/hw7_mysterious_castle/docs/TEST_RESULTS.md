# Homework 7 — Verification record

The following results were observed by the author on macOS during the Week 7 run on **November 14, 2026**. These are records of a specific local run, not independent benchmarks or guarantees of future provider behavior.

## Automated tests

- Command: `python -m pytest -q`
- Local result reported: **33 passed in 0.53 s**
- Scope: game-rule correctness, LangGraph branching, renderer, mocked SemIf integration, and OpenRouter request-format regression checks. The test suite does **not** make live OpenRouter calls or run GGUF inference.

## Local SemIf independent CLI test

- Repository revision: `23cf1f39fc9534fe81437200959b6dfc7106e45a`
- Model: `Qwen/Qwen3.5-4B`, GGUF file `Qwen_Qwen3.5-4B-Q4_K_M.gguf`
- Backend: `llamacpp`, local CPU inference (0 GPU layers offloaded in the recorded run)
- Output file: `results-hw7.jsonl`, containing **3 JSONL records** (`support-1`, `route-1`, `policy-1`)
- The three example decisions produced nonempty option scores and model metadata. This demonstrates local inference; it does not establish decision accuracy on a benchmark.

## Live integrated LangGraph / Streamlit test

The author entered a natural-language command to enter the courtyard after receiving the iron key. The LangGraph workflow ran SemIf action selection, validated the selected action, updated the deterministic game state, and routed narration through OpenRouter.

| Observed field | Value |
|---|---|
| SemIf engine | Local GGUF via llama.cpp |
| SemIf selected option | `enter_courtyard` |
| `enter_courtyard` conditional option score | `0.990986180013761` |
| `unsupported` conditional option score | `0.00901381998623902` |
| SemIf elapsed time | 8.246 s |
| Game location after action | Courtyard |
| Adventure History | Turn 1: the knight gives the iron key; Turn 2: player enters the abandoned courtyard |
| OpenRouter routing model | `openrouter/auto` |
| Returned OpenRouter selected model | `openai/gpt-6-luna` |
| OpenRouter elapsed time | 3.245 s |
| OpenRouter usage | 551 tokens |
| OpenRouter returned cost | 0.0001099 USD |

**Interpretation:** The model's option score is a *conditional score over the declared alternatives*, not a calibrated confidence estimate. The live run verifies a successful example of the SemIf-to-LangGraph-to-OpenRouter path. It does not establish general reliability, comparative speed, or cost savings.

## Screenshot evidence

- [Integrated OpenRouter and SemIf diagnostic panels](evidence/model-routing-and-decision.png) — shows the actual selected model, selected action, option scores, and elapsed times.
- [Courtyard game state and Adventure History](evidence/courtyard-and-history.png) — shows the updated game location, legal actions, and second history entry.

The screenshot files are supplied as evidence of the author's run, not as a substitute for the source-code inspection and independent setup guide.
