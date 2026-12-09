# v4 final verification logs, run 3 (the code of commit `4717983`: fixes A and B)

**Run 3 of four, the final run of the code of commit `4717983`.** This folder is the third of the four final runs of v4
and the last of the three on 2026-12-08 (run 4 on 2026-12-09; same machine). It was run on run 2's tree (`docs/runs/v4_final_run2/`: run 1's tree plus fix A) plus
fix B with its test. Up to `4717983`, only documentation changed after this run: no code, test, content or
build-script file in that commit is newer than this folder's `logs/build_app.txt`. The trust confirmation added after
`4717983` (ARCHITECTURE.md §12.3, `docs/runs/v4_confirm_timing/`) changes backend, content, eval, test and tool
files; this run did not test it. Run 4 (`docs/runs/v4_final_run4/`, 2026-12-09) is the run of this commit's code,
the trust confirmation included. Run 1 (`docs/runs/v4_final/`, before both fixes) and run 2 (before fix B)
are kept as the record of those trees. Both defects are described in DEVELOPMENT_LOG.md 11.8. `$HOME` is written as
`~`, and the session's temporary scratch folder (where the screenshots, the driver script and the probe, benchmark
and latency scripts are; none of them is committed) as `<scratch>`.

## What changed since run 2

- **Defect B.** The backend's turn log records, for every semantic dialogue turn, `retrieval_ms` (the retrieve node:
  the gate, the query embedding and the FAISS search). In run 1 it was 746.9 to 1643.3 ms in the routes (median
  930.8 ms, n=14) and 766.6 and 1077.5 ms in the input test (`docs/runs/v4_final/logs/turns.txt`); in run 2, 559.3 to
  1194.9 ms (median 857.4 ms, n=14) and 827.7 and 1016.6 ms (`docs/runs/v4_final_run2/logs/turns.txt`). Without
  the game, run 2's frozen backend took 1.96 to 11.31 ms for five questions; with four `yes > /dev/null` processes
  running, 1289.06, 100.78, 981.71 and 9.64 ms (`docs/runs/v4_final_run2/logs/latency_frozen_before_thread_fix.txt`).
  Embedding a query is a batch decode, and llama-cpp-python's default `n_threads_batch` is
  `multiprocessing.cpu_count()` (10 on the M4: 4 performance and 6 efficiency cores); `Embedder` set only `n_threads`
  (4). The batch threads meet at a barrier after each operation, so one busy core stalls all of them.
- **Fix B**: `Embedder` passes `n_threads_batch=n_threads` (4) (`backend/ai/embeddings.py`, with a comment).
- **Its test** (`tests/test_semantic_retrieval.py`): `test_the_embedder_uses_its_own_thread_count_for_batches_too`.
  The file now has 31 test functions (28 at `07cd704`, 2 added for fix A, 1 for fix B).

The first line of `logs/status.txt` gives the code diff against HEAD `07cd704` (over `backend`, `content`, `eval`,
`godot`, `tools`, `verification` and `tests`): 22 files changed, 586 insertions, 73 deletions (run 2: 22 files, 561
insertions, 73 deletions).

## The run

The run order was the one below (`logs/status.txt`), one step after another, run by a driver script in `<scratch>`;
the benchmark and the latency check came last, after every timing-sensitive step, and the three input-test reruns
after the driver had ended.

| File | Command | Result |
|---|---|---|
| `logs/status.txt` | every step's exit code and time, plus the bundle checks; the reruns' exit codes appended at the end | every step exit 0 except `input_test` (exit 1, below); the three reruns exit 0 |
| `logs/build_app.txt` | `tools/build_app.sh` | exit 0 after 54 s (PyInstaller 6.22.3, frozen backend 243M); the app bundles `bge-small-en-v1.5-q8_0.gguf`, `content/index/knowledge.faiss` + `knowledge.json` and faiss-cpu 1.16.1 (`libfaiss.dylib`) in the frozen backend; no Streamlit or Transformers file in it (the four files whose names contain "torch" are faiss's own optional `faiss/contrib` modules); 3.2 GB |
| `logs/load_probe_frozen.txt` | `<scratch>/load_probe.sh 10 build/MysteriousCastle.app/Contents/Resources/backend/castle_backend`: ten starts of this run's frozen backend with the dialogue model and the default semantic retrieval, each stopped about 1 s after the file log reported the model's load or its failure (as in run 2) | model loaded 10, load failed 0, console kept the load line 10; `/diagnostics`: retrieval `semantic` ready, dialogue model `ready`, in every start |
| `logs/load_probe_dev.txt` | the same probe on the development backend (`.venv/bin/python -m backend.server`) | model loaded 10, load failed 0, console kept the load line 10 |
| `logs/semantic_smoke.txt` | as in run 1: the frozen backend (`--no-model`) inside the offline test's sandbox profile: negative control, `/new_game`, `/talk`, a lore question to Sir Aldric, `/diagnostics` | PASS: the negative control fails (curl exit 6); `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded`, the bundled embedder (SHA-256 `ec38e8da…`), config `semantic` / `intent`; the turn's retrieve node `mode_used: semantic`, no fallback (9.78 ms) |
| `offline_test_report.txt`, `offline_run_stdout.txt`, `autoplay_log_*.txt`, `logs/offline_test.txt` | `REPORT=… STDOUT_LOG=… tools/offline_test.sh <scratch dir>` | exit 0 after 469 s; PASS: peaceful (230 s), combat (114 s) and vigil (122 s) each reached its ending with outbound network denied and 0 non-loopback endpoints; 66, 25 and 23 screenshots, 114 in all, every one 1600 × 900 (not committed). `logs/offline_test.txt` is the script's console output, the same text as `offline_test_report.txt` |
| `logs/dafny.txt` | `tools/verify.sh` | 198 verified, 0 errors; the regenerated Python translation is byte-identical (0 files changed) |
| `logs/pytest.txt` | `.venv/bin/python -m pytest -q -p no:cacheprovider` | 1684 passed in 125.17 s (run 2: 1683; the new test is fix B's) |
| `logs/godot_check_scripts.txt` | `godot --headless --path godot -s tests/check_scripts.gd` | 37 scripts, 0 failed |
| `logs/godot_test_client.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd` | 329 passed, 0 failed |
| `logs/godot_test_interaction.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd` | 241 passed, 0 failed |
| `logs/godot_test_levels.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd` | 139 passed, 0 failed (reference bake 42.6 ms on one thread, longest frame of the portcullis opening 14.1 ms, main-thread part of the game's bake 12.868 ms) |
| `logs/input_test.txt` | `godot --path godot -- --input-test --shots=<scratch dir>`: real window, real backend and model | **64 passed, 1 failed**: "FAIL W climbs the second flight to the upper landing at 9 m (y=6.88, z=15.8)" (below) |
| `logs/visual_probe.txt` | `godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<scratch dir> --label=v4final` | 39 poses and 10 door poses; 0 gap pixels in the 28 poses without sky; nine door poses have 0 gap pixels, the tenth (`door_library_half_courtyard`) 4,668, as in runs 1 and 2; the probe images are not committed (they are in `<scratch>`) |
| `logs/codesign.txt`, `logs/status.txt` (end) | `codesign --verify --deep --strict build/MysteriousCastle.app`; the pack checked for test scripts | codesign ok (exit 0, no output, so `logs/codesign.txt` is empty); no test script in the pack |
| `logs/turns.txt` | `.venv/bin/python <scratch>/turn_summary.py` on the backend's turn log (`~/Library/Application Support/MysteriousCastle/logs/dialogue.jsonl`), over the times of the offline test (18:20:19 to 18:28:08) and of the input test (18:30:59 to 18:32:46) recorded by the driver | offline routes: 17 turns, 14 semantic, 3 without retrieval, 0 fallbacks to BM25, 11 model lines; retrieval median 7.8 ms, min 3.4, max 17.8 (n=14); classify median 3203 ms, generate median 4414 ms, turn median 7.99 s. Input test: 4 turns, 2 semantic, 2 without retrieval, 0 fallbacks; retrieval 7.1 and 14.0 ms; turn median 8.08 s |
| `logs/embed_threads_bench.txt` | `.venv/bin/python <scratch>/embed_bench.py`: the query embedding of bge-small, loaded as `Embedder` loads it (`n_ctx` 512, on the CPU; `n_threads` 4, or the batch thread count when that is smaller), for the first 60 questions of `eval/data/retrieval_v4.jsonl` (E12's dataset), with `n_threads_batch` left at its default and set to 4, 2 and 1; median, p95 and max time, and the largest difference of the vectors from the default configuration's. First without load, then with four, then with eight `yes > /dev/null` processes running | below; the vectors were identical for every thread count (max \|diff\| 0) |
| `logs/latency_frozen.txt` | `<scratch>/latency_run.sh` with this run's frozen backend, no game running, as in run 2's `latency_frozen_before_thread_fix.txt`: start it with the dialogue model and the default semantic retrieval, `/new_game`, wait 12 s, `/talk` to Sir Aldric, five `/dialogue` questions (`latency_probe.py`), then each turn's retrieval and node times from the backend's turn log (`turnlog.py`); first without load, then with four `yes > /dev/null` processes running | without load: 5.76, 2.55, 1.89, 1.74 and 2.75 ms; with four CPU burners: 5.77, 5.98, 5.57, 3.74 and 3.47 ms; no `yes` process left afterwards |
| `logs/input_test_rerun1-3.txt` | `<scratch>/input_reruns.sh`: the input test's command three more times, one after another, after the driver had ended | 65 passed, 0 failed each time (exit 0 after 110 s, 161 s and 131 s) |

Added after the run: `logs/backend_file_log.txt`, the lines this run's backends wrote to their file log
(`~/Library/Application Support/MysteriousCastle/logs/backend.log`) between 18:20:19 and 18:32:46: the three routes of
the exported app, then the input test's development backend. It has four starts; the dialogue model loaded in each
(2.50 s, 0.76 s, 0.55 s, 2.32 s), faiss's "Successfully loaded faiss." is in each, and there are 52 narrator lines.

## The input test's failure

The failed check walks the player with W for up to 6 s, until z < 10.4 (`stair_walk` in `godot/tests/input_test.gd`).
This time the walk timed out halfway up the second flight (y=6.88, z=15.8), where run 1, run 2 and v3 reached the
upper landing at y=9.00, z=10.1 (`docs/runs/v4_final/logs/input_test.txt`,
`docs/runs/v4_final_run2/logs/input_test.txt`, `docs/runs/v3_final/logs/input_test.txt`). The screenshot taken right
after it (`input_10_east_stair_upper_landing`, in `<scratch>`) shows the player in the middle of the clear stair, not
caught on anything; the next steps passed (through the archway onto Level II, and back down both flights). The cause
was not established. No client file changed in v4 (`git diff 24b01c3 -- godot` is empty), and the test was not
changed. The three reruns (`logs/input_test_rerun1-3.txt`) passed 65 of 65 each, and reached the upper landing at
y=9.00, z=10.1 each time.

The power source changed during the reruns (found afterwards; `docs/runs/v4_confirm_timing/`, whose
`power_source_transitions.txt` lists the switches). This run's routes and first input test ran on AC power (AC from
15:32:38 to 18:38:17). The Mac switched to battery at 18:38:17, during rerun 1: after its three turns with Sir Aldric
and a few seconds before its last dialogue turn (the Hollow Knight's, which the backend's turn log,
`~/Library/Application Support/MysteriousCastle/logs/dialogue.jsonl`, records as ending at 18:38:33 after 12.8 s).
Reruns 2 and 3 ran on battery, for which macOS Low Power Mode is set (`lowpowermode_by_source.txt` in the same
folder). In the turn log the input test's dialogue turns on AC took 7.2–9.1 s (`logs/turns.txt`); rerun 1's
(18:37:21–18:38:33) 7.8–8.9 s and then 12.8 s for the last; reruns 2 (18:39:22–18:41:14) and 3
(18:41:59–18:43:25) 11.0–15.2 s. All three still passed 65 of 65; this changes no result.

## Fix B: benchmark and latency

`logs/embed_threads_bench.txt`, median / p95 / max in ms over the 60 questions:

| `n_threads_batch` | Without load | Four CPU burners | Eight CPU burners |
|---|---|---|---|
| default (10) | 2.1 / 3.6 / 22.5 | 22.7 / 153.8 / 237.9 | 23.0 / 262.5 / 3832.9 |
| 4 (the fix) | 1.9 / 2.2 / 2.7 | 4.7 / 5.6 / 6.5 | 4.6 / 7.6 / 11.6 |
| 2 | 3.1 / 3.8 / 4.1 | 7.8 / 10.3 / 10.5 | 8.3 / 10.1 / 13.1 |
| 1 | 5.7 / 6.7 / 7.0 | 6.0 / 11.6 / 12.7 | 8.0 / 14.0 / 16.5 |

The vectors were the same for every thread count, so the stored index and the quality figures of E12 and E13 stand;
`tools/build_index.py --check` after the fix reported "OK: 140 vectors x 384 match the knowledge base and
bge-small-en-v1.5-q8_0.gguf (max difference from a rebuild 0.0e+00)" (that output is not kept in this folder).
E12's latency figures (3.93 ms at the median inside a turn, EVALUATION.md §6.13) were measured by the harness with no
game running. The benchmark shows that the default batch threads give a tail of E12's size under load, which is
consistent with E12's slow turns, but it is not established as their cause.

Retrieval per semantic turn in the game, from each run's `logs/turns.txt`:

| | Run 1 (before A and B) | Run 2 (A) | Run 3 (A and B) |
|---|---|---|---|
| Offline routes, retrieval median (min–max), n=14 | 930.8 ms (746.9–1643.3) | 857.4 ms (559.3–1194.9) | 7.8 ms (3.4–17.8) |
| Offline routes, classify / generate median | 2860 / 4446 ms | 2850 / 4392 ms | 3203 / 4414 ms |
| Offline routes, turn median | 9.34 s | 8.97 s | 7.99 s |
| Input test, retrieval of its two semantic turns | 766.6 and 1077.5 ms | 827.7 and 1016.6 ms | 7.1 and 14.0 ms |
| Input test, turn median | 8.40 s | 8.86 s | 8.08 s |

On the frozen backend without the game, five questions took 1.96 to 11.31 ms in run 2 and 1.74 to 5.76 ms in run 3
without load; with four CPU burners, up to 1289.06 ms in run 2 and 3.47 to 5.98 ms in run 3
(`docs/runs/v4_final_run2/logs/latency_frozen_before_thread_fix.txt`, `logs/latency_frozen.txt`).

## Fix A in this run

Defect A (two model loads at once) and fix A (`LLAMA_LOAD_LOCK`), with the probes before and after the fix, are
described in run 2's README (`docs/runs/v4_final_run2/`). In both load probes of this run (above) the model loaded,
no load failed and the console kept the load line in all ten starts; in run 2 the development probe's console kept it
in 9 of 10. What the lock does not change (unchanged from v3): a line logged *while* a model is loading still reaches
only the file log, because the suppression itself is llama-cpp-python's. In this run's console copies
(`offline_run_stdout.txt`, `logs/input_test.txt`) the dialogue model's "loaded in" line is there in all four starts,
while faiss's "Successfully loaded faiss.", which the file log has in each start between the model's "(loading)" and
"loaded in" lines, is in none. After the loads the console carried on: 49 narrator lines in `offline_run_stdout.txt`
and 3 in `logs/input_test.txt`, the 52 of the file log.

## Not kept

- The screenshots of the three routes (114), of the input test and of its three reruns, and the visual probe's images,
  stayed in `<scratch>` and are not committed (the game's visuals did not change in v4; the v3 set is in
  `docs/screenshots/`).
- The data folders of `load_probe.sh` and `latency_run.sh` (each start's file log and console) are deleted by those
  scripts when they end.
- The driver script, the reruns script and the probe, benchmark, latency and summary scripts are in `<scratch>` and
  are not committed.
