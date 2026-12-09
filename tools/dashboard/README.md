# AI inspector dashboard (optional developer tool)

A separate [Streamlit](https://streamlit.io) app (course technique: Streamlit apps, Lecture 6 pp. 2–3, 15) for inspecting and
evaluating the game's AI components: retrieval, intent routing, the constructed prompts and the LangGraph dialogue graph.
It sits **next to** the Godot game and is never part of it: nothing in `backend/` imports it, the frozen backend
excludes Streamlit (`tools/build_backend.sh`), and the game's backend does not need it (tested: `backend.server` imports
with Streamlit made unimportable, and no file of `backend/` imports Streamlit or the dashboard).

| File | What it holds |
|---|---|
| `tools/dashboard/app.py` | The Streamlit UI only. |
| `tools/dashboard/inspector.py` | All logic, as plain functions that need no Streamlit (importable and tested on their own). |
| `tests/test_dashboard.py` | Tests of `inspector.py` (no model needed) and an AppTest smoke test of `app.py`. |
| `requirements-dashboard.txt` | `-r requirements.txt` plus the pinned Streamlit version. |

The dashboard re-uses the backend and re-implements no AI logic: retrieval is `backend.ai.retrieval.Retriever.retrieve`,
a turn is `backend.ai.workflow.build_dialogue_graph` + `run_dialogue` with the game's `DEFAULT_CONFIG`, the model is
`backend.ai.llm.LocalLLM`, and game states are the named evaluation states replayed by `eval/v3_common.make_engine`.

## Install and run

```bash
# once, into the project venv (Streamlit is NOT in requirements.txt; the game does not need it)
uv pip install --python .venv/bin/python -r requirements-dashboard.txt

# from the repository root
.venv/bin/streamlit run tools/dashboard/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

`--server.address 127.0.0.1` keeps the page on this machine (by default Streamlit listens on every interface and looks
up the machine's external address to print it); `--browser.gatherUsageStats false` turns off Streamlit's usage
statistics. Without a model loaded, nothing else is needed: every turn then runs as a *prompt preview* (below).

## What you can do

The sidebar sets up a turn: the **character**, a **game state** (only the named states of `eval/data/v3_states.json` in
which the player can talk to that character, `eval/v4_common.states_for`), the **player question**, the **retrieval
mode** (bm25 / semantic / hybrid), top-k (`config["top_k"]`, for the Retrieval tab and the turns; the game uses 3),
the **few-shot** setting (`config["fewshot"]`: off, intent decision only, or intent decision and dialogue) and the
sampling seed (-1 = random, as in the game). The retrieval mode and the few-shot setting start at the game's defaults
(`workflow.DEFAULT_CONFIG`: semantic retrieval and few-shot for the intent decision only, since v4; EVALUATION.md §6.16). A result stays on
screen when the sidebar changes, with a note naming the settings that changed since it was computed. The **Load local
model** button loads
`LocalLLM(find_model(None, preferred_name="Qwen_Qwen3.5-4B-Q4_K_M.gguf"))` once (`load_blocking`) and keeps it in
`st.cache_resource`; it is closed when the process exits (as the game's server closes its model: a model still open at
exit made llama.cpp's Metal backend abort with `GGML_ASSERT` in `ggml_metal_device_free`, exit code 134, seen here with
AppTest before the fix).

1. **Game state**: location, phase, objective, inventory, flags, the intent options of the phase (and which are
   consequential), the number of visible knowledge chunks and of few-shot examples that apply.
2. **Retrieval**: the retrieved chunks of the chosen mode with their scores (BM25 score, cosine, or for hybrid the RRF
   score with the BM25 rank, semantic rank, BM25 score and cosine), the candidate count (visible chunks), the latency
   and any fallback to BM25; then the three modes side by side and a table of where each chunk ranks in each mode. The
   first semantic or hybrid request loads the embedding model (`models/embeddings/`) and the FAISS index, which shows
   in its latency (measured here in a fresh process: 232 and 243 ms for the first semantic request, of which 0.09 s is
   the embedder's own load; later semantic or hybrid requests 5-50 ms, BM25 0.1 ms).
3. **Turn inspector**: one turn through the graph (`guard -> classify -> retrieve -> propose -> validate_action -> apply
   -> select_model -> generate -> validate_output -> finalize`): the reply and its emotion, intent, intent route, the
   SemIf option scores (sorted), the top option, whether it is consequential and was downgraded, the confirmation
   p(yes) with the thresholds (`MIN_CONSEQUENTIAL_PROB`, `MIN_CONFIRM_PROB`), the proposal and its validation
   (`action_valid`, `action_reject`, the applied action), the output validation attempt by attempt (each
   `validate_output` of the trace: passed or not, problems, unknown names, leaked documents, consistency p(yes);
   `output_problems` of `run_dialogue` holds the last attempt only), attempts, the generation route, where the line came
   from (`model`, or the fixed `fallback` / `template` line, read from the trace) and the prompt tag, the latencies
   (`total_seconds`, the summed time of every model call, of every generation attempt, `gen_seconds` of the last
   attempt, the per-node trace in ms and each call's own time), what the turn
   changed on its own in-memory engine, and **every prompt sent to the model** with what came back. A verdict on Sir
   Aldric, or an apology after the theft that would give back his trust (`workflow.CONDITIONAL_CONFIRM`), that waits
   for the player's confirmation can be accepted or declined (`workflow.resolve_confirmation`, on
   that turn's in-memory engine).
4. **Zero-shot vs few-shot**: the same turn with `fewshot` False and True, each on its own fresh engine: both intent
   decision prompts (`intent_criterion.v1` / `.v2`) and both reply prompts (`npc_dialogue.v4` / `.v5`), their diffs, and
   with a loaded model both results. The game's own setting, `"intent"`, uses the few-shot arm's intent prompt and the
   zero-shot arm's reply prompt. Of the reply prompts, few-shot changes `npc_dialogue` only, so an action turn's
   follow-up prompt (`npc_action_followup.v3`) is the same in both arms.
5. **Saved results**: the tables of `eval/results/summary.md` (E1-E7), `summary_v3.md` (E8-E11) and any other
   `summary*.md` (e.g. `summary_v4.md`), section by section; the E12-E14, V4R and V4C status ("not run yet" until their files exist:
   `e12_retrieval.json`, `e12_dev.json`, `e12_answers.json`, `e12_leakage.json`, `e13_intent.json`,
   `e13_dialogue.json`, `e13_proposer.json` from `eval/run_eval_v4.py`, `e14_finetune.json` from
   `tools/finetune/evaluate.py`, and any other `e12_*.json`, `e13_*.json`, `e14_*.json`; and the post-decision check
   `v4_defaults_regression.json`, listed as V4R, and the post-hoc check of the trust confirmation
   `v4_confirm_check.json`, listed as V4C) with each file's summary section
   as tables
   (the methods or arms as columns, e.g. bm25 / semantic / hybrid; other nested blocks as titled sub-tables); and the
   summary section of any result JSON file.

### Prompt preview (no model loaded)

The prompts are captured by a recording proxy around the model (`inspector.RecordingLLM`), which labels each call by the
backend function that sent it (intent decision, consequential confirmation, respect judgement, NPC reply, outcome
consistency). Without a loaded model a `PromptPreviewLLM` stands in: its `ready` is True, so the graph builds the
prompts it would send, but `generate` and `option_logits` record the prompt and raise `LLMUnavailable`. The graph then
falls back exactly as the game does without a model (keyword route, fixed line). **The prompts are real; the intent and
the reply of a preview are the model-less fallback, not the model's answer**, and with the model the intent (and so the
knowledge, the action and the reply prompt) may differ. The UI labels every preview as such.

## Isolation guarantee

* Every turn runs on a **fresh `Engine` built in memory** from the chosen named state (`make_engine`); it is discarded
  with the result.
* The dashboard **never saves, loads or lists saved games** and never imports `backend.engine.saves` (nor
  `backend.server`).
* It **writes no files**; the only state it keeps is Streamlit's own in-memory cache (`st.cache_resource`,
  `st.cache_data`) and session state.
* It **never calls the game server** and opens no connection: the dialogue model and the embedding model are local
  files, found by the game's own lookup (`backend/paths.find_model`, `find_embedding_model`: `MC_MODEL_PATH` /
  `MC_EMBED_MODEL_PATH`, the `models/` folder of the game's data directory, the repository's `models/`). It looks
  only for `*.gguf` files in those `models/` folders and never opens or lists `saves/`.

`tests/test_dashboard.py` checks this: with `HOME` pointed at a temporary folder that holds a saved game in the game's
`saves/` folder, the functions of `backend.engine.saves` patched to raise, writing files, opening or listing anything
in `saves/` and opening sockets patched to raise, a series of inspections (retrieval, preview turns, recorded turns, a
few-shot comparison, a confirmed verdict, the saved results, the model lookup) runs, nothing new is written under
`HOME` and the saved game is unchanged; a fresh interpreter that imports `inspector.py` and runs a turn has loaded
neither `backend.engine.saves`, nor `backend.server`, nor Streamlit; `backend/` contains no import of Streamlit or the
dashboard, `backend.server` imports with Streamlit made unimportable, and `tools/build_backend.sh` freezes
`backend/server.py` with `--exclude-module streamlit`.

## Using the inspector from Python

```python
import sys; sys.path.insert(0, "tools/dashboard")
import inspector as ins

ins.compare_retrieval("aldric", "l1_gate_start", "Who was Corvin?")          # {"bm25": {...}, "semantic": ..., "hybrid": ...}
rep = ins.inspect_turn("aldric", "l1_gate_start", "Who was Corvin?")         # prompt preview
print(ins.readable_prompt(rep["intent_prompt"]))
llm = ins.load_local_model()                                                 # the real model (blocking)
cmp = ins.compare_fewshot("aldric", "l1_gate_start", "Who was Corvin?", llm=llm)
```

## Tests

```bash
.venv/bin/python -m pytest -q tests/test_dashboard.py
```

The tests need no model (they use `tests/fakes.FakeLLM`, the prompt-preview proxy and a hashing stand-in for the
embedder). The three AppTest tests of `app.py` (every tab without a model and the three buttons; a pending verdict
accepted in memory; E12 results shown from a temporary results folder) are skipped when Streamlit is not installed.

Checked by hand with the real model (Qwen3.5-4B Q4_K_M, Apple Silicon, Metal), through AppTest, twice: the model
loaded in 2.0 and 2.4 s; the key request to Sir Aldric at `l1_gate_start` took 9.2 and 12.1 s (5 model calls; in the
first run intent decision 1.5 s, respect judgement 0.5 s, two follow-up generations of about 3.1 s each, consistency
check 0.8 s) and gave the key; the zero-shot vs few-shot comparison of that turn took 18.9 and 24.5 s; "I forgive you,
Sir Aldric." at `l2_gate_confessed` gave `forgive_aldric` with the confirmation p(yes) 0.98 and a pending verdict, which
"Forgive him" then applied on that turn's engine. The process ended cleanly (exit code 0) once the model was closed at
exit.

## Limits

* One turn at a time, from the start of a conversation: each turn starts on a fresh engine, so there is no
  conversation history in the prompts (the game keeps up to six turns).
* The Retrieval tab ranks the guarded question itself (optionally with the quest objective appended, as the graph does
  for `ask_hint`, `request_item` and `offer_help`); inside a turn the graph decides that from the intent.
* The confirmation p(yes) is read from the recorded yes/no decision (`run_dialogue` does not return it).
* The labels of the recorded calls come from the backend function on the call stack; a renamed backend function shows
  as "Other" (the tests pin the current names).
