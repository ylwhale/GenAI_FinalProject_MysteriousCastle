# v4 final verification logs, run 2 (fix A: one model load at a time)

**Run 2 of four, on the tree with fix A but not fix B.** This folder is the second of the four final runs of v4
(runs 1-3 on 2026-12-08, run 4, `docs/runs/v4_final_run4/`, on 2026-12-09; same machine). It was run on run 1's tree (`docs/runs/v4_final/`) plus fix A with its two tests
and the section pointer below. For the code of commit `4717983` it is superseded by run 3 (`docs/runs/v4_final_run3/`), which
adds fix B. Both defects are described in DEVELOPMENT_LOG.md 11.8. `$HOME` is written as `~`, and the session's
temporary scratch folder (where the screenshots, the driver script and the probe scripts are; none of them is
committed) as `<scratch>`.

## What changed since run 1

- **Defect A.** `Backend.start` (`backend/server.py`) starts the dialogue model's load (`llm-loader` thread) and,
  because v4 made `semantic` the default, the embedding model and the FAISS index (`semantic-index` thread) at the
  same moment. llama-cpp-python's `Llama.__init__` wraps the load in `llama_cpp._utils.suppress_stdout_stderr`, which
  `dup`s the process-wide file descriptors 1 and 2, points them at `/dev/null` and restores them afterwards; that is
  not thread-safe. Two overlapping loads can leave stdout and stderr on `/dev/null` for the rest of the process (the
  console log is lost; the file log is not), or fail the dialogue model's load with
  `OSError: [Errno 9] Bad file descriptor`, after which its status is `error` and the game uses the scripted lines for
  the whole session. In run 1 the console logs stopped at faiss's lines in all four backend starts, while the dialogue
  model loaded in all four (`docs/runs/v4_final/logs/backend_file_log.txt`).
- **Fix A, `LLAMA_LOAD_LOCK`**: a `threading.Lock` in `backend/ai/llm.py`, held around every `Llama(...)` construction
  in the backend (`LocalLLM._load` and `embeddings.Embedder.__init__`). The load timers start after the lock is
  acquired, so `load_seconds` still measures the load.
- **Its tests** (`tests/test_semantic_retrieval.py`):
  `test_the_dialogue_and_embedding_models_never_load_at_the_same_time` (a stand-in `llama_cpp` whose load takes
  200 ms; both loads in two threads; at most one at a time) and its control
  `test_the_overlap_check_sees_an_overlap_without_the_lock` (the lock replaced by a no-op: the two loads overlap).
- **The section pointer** that `eval/run_eval_v4.py --report` writes into the header of `eval/results/summary_v4.md`:
  "§6.13-§6.15" became "§6.13-§6.16", in the script and in the file.

The first line of `logs/status.txt` gives the code diff against HEAD `07cd704` (over `backend`, `content`, `eval`,
`godot`, `tools`, `verification` and `tests`): 22 files changed, 561 insertions, 73 deletions (run 1: 21 files, 476
insertions, 65 deletions).

## The run

The run order was the one below (`logs/status.txt`), one step after another, run by a driver script in `<scratch>`.

| File | Command | Result |
|---|---|---|
| `logs/status.txt` | every step's exit code and time, plus the bundle checks | every step exit 0 |
| `logs/build_app.txt` | `tools/build_app.sh` | exit 0 after 52 s (PyInstaller 6.22.3, frozen backend 243M); the app bundles `bge-small-en-v1.5-q8_0.gguf`, `content/index/knowledge.faiss` + `knowledge.json` and faiss-cpu 1.16.1 (`libfaiss.dylib`) in the frozen backend; no Streamlit or Transformers file in it (the four files whose names contain "torch" are faiss's own optional `faiss/contrib` modules); 3.2 GB |
| `logs/load_probe_frozen.txt` | `<scratch>/load_probe.sh 10 build/MysteriousCastle.app/Contents/Resources/backend/castle_backend`: ten starts of this run's frozen backend with the dialogue model and the default semantic retrieval, each stopped about 1 s after the file log reported the model's load or its failure; per start, the file log's "loaded in" and "load failed" lines, the console's "loaded in" line and `/diagnostics` | model loaded 10, load failed 0, console kept the load line 10; `/diagnostics`: retrieval `semantic` ready, dialogue model `ready`, in every start |
| `logs/load_probe_dev.txt` | the same probe on the development backend (`.venv/bin/python -m backend.server`) | model loaded 10, load failed 0, console kept the load line 9: the console of start 3 lacks the "loaded in" line. The probe deletes its data folders when it ends, so the two logs of that start were not kept, and why the line was lost was not established |
| `logs/semantic_smoke.txt` | as in run 1: the frozen backend (`--no-model`) inside the offline test's sandbox profile: negative control, `/new_game`, `/talk`, a lore question to Sir Aldric, `/diagnostics` | PASS: the negative control fails (curl exit 6); `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded`, the bundled embedder (SHA-256 `ec38e8da…`), config `semantic` / `intent`; the turn's retrieve node `mode_used: semantic`, no fallback (12.51 ms) |
| `offline_test_report.txt`, `offline_run_stdout.txt`, `autoplay_log_*.txt`, `logs/offline_test.txt` | `REPORT=… STDOUT_LOG=… tools/offline_test.sh <scratch dir>` | exit 0 after 485 s; PASS: peaceful (233 s), combat (121 s) and vigil (129 s) each reached its ending with outbound network denied and 0 non-loopback endpoints; 66, 25 and 23 screenshots, 114 in all, every one 1600 × 900 (not committed). `logs/offline_test.txt` is the script's console output, the same text as `offline_test_report.txt` |
| `logs/dafny.txt` | `tools/verify.sh` | 198 verified, 0 errors; the regenerated Python translation is byte-identical (0 files changed) |
| `logs/pytest.txt` | `.venv/bin/python -m pytest -q -p no:cacheprovider` | 1683 passed in 128.54 s (run 1: 1681; the two new tests are fix A's) |
| `logs/godot_check_scripts.txt` | `godot --headless --path godot -s tests/check_scripts.gd` | 37 scripts, 0 failed |
| `logs/godot_test_client.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd` | 329 passed, 0 failed |
| `logs/godot_test_interaction.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd` | 241 passed, 0 failed |
| `logs/godot_test_levels.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd` | 139 passed, 0 failed at the first attempt (reference bake 47.5 ms on one thread, longest frame of the portcullis opening 12.9 ms, main-thread part of the game's bake 11.842 ms). This is the suite whose frame-timing check failed once in run 1 |
| `logs/input_test.txt` | `godot --path godot -- --input-test --shots=<scratch dir>`: real window, real backend and model | 65 passed, 0 failed (104.2 s) |
| `logs/visual_probe.txt` | `godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<scratch dir> --label=v4final` | 39 poses and 10 door poses; 0 gap pixels in the 28 poses without sky; nine door poses have 0 gap pixels, the tenth (`door_library_half_courtyard`) 4,668, as in run 1; the probe images are not kept |
| `logs/codesign.txt`, `logs/status.txt` (end) | `codesign --verify --deep --strict build/MysteriousCastle.app`; the pack checked for test scripts | codesign ok (exit 0, no output, so `logs/codesign.txt` is empty); no test script in the pack |

Not steps of the run order above: the evidence for defects A and B, and two logs taken from the backend's own logs
after the run. The three probes and the latency check were run by scripts in `<scratch>` whose source is not
committed; what each does is given here and, where it has one, in the log's own header.

| File | Command | Result |
|---|---|---|
| `logs/load_probe_dev_before_fix.txt` | before fix A and before this run (17:45, its header): the development backend on the tree without `LLAMA_LOAD_LOCK`, five starts with the dialogue model and the default semantic retrieval, each stopped about 1 s after the file log reported the model's load (or after 20 s) | model loaded 3, load failed 2 (`OSError: [Errno 9] Bad file descriptor`), console kept the load line 1; the file log and traceback of the failed start 3 are included |
| `logs/load_probe_frozen_before_fix.txt` | without fix A, before this run: ten standalone starts of run 1's frozen backend (built without the lock), before this run's build replaced it, with the same output format as `logs/load_probe_frozen.txt`; the driver copied the log into this folder | model loaded 3, load failed 7 (`/diagnostics`: dialogue model `error`, `OSError: [Errno 9] Bad file descriptor`), console kept the load line 3 |
| `logs/load_probe2_dev_after_fix.txt` | after the run, before fix B: `<scratch>/load_probe2.sh 20 .venv/bin/python -m backend.server`: as `load_probe.sh` on the development backend with fix A, but each start is stopped through `POST /shutdown`, so its last line ("castle.server INFO backend stopped", logged after the server loop returns) shows whether the console still works at the end | model loaded 20, load failed 0, console kept the load line 20, console still printed "backend stopped" at the end 20 |
| `logs/latency_frozen_before_thread_fix.txt` | after the run: `<scratch>/latency_run.sh` with this run's frozen backend (fix A, the default batch threads), no game running: start it with the dialogue model and the default semantic retrieval, `/new_game`, wait 12 s, `/talk` to Sir Aldric, five `/dialogue` questions (`latency_probe.py`), then each turn's retrieval and node times from the backend's turn log (`turnlog.py`); first without load, then with four `yes > /dev/null` processes running | without load: 11.31, 3.99, 2.82, 3.81 and 1.96 ms; with four CPU burners: 1289.06, 100.78, 981.71 and 9.64 ms for the four semantic turns (the second question, a greeting, used no retrieval) |
| `logs/backend_file_log.txt` | added after the run: the lines this run's backends wrote to their file log (`~/Library/Application Support/MysteriousCastle/logs/backend.log`) between 17:45 and 18:10: the three routes of the exported app, then the input test's development backend | four starts; the dialogue model loaded in each (2.51 s, 0.63 s, 0.55 s, 2.27 s); faiss's "Successfully loaded faiss." in each; 52 narrator lines |
| `logs/turns.txt` | added after the run: `<scratch>/turn_summary.py` on the backend's turn log (`<data dir>/logs/dialogue.jsonl`), over the times of the offline test and of the input test | offline routes: 17 turns, 14 semantic, 3 without retrieval, 0 fallbacks to BM25, 11 model lines; retrieval median 857.4 ms, min 559.3, max 1194.9 (n=14); classify median 2850 ms, generate median 4392 ms, turn median 8.97 s. Input test: 4 turns, 2 semantic, 2 without retrieval, 0 fallbacks; retrieval 1016.6 and 827.7 ms |

## Load probes and latency

The load race, before and after fix A (each log's `TOTAL` line):

| Log | Backend | Starts | Model loaded | Load failed | Console kept the load line |
|---|---|---|---|---|---|
| `load_probe_dev_before_fix.txt` | development, without the lock | 5 | 3 | 2 | 1 |
| `load_probe_frozen_before_fix.txt` | run 1's frozen backend | 10 | 3 | 7 | 3 |
| `load_probe_frozen.txt` | this run's frozen backend | 10 | 10 | 0 | 10 |
| `load_probe_dev.txt` | development, with the lock | 10 | 10 | 0 | 9 |
| `load_probe2_dev_after_fix.txt` | development, with the lock, stopped through `POST /shutdown` | 20 | 20 | 0 | 20 (console alive at the end: 20) |

The game's client starts the same backend, so the build of run 1 could lose its dialogue model at start; run 1's
four starts happened not to. With the lock, no load failed in 40 starts.

What the lock does not change (unchanged from v3): a line logged *while* a model is loading still reaches only the file
log, because the suppression itself is llama-cpp-python's. In this run's console copies (`offline_run_stdout.txt`,
`logs/input_test.txt`), faiss's "Successfully loaded faiss." is missing in all four starts and the dialogue model's
"loaded in" line in the peaceful route, while `logs/backend_file_log.txt` has them; after the loads the console
carried on (49 narrator lines in `offline_run_stdout.txt` and 3 in `logs/input_test.txt`, the 52 of the file log).

Defect B is still in this run: the turn log gives 559.3 to 1194.9 ms of retrieval per semantic turn of the routes
(`logs/turns.txt`), against 1.96 to 11.31 ms on the same frozen backend without the game and up to 1289.06 ms with
four CPU burners (`logs/latency_frozen_before_thread_fix.txt`). Its cause and fix (the embedder's `n_threads_batch`)
are in run 3's README (`docs/runs/v4_final_run3/`).

## Not kept

- The screenshots of the three routes (114) and of the input test stayed in `<scratch>` and are not committed (the
  game's visuals did not change in v4; the v3 set is in `docs/screenshots/`). The visual probe's images are not kept:
  run 3's probe wrote to the same `<scratch>` folder with the same label and replaced them.
- The data folders of `load_probe.sh`, `load_probe2.sh` and `latency_run.sh` (each start's file log and console) are
  deleted by those scripts when they end.
- The driver script and the probe, latency and summary scripts are in `<scratch>` and are not committed.
