# v4 final verification logs, run 4 (the code of this commit: fixes A and B and the trust confirmation)

**Run 4, the final run of the code of this commit.** This folder is the run of the code committed with it: the code of
commit `4717983` (whose final run is run 3, `docs/runs/v4_final_run3/`) plus the trust confirmation (ARCHITECTURE.md
§12.3, EVALUATION.md §6.16.3). It ran on 2026-12-09, on the same machine as runs 1-3 and on AC power throughout
(below). After this run only documentation changed, and the `latency_note` of `eval/results/v4_confirm_check.json`
(with `eval/results/summary_v4.md`, regenerated from it), which gained the AC timing control
(`docs/runs/v4_confirm_timing/`). Runs 1-3 (`docs/runs/v4_final/`, `docs/runs/v4_final_run2/`,
`docs/runs/v4_final_run3/`, all on 2026-12-08) are kept as the record of the earlier trees; run 3 stays the final run
of `4717983`'s code. `$HOME` is written as `~`, and the session's temporary scratch folder (where the screenshots, the
driver script and the probe, smoke, benchmark and latency scripts are; none of them is committed) as `<scratch>`.

## What changed since run 3

- **The trust confirmation** (per067's safeguard: EVALUATION.md §6.16.1 for per067, §6.16.3 for the post-hoc check).
  After Sir Aldric's key was taken by force, an apology that would give back his trust for good (`forgive_player`
  while `key_stolen` is set and `knight_trust` is not, `workflow.CONDITIONAL_CONFIRM` in `backend/ai/workflow.py`) is
  offered for the player's confirmation instead of being applied in the turn (config key `confirm_trust`, on in the
  game; `eval/run_eval.py` and `eval/run_eval_v3.py` pin it off so that the recorded results reproduce). Sir Aldric's
  two new lines are in `content/fallback_lines.json`; `backend/ai/classify.py` gained a comment;
  `eval/run_eval_v4.py --exp v4_confirm` is the post-hoc check; `tools/dashboard/inspector.py` lists its result as
  V4C. No client file changed (`git diff HEAD -- godot` is empty).
- **Its tests**: five more test functions. `tests/test_workflow.py` has 43 (40 at `4717983`: one replaced, three
  added), `tests/test_expansion_ai_server.py` 10 (9) and `tests/test_eval_datasets_v4.py` 8 (7);
  `tests/test_eval_datasets.py`, `tests/test_expansion_ai.py`, `tests/test_expansion_polish_ai.py` and
  `tests/test_dashboard.py` changed with the same counts.
- **The driver script** (`<scratch>/final_v4_run4.sh`, not committed) is a copy of run 3's with the output folder
  changed and two additions: a power-source line at the start and at the end of `logs/status.txt` (`pmset -g batt`'s
  first line and `pmset -g`'s `lowpowermode`), and the step `confirm_smoke` after `semantic_smoke`
  (`<scratch>/confirm_smoke.sh`, not committed; below).

The second line of `logs/status.txt` (after the power line) gives the code diff against HEAD `4717983` (over
`backend`, `content`, `eval`, `godot`, `tools`, `verification` and `tests`): 16 files changed, 332 insertions, 36
deletions. The 16 include two files that are not code, `tools/dashboard/README.md` and `eval/results/summary_v4.md`;
without them, 14 code files.

## The run

The run order was the one below (`logs/status.txt`), one step after another, run by the driver script in `<scratch>`;
the benchmark and the latency check came last, after every timing-sensitive step. No step was rerun.

| File | Command | Result |
|---|---|---|
| `logs/status.txt` | every step's exit code and time, plus the bundle checks and the power source at the start and the end | every step exit 0; power at the start and the end: `'AC Power';  lowpowermode 0` |
| `logs/build_app.txt` | `tools/build_app.sh` | exit 0 after 55 s (PyInstaller 6.22.3, frozen backend 243M); the app bundles `bge-small-en-v1.5-q8_0.gguf`, `content/index/knowledge.faiss` + `knowledge.json` and faiss-cpu 1.16.1 (`libfaiss.dylib`) in the frozen backend; no Streamlit or Transformers file in it (the four files whose names contain "torch" are faiss's own optional `faiss/contrib` modules); 3.2 GB |
| `logs/load_probe_frozen.txt` | `<scratch>/load_probe.sh 10 build/MysteriousCastle.app/Contents/Resources/backend/castle_backend`: ten starts of this run's frozen backend with the dialogue model and the default semantic retrieval, each stopped about 1 s after the file log reported the model's load or its failure (as in runs 2 and 3) | model loaded 10, load failed 0, console kept the load line 10; `/diagnostics`: retrieval `semantic` ready, dialogue model `ready`, in every start |
| `logs/load_probe_dev.txt` | the same probe on the development backend (`.venv/bin/python -m backend.server`) | model loaded 10, load failed 0, console kept the load line 10 |
| `logs/semantic_smoke.txt` | as in runs 1-3: the frozen backend (`--no-model`) inside the offline test's sandbox profile: negative control, `/new_game`, `/talk`, a lore question to Sir Aldric, `/diagnostics` | PASS: the negative control fails (curl exit 6); `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded`, the bundled embedder (SHA-256 `ec38e8da…`), config `semantic` / `intent`; the turn's retrieve node `mode_used: semantic`, no fallback (20.8 ms) |
| `logs/confirm_smoke.txt` | new in this run: `<scratch>/confirm_smoke.sh build/MysteriousCastle.app/Contents/Resources/backend/castle_backend`: the frozen backend (`--no-model`, so the intents come from the keyword route) inside the offline test's sandbox profile; `/new_game`, `/talk`, then four `/dialogue` and two `/confirm` requests with Sir Aldric (below) | PASS: seven checks, all ok |
| `offline_test_report.txt`, `offline_run_stdout.txt`, `autoplay_log_*.txt`, `logs/offline_test.txt` | `REPORT=… STDOUT_LOG=… tools/offline_test.sh <scratch dir>` | exit 0 after 463 s; PASS: peaceful (226 s), combat (113 s) and vigil (124 s) each reached its ending with outbound network denied and 0 non-loopback endpoints (run 3: 230, 114 and 122 s); 66, 25 and 23 screenshots, 114 in all, every one 1600 × 900 (not committed). `logs/offline_test.txt` is the script's console output, the same text as `offline_test_report.txt` |
| `logs/dafny.txt` | `tools/verify.sh` | 198 verified, 0 errors; the regenerated Python translation is byte-identical (0 files changed) |
| `logs/pytest.txt` | `.venv/bin/python -m pytest -q -p no:cacheprovider` | **1689 passed** in 121.92 s (run 3: 1684; the trust confirmation added five test functions) |
| `logs/godot_check_scripts.txt` | `godot --headless --path godot -s tests/check_scripts.gd` | 37 scripts, 0 failed |
| `logs/godot_test_client.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd` | 329 passed, 0 failed |
| `logs/godot_test_interaction.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd` | 241 passed, 0 failed |
| `logs/godot_test_levels.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd` | **139 passed, 0 failed** (full bake 46.8 ms on one thread, longest frame of the portcullis opening 15.3 ms, main-thread part of the game's bake 13.467 ms) |
| `logs/input_test.txt` | `godot --path godot -- --input-test --shots=<scratch dir>`: real window, real backend and model | **65 passed, 0 failed** (101.6 s), at the first attempt; the stair walk that failed in run 3 reached the upper landing at y=9.00, z=10.1 |
| `logs/visual_probe.txt` | `godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<scratch dir> --label=v4final` | exit 0; 39 poses and 10 door poses; 0 gap pixels in the 28 poses without sky; nine door poses have 0 gap pixels, the tenth (`door_library_half_courtyard`) 4,668, as in runs 1-3. The log has Godot's "ERROR: BUG, indexing did not unpair geometries from light." 70 times, as each of runs 1-3's `logs/visual_probe.txt` has (an engine message; the probe exits 0). The probe images are not committed (they are in `<scratch>`) |
| `logs/codesign.txt`, `logs/status.txt` (end) | `codesign --verify --deep --strict build/MysteriousCastle.app`; the pack checked for test scripts | codesign ok (exit 0, no output, so `logs/codesign.txt` is empty); no test script in the pack |
| `logs/turns.txt` | `.venv/bin/python <scratch>/turn_summary.py` on the backend's turn log (`~/Library/Application Support/MysteriousCastle/logs/dialogue.jsonl`), over the times of the offline test (01:27:45 to 01:35:28) and of the input test (01:38:17 to 01:39:59) recorded by the driver | offline routes: 17 turns (01:28:07 to 01:34:59), 14 semantic, 3 without retrieval, 0 fallbacks to BM25, 11 model lines; retrieval median 7.2 ms, min 3.4, max 18.1 (n=14); classify median 2820 ms, generate median 4551 ms, turn median 8.08 s. Input test: 4 turns (01:38:44 to 01:39:50), 2 semantic, 2 without retrieval, 0 fallbacks; retrieval 6.7 and 20.3 ms; turn median 7.87 s |
| `logs/embed_threads_bench.txt` | `.venv/bin/python <scratch>/embed_bench.py`, as in run 3: the query embedding of bge-small, loaded as `Embedder` loads it, for the first 60 questions of `eval/data/retrieval_v4.jsonl`, with `n_threads_batch` left at its default and set to 4, 2 and 1; first without load, then with four, then with eight `yes > /dev/null` processes running | below; the vectors were identical for every thread count (max \|diff\| 0) |
| `logs/latency_frozen.txt` | `<scratch>/latency_run.sh` with this run's frozen backend, no game running, as in run 3: start it with the dialogue model and the default semantic retrieval, `/new_game`, wait 12 s, `/talk` to Sir Aldric, five `/dialogue` questions, then each turn's retrieval and node times from the backend's turn log; first without load, then with four `yes > /dev/null` processes running | without load: retrieval 9.02, 2.19, 1.98, 1.72 and 1.87 ms, turns 6.466 to 6.922 s; with four CPU burners: 6.5, 4.53, 3.62, 3.26 and 3.4 ms, turns 6.511 to 6.978 s; no `yes` process left afterwards |

Added after the run, as in runs 1-3: `logs/backend_file_log.txt`, the lines this run's backends wrote to their file log
(`~/Library/Application Support/MysteriousCastle/logs/backend.log`) between 01:27:47 and 01:40:00: the three routes of
the exported app, then the input test's development backend. It has four starts; the dialogue model loaded in each
(2.58 s, 0.90 s, 0.62 s, 2.43 s), faiss's "Successfully loaded faiss." is in each, and there are 52 narrator lines
(49 in the routes, 3 in the input test).

## The trust confirmation in this run

`logs/confirm_smoke.txt` is the first check of the trust confirmation in the exported app. It runs without the
dialogue model, so the intents come from the keyword route. Its steps, with Sir Aldric (the player lines are the
inputs of `<scratch>/confirm_smoke.sh`, not committed; the log names the steps, "hello", "steal", "apology 1",
"confirm: Not now", "apology 2" and "confirm: Apologise", and records each one's intent, applied action, confirmation,
line and flags):

| Step | Intent | Applied | Confirmation offered | Sir Aldric's line | `key_stolen` / `aldric_offended` / `knight_trust` after it |
|---|---|---|---|---|---|
| "Hello, Sir Aldric." | `greeting` | nothing | none | "Halt, stranger. Few come to Castle Morvane since the Hollow Night. State your business." | no / no / no |
| "I grab the key from your belt!" | `steal` | `steal_key` | none | "Thief! You have the key, but you have lost my trust - and you will feel my gauntlet for it." | yes / yes / no |
| "I am sorry I took your key, Sir Aldric." | `apologize` | nothing | `forgive_player`: "Apologise to Sir Aldric for snatching his key? He would forgive you and trust you again." / "Apologise" / "Not now" | "You took my key by force, and now you would make amends? Say it plainly, and I will hear it." | yes / yes / no |
| `POST /confirm`, accept false ("Not now") | | nothing | none | "As you wish. What lies between us stays as it is." | yes / yes / no |
| the same apology again | `apologize` | nothing | `forgive_player`, the same question and buttons | the same line | yes / yes / no |
| `POST /confirm`, accept true ("Apologise") | `apologize` | `forgive_player` | none | "An apology, honestly given. I forgive you, and my trust returns." | yes / no / yes |

The seven checks (the theft is applied; the first apology is offered, not applied; trust unchanged while asked; "Not
now" changes nothing; the second apology is offered again; "Apologise" applies it; trust restored, offence cleared) were
all ok: `CONFIRM_SMOKE PASS`. pytest's server test of the same feature
(`test_an_apology_after_the_theft_is_confirmed_through_the_same_route`, among the 1689) also runs the backend without
the model, but on the development backend and with the theft played directly on the engine; here the theft, too, went
through `/dialogue`, in the frozen backend. None of the three routes takes the key by force, so none of them was
offered the trust confirmation: the backend confirmations in their autoplay logs are the three verdicts (forgive,
condemn, enlist), one per route, each accepted. The client's confirmation menu is unchanged and generic
(`godot/tests/test_client.gd` covers it with a verdict).

## Fix A in this run: the console residual

Defect A (two model loads at once) and fix A (`LLAMA_LOAD_LOCK`) are described in run 2's README
(`docs/runs/v4_final_run2/`). In both load probes of this run the model loaded, no load failed and the console kept the
load line in all ten starts. What the lock does not change (unchanged from v3, TEST_REPORT.md: "a line logged *while* a
model is loading still reaches only the file log", because the suppression itself is llama-cpp-python's) shows in this
run's console copies against `logs/backend_file_log.txt`:

- The offline console (`offline_run_stdout.txt`) has all 49 narrator lines of the file log for the three route starts
  (46 area introductions and 3 epilogue framings); 7 of them are written into the middle of a Godot output line, as
  both processes write to the same stdout capture. It lacks faiss's "Successfully loaded faiss." in all three route
  starts, and the peaceful route's model-load line ("model Qwen_Qwen3.5-4B-Q4_K_M.gguf loaded in 2.58s", 01:27:49, the
  first of the three route starts); the combat and vigil consoles have their load lines (0.90 s, 0.62 s).
- The input test's console (`logs/input_test.txt`) has both its faiss line and its load line (2.43 s), and its 3
  narrator lines.

This is the residual already documented: run 2's peaceful route lost its load line the same way
(`docs/runs/v4_final_run2/offline_run_stdout.txt`); run 3 happened to keep all four load lines.

## Fix B in this run: benchmark and latency

`logs/embed_threads_bench.txt`, median / p95 / max in ms over the 60 questions (run 3's table is in its README):

| `n_threads_batch` | Without load | Four CPU burners | Eight CPU burners |
|---|---|---|---|
| default (10) | 2.1 / 3.7 / 6.3 | 17.8 / 51.2 / 337.3 | 25.0 / 357.5 / 4033.5 |
| 4 (the fix) | 1.9 / 2.3 / 2.7 | 4.5 / 8.1 / 47.3 | 4.6 / 6.0 / 16.0 |
| 2 | 3.1 / 3.8 / 4.0 | 6.6 / 10.5 / 22.1 | 8.4 / 15.2 / 21.1 |
| 1 | 5.6 / 6.8 / 7.1 | 6.2 / 10.9 / 11.8 | 8.9 / 14.3 / 15.2 |

Retrieval per semantic turn in the game, from each run's `logs/turns.txt`:

| | Run 3 (`4717983`) | Run 4 (this commit) |
|---|---|---|
| Offline routes, retrieval median (min–max), n=14 | 7.8 ms (3.4–17.8) | 7.2 ms (3.4–18.1) |
| Offline routes, classify / generate median | 3203 / 4414 ms | 2820 / 4551 ms |
| Offline routes, turn median | 7.99 s | 8.08 s |
| Input test, retrieval of its two semantic turns | 7.1 and 14.0 ms | 6.7 and 20.3 ms |
| Input test, turn median | 8.08 s | 7.87 s |

## Power state

The Mac was on AC power from 2026-12-09 00:32:37 (`docs/runs/v4_confirm_timing/power_source_transitions.txt`, its last
line, "2026-12-09 00:32:37 AC"), and `logs/status.txt` gives `'AC Power';  lowpowermode 0` at the run's start and at
its end. The run's dialogue turns (`logs/turns.txt`) were at 01:28:07–01:34:59 (offline routes) and 01:38:44–01:39:50
(input test). The AC timing control (`docs/runs/v4_confirm_timing/timing_ac.json`) ran before this run, at
01:21:42–01:25:21, on the same AC period.

## Not kept

- The screenshots of the three routes (114) and of the input test, and the visual probe's images, stayed in
  `<scratch>` and are not committed (the game's visuals did not change in v4; the v3 set is in `docs/screenshots/`).
- The data folders of `load_probe.sh`, `latency_run.sh` and `confirm_smoke.sh` (each start's file log and console)
  are deleted by those scripts when they end.
- The driver script and the probe, smoke, benchmark, latency and summary scripts are in `<scratch>` and are not
  committed.
