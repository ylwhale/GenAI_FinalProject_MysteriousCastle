# v4 final verification logs, run 1 ("Additional generative-AI techniques")

**Run 1 of four, on the tree before fixes A and B.** This folder is the first of the four final runs of v4 (runs 1-3
on 2026-12-08, run 4, `docs/runs/v4_final_run4/`, on 2026-12-09; same machine). For the code of commit `4717983` it is superseded by run 3 (`docs/runs/v4_final_run3/`: run 2's
tree plus fix B); run 2 (`docs/runs/v4_final_run2/`) is run 1's tree plus the section pointer below and fix A, without
fix B. Both defects were found in this run's own logs afterwards (DEVELOPMENT_LOG.md 11.8). Its results below stand
as the record of this tree, the level-suite failure included.
- Defect A, two model loads at once (fixed by `LLAMA_LOAD_LOCK`, run 2): the backend's lines in the console copies
  (`offline_run_stdout.txt`, `logs/input_test.txt`) stop at faiss's lines in all four backend starts (after
  "Loading faiss." in the three routes, after "Successfully loaded faiss." in the input test), while the file log of
  the same backends has every line, the dialogue model's loads included (2.59 s, 1.02 s, 0.77 s, 2.64 s).
- Defect B, the embedder's batch threads (fixed by `n_threads_batch`, run 3): the turn log (`logs/turns.txt`) records
  746.9 to 1643.3 ms of retrieval for the semantic turns of the routes (median 930.8 ms, n=14), and 766.6 and
  1077.5 ms in the input test.

Two logs were added to `logs/` afterwards, from the backend's own logs; they are not steps of the run order below.
`logs/backend_file_log.txt` holds the lines this run's backends wrote to their file log
(`~/Library/Application Support/MysteriousCastle/logs/backend.log`) between 17:02 and 17:40: the three routes of the
exported app, then the input test's development backend. `logs/turns.txt` lists every dialogue turn of the routes and
of the input test from the backend's turn log (`<data dir>/logs/dialogue.jsonl`), with each turn's retrieval time
and total time, and for the routes and for the input test the median and maximum of the classify and generate nodes.

These are the logs of the first final verification of v4, run on the working tree of that moment: HEAD `07cd704` plus the v4 default change (`workflow.DEFAULT_CONFIG`: retrieval `semantic`, fewshot
`intent`), the harness pins, the post-decision regression check, documentation and the build-script changes
(`tools/build_app.sh` bundles the embedding model; `tools/build_backend.sh` collects faiss and excludes Streamlit,
torch and transformers; `tools/offline_test.sh` takes `REPORT` and `STDOUT_LOG`). This tree was not committed as it
was: after this run, the section pointer that `eval/run_eval_v4.py --report` writes into the header of
`eval/results/summary_v4.md` was changed ("§6.13-§6.15" to "§6.13-§6.16") and fix A was made with its two tests,
and the final run was repeated (run 2); then fix B was made with its test, and the final run was repeated once more
(run 3). `$HOME` is written as `~`, and the session's temporary scratch folder (where the screenshots were
written; they are not committed) as `<scratch>`.
The v3 evidence in `docs/offline_test_report.txt`, `docs/offline_run_stdout.txt`, `docs/screenshots/` and
`docs/runs/v3_final/` is left as it was.

The run order was the one below, one step after another, with nothing else running except where noted.

| File | Command | Result |
|---|---|---|
| `logs/status.txt` | every step's exit code and time, plus the bundle checks | every step exit 0 except `godot_test_levels` (below) |
| `logs/build_app.txt` | `tools/build_app.sh` | exit 0; the app bundles `models/embeddings/bge-small-en-v1.5-q8_0.gguf`, `content/index/knowledge.faiss` + `knowledge.json` and faiss-cpu 1.16.1 (`libfaiss.dylib`) in the frozen backend; no Streamlit or Transformers file in it (the four files whose names contain "torch" are faiss's own optional `faiss/contrib` modules); 3.2 GB |
| `logs/semantic_smoke.txt` | the frozen backend (`Contents/Resources/backend/castle_backend --no-model`) inside the offline test's sandbox profile: negative control, `/new_game`, `/talk`, a lore question to Sir Aldric, `/diagnostics` | PASS: the negative control fails (curl exit 6); `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded`, the bundled embedder (SHA-256 `ec38e8da…`), config `semantic` / `intent`; the turn's retrieve node `mode_used: semantic`, no fallback |
| `offline_test_report.txt`, `offline_run_stdout.txt`, `autoplay_log_*.txt`, `logs/offline_test.txt` | `REPORT=… STDOUT_LOG=… tools/offline_test.sh <scratch dir>` | PASS: peaceful (228 s), combat (117 s) and vigil (131 s) each reached its ending with outbound network denied and 0 non-loopback endpoints; 114 screenshots, all 1600 × 900 (not committed: the game's visuals did not change in v4, and the v3 set is in `docs/screenshots/`). `logs/offline_test.txt` is the script's console output, the same text as `offline_test_report.txt` |
| `logs/retrieval_in_runs.txt` | the backend's own turn log of those runs (`dialogue.jsonl`) | offline routes: 17 dialogue turns, 14 answered by semantic retrieval, 3 without retrieval, 0 fallbacks to BM25; input test: 4 turns, 2 semantic, 2 without retrieval, 0 fallbacks |
| `logs/dafny.txt` | `tools/verify.sh` | 198 verified, 0 errors; the regenerated Python translation is byte-identical |
| `logs/pytest.txt` | `.venv/bin/python -m pytest -q -p no:cacheprovider` | 1681 passed |
| `logs/godot_check_scripts.txt` | `godot --headless --path godot -s tests/check_scripts.gd` | 37 scripts, 0 failed |
| `logs/godot_test_client.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd` | 329 passed, 0 failed |
| `logs/godot_test_interaction.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd` | 241 passed, 0 failed |
| `logs/godot_test_levels.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd` | **138 passed, 1 failed**: the frame-timing check "no frame of the opening stalls for the bake" (`longest < 0.5 × reference`: the longest frame of the portcullis opening 13.7 ms against a 22.7 ms single-thread reference bake, limit 11.35 ms). The cause was not established. |
| `logs/godot_test_levels_rerun1-3.txt` | the same command three more times, nothing else running | 139 passed, 0 failed each time (reference bake 46.3–48.2 ms, longest frame 13.5–16.4 ms). The longest frame was about the same in all four runs; the reference bake it is compared with took half as long in the failing run. The Godot code is unchanged since `4d0170a`, where this suite passed 139/139 (`docs/runs/v3_final/logs/godot_test_levels.txt`), and the test's own comment records that the check failed in 5 of 8 v3 runs before its reference was moved. The test was not changed. |
| `logs/input_test.txt` | `godot --path godot -- --input-test --shots=<scratch dir>`: real window, real backend and model | 65 passed, 0 failed |
| `logs/visual_probe.txt` | `godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<scratch dir> --label=v4final` | 39 poses and 10 door poses; nine door poses have 0 gap pixels, the tenth (`door_library_half_courtyard`) 4,668, the courtyard's open sky, as in v3 (TEST_REPORT.md §3.3); the probe images are not kept |
| `logs/codesign.txt`, `logs/status.txt` (end) | `codesign --verify --deep --strict build/MysteriousCastle.app`; the pack checked for test scripts | codesign ok (exit 0, no output, so `logs/codesign.txt` is empty); no test script in the pack |

An earlier attempt of the same script (build, smoke test, offline routes, Dafny, pytest and codesign all passed)
wrote the Godot logs to a relative path after `cd godot`, so the six Godot steps did not run; the script was fixed
and every step above was run again on the tree described above.
