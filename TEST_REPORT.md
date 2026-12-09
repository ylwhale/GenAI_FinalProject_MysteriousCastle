# TEST REPORT

This report covers v3, "The Curse of Morvane", and the v4 additions to it (below). Every v3
result below comes from a real run on the development machine (Apple M4, 24 GB, macOS 26.6.2,
Godot 4.7.2, Python 3.13.14, Dafny 4.11.0) on 2026-12-07. The code was commit `b88f110` plus five changed files:
* the screenshot fixes in `godot/scripts/autoplay.gd` and `godot/scripts/ui/main_menu.gd`;
* one grep line in `tools/offline_test.sh`;
* the report-only invalid-state correction in `eval/run_eval_v3.py`, with its test in
  `tests/test_eval_datasets.py`.

These five files were then committed together with the logs (`28d0d52`, `4d0170a`). None of
them is in `backend/` or `content/`. The logs are archived in `docs/runs/v3_final/`; its README
gives the run order and the commands. Commands are given here so each result can be
reproduced. Rates and latencies of the language model are in EVALUATION.md, not here.

**v4** ("Additional Generative AI Techniques", DEVELOPMENT_LOG.md Phase 11) adds semantic
retrieval, few-shot prompts, an optional Streamlit inspector and a fine-tuning experiment. Its
new and changed test files, and the runs on the v4 code (each final run in one row), are in §1.2; its
gaps are in §9.3. The final v4 run was made three times on 2026-12-08 and a fourth time on
2026-12-09, on the same machine (Godot 4.7.2, Python 3.13.14, Dafny 4.11.0), each time on a
different tree:
* **Run 1** (`docs/runs/v4_final/`): HEAD `07cd704` plus the v4 default change (`retrieval`
  `semantic`, `fewshot` `intent`), the harness pins, the post-decision regression check, the
  documentation and the build-script changes. Its logs revealed two defects (§9.3): two model
  loads at once at the backend's start (defect A) and a slow query embedding next to the running
  game (defect B). Run 1's tree is therefore not the committed tree.
* **Run 2** (`docs/runs/v4_final_run2/`): run 1's tree plus fix A (`LLAMA_LOAD_LOCK` in
  `backend/ai/llm.py`) and its two tests.
* **Run 3** (`docs/runs/v4_final_run3/`): run 2's tree plus fix B (the embedder's
  `n_threads_batch`, `backend/ai/embeddings.py`) and its test. This is the code committed in
  `4717983`, and run 3 is its final run.
* **Run 4** (`docs/runs/v4_final_run4/`, 2026-12-09, on AC power throughout): HEAD `4717983`
  plus the trust confirmation (its `logs/status.txt`: "code diff vs HEAD: 16 files changed, 332
  insertions(+), 36 deletions(-)", counted over `backend`, `content`, `eval`, `godot`, `tools`,
  `verification` and `tests`; the 16 include `tools/dashboard/README.md` and
  `eval/results/summary_v4.md`, so 14 are code files). This is the code of this commit, and run 4
  is its final run. Its script is run 3's, plus a power-source line at the start and the end of
  `logs/status.txt` and a smoke test of the trust confirmation in the frozen backend
  (`logs/confirm_smoke.txt`, §6).

Until `4717983`, only documentation changed after run 3. The section pointer in the header of
`eval/results/summary_v4.md` (and the line in `eval/run_eval_v4.py` that writes it) was changed
before run 2. The trust confirmation (this commit; ARCHITECTURE.md §12.3, EVALUATION.md
§6.16.3) then changed the dialogue workflow, its fallback lines, the harness pins and the v4
harness (its post-hoc check), the inspector and seven test files; none of the first three final
runs tested it, and run 4 did (§1.2). After run 4 only documentation and the `latency_note` of
`eval/results/v4_confirm_check.json` (and `eval/results/summary_v4.md`, regenerated from it)
changed. The run order of each run is in its `logs/status.txt`, and each folder's README
gives the commands. The v4 results are in the v4 summary (§1) and in the paragraphs marked "v4"
in §2–§7 and §9.3, each figure with its run; the results of runs 1–3 are kept as the record of
their trees. The rest of those sections reports v3, whose evidence files were left as they
were. The acceptance matrix (§8) is v3's.

Before run 1, a first attempt of the same run script (build, smoke test, offline routes, Dafny,
pytest and codesign all passed) wrote the Godot logs to a relative path after `cd godot`, so the
six Godot steps did not run. The script was fixed, and every step was run again on the same tree
(run 1); the first attempt is not reported here.

The v2 results ("The Shadow Beneath", commit `928bb5e`) are kept as history. Each section marks
them "v2" and says where their files are now:
* `docs/runs/v2_final/`: the v2 screenshots, offline report and stdout, moved there from
  `docs/screenshots/` and `docs/` when the v3 runs took over those paths;
* `docs/runs/final_improvements/`, `docs/runs/input_test/` and the `autoplay_log_*` files in
  `docs/runs/`.

## 1. Summary

v4, run 4: the final run of this commit's code (`4717983` plus the trust confirmation),
2026-12-09 (logs in `docs/runs/v4_final_run4/logs/` unless another file is named):

| Check | Result |
|---|---|
| Python tests (pytest) | **1689 passed**, 0 failed, 121.92 s; the log reports no skips (`pytest.txt`; run 3: 1684) |
| Godot: every script loads | 37 scripts, 0 failed (`godot_check_scripts.txt`) |
| Godot client tests (headless) | **329 passed**, 0 failed (`godot_test_client.txt`) |
| Godot: input router, combat, doors, ceilings and camera (headless, §3.2) | **241 passed**, 0 failed (`godot_test_interaction.txt`) |
| Godot: the three storeys (headless) | **139 passed**, 0 failed (reference bake 46.8 ms, longest frame of the opening 15.3 ms, main-thread part of the game's bake 13.467 ms; `godot_test_levels.txt`) |
| Windowed input test (real window, synthesized OS events, real model) | **65 passed**, 0 failed, 101.6 s, the first time; no rerun (`input_test.txt`) |
| Visual probe, 39 poses and 10 door poses (§3.3) | no gap pixels in any pose where no sky is expected (0 of 28); door poses as in runs 1 and 3 (nine with 0 gap pixels, `door_library_half_courtyard` 4 668); GPU 5.42–7.91 ms per frame; up to 2 279 draw calls (`visual_probe.txt`) |
| Dafny proofs | **198 verified, 0 errors**, 21 s; the regenerated Python translation is byte-identical (`dafny.txt`, `status.txt`) |
| The dialogue model's load at start (fix A, §9.3) | the frozen backend, 10 starts: the model loaded 10 times, failed 0 times, and the console kept its load line 10 times (`load_probe_frozen.txt`); the development backend, 10 starts: 10 / 0 / 10 (`load_probe_dev.txt`) |
| The frozen backend in the offline sandbox, semantic retrieval (§6) | **PASS**: the negative control fails; `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded` and the bundled embedding model; the turn's retrieve node used `semantic`, with no fallback (20.8 ms; `semantic_smoke.txt`) |
| The frozen backend in the offline sandbox, the trust confirmation (§6; new in run 4) | **PASS**, 7 of 7 checks (`confirm_smoke.txt`): after the theft the apology is offered for confirmation, not applied; "Not now" changes nothing; the apology is offered again; "Apologise" applies `forgive_player` (`aldric_offended` cleared, `knight_trust` set). The first check of the trust confirmation in the exported app's frozen backend (keyword route, `--no-model`) |
| Exported app, three routes, network denied (§5, §6) | **PASS** with the v4 defaults: peaceful → `peaceful_victory` (226 s), combat → `combat_victory` (113 s), vigil → `eternal_guardian` (124 s); 0 autoplay failures; 0 non-loopback endpoints; 114 screenshots (66, 25, 23), all 1600 × 900, not committed (`docs/runs/v4_final_run4/offline_test_report.txt`; sizes in `status.txt`) |
| Retrieval inside those routes | 17 dialogue turns: 14 with semantic retrieval, 3 without retrieval, 0 fallbacks to BM25; the retrieve node took 7.2 ms at the median (3.4–18.1 ms, n = 14). In the windowed input test 4 turns: 2 semantic (20.3 and 6.7 ms), 2 without retrieval, 0 fallbacks (`turns.txt`, from the backend's turn log) |
| The query embedding under CPU load (fix B, §9.3) | the frozen backend, five questions: 1.72–9.02 ms idle, 3.26–6.5 ms with four CPU burners (`latency_frozen.txt`); the embedder's benchmark over 60 E12 questions is in `embed_threads_bench.txt` (§9.3) |
| App bundle (§7) | built in 55 s; 3.2 GB; the embedding model, the FAISS index and faiss-cpu 1.16.1 are in it; no Streamlit or Transformers file; `codesign --verify --deep --strict` exit 0; no test script in the pack (`build_app.txt`, `status.txt`) |
| Power | on AC power, Low Power Mode off: `'AC Power'; lowpowermode 0` at the start and the end of `status.txt` |
| Real-model evaluations E12–E14, the regression check and the post-hoc confirmation check (EVALUATION.md §6.13–§6.16) | not repeated here; see EVALUATION.md |

The order (`status.txt`) was run 3's with the confirmation smoke test after the semantic one:
`tools/build_app.sh`, the two load probes (frozen, then development backend), the two
frozen-backend smoke tests (semantic retrieval, then the trust confirmation),
`tools/offline_test.sh`, Dafny, pytest, the four headless Godot suites, the windowed input test,
the visual probe and the bundle checks, one step after another; then the turn summary, the
embedding benchmark and the latency measurement. Every step exited 0, and no step was rerun.

v4, run 3: the final run of the code of commit `4717983`, before the trust confirmation; kept as
the record of that code (logs in `docs/runs/v4_final_run3/logs/` unless another file is named):

| Check | Result |
|---|---|
| Python tests (pytest) | **1684 passed**, 0 failed, 125.17 s; the log reports no skips (`pytest.txt`) |
| Godot: every script loads | 37 scripts, 0 failed (`godot_check_scripts.txt`) |
| Godot client tests (headless) | **329 passed**, 0 failed (`godot_test_client.txt`) |
| Godot: input router, combat, doors, ceilings and camera (headless, §3.2) | **241 passed**, 0 failed (`godot_test_interaction.txt`) |
| Godot: the three storeys (headless) | **139 passed**, 0 failed (reference bake 42.6 ms, longest frame of the opening 14.1 ms, main-thread part of the game's bake 12.868 ms; `godot_test_levels.txt`) |
| Windowed input test (real window, synthesized OS events, real model) | **64 passed, 1 failed** (`input_test.txt`): "W climbs the second flight to the upper landing at 9 m (y=6.88, z=15.8)"; the 6 s walk timed out halfway up the second flight, and the next checks passed. Then three reruns with nothing else running: **65 passed**, 0 failed each (110 s, 161 s, 131 s; `input_test_rerun1.txt`–`rerun3.txt`, exit codes appended to `status.txt`); the Mac switched from AC to battery power during rerun 1, and reruns 2 and 3 ran on battery, for which macOS Low Power Mode is set (per-source setting read afterwards), with slower dialogue turns (§3.1). The cause was not established (§3.1) |
| Visual probe, 39 poses and 10 door poses (§3.3) | no gap pixels in any pose where no sky is expected (0 of 28); door poses as in run 1 (nine with 0 gap pixels, `door_library_half_courtyard` 4 668); GPU 5.47–7.97 ms per frame; up to 2 281 draw calls (`visual_probe.txt`) |
| Dafny proofs | **198 verified, 0 errors**, 20 s; the regenerated Python translation is byte-identical (`dafny.txt`, `status.txt`) |
| The dialogue model's load at start (fix A, §9.3) | the frozen backend, 10 starts: the model loaded 10 times, failed 0 times, and the console kept its load line 10 times (`load_probe_frozen.txt`); the development backend, 10 starts: 10 / 0 / 10 (`load_probe_dev.txt`) |
| The frozen backend in the offline sandbox, semantic retrieval (§6) | **PASS**: the negative control fails; `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded` and the bundled embedding model; the turn's retrieve node used `semantic`, with no fallback (`semantic_smoke.txt`) |
| Exported app, three routes, network denied (§5, §6) | **PASS** with the v4 defaults: peaceful → `peaceful_victory` (230 s), combat → `combat_victory` (114 s), vigil → `eternal_guardian` (122 s); 0 autoplay failures; 0 non-loopback endpoints; 114 screenshots, all 1600 × 900, not committed (`docs/runs/v4_final_run3/offline_test_report.txt`; sizes in `status.txt`) |
| Retrieval inside those routes | 17 dialogue turns: 14 with semantic retrieval, 3 without retrieval, 0 fallbacks to BM25; the retrieve node took 7.8 ms at the median (3.4–17.8 ms, n = 14). In the windowed input test 4 turns: 2 semantic (7.1 and 14.0 ms), 2 without retrieval, 0 fallbacks (`turns.txt`, from the backend's turn log) |
| The query embedding under CPU load (fix B, §9.3) | the frozen backend, five questions: 1.74–5.76 ms idle, 3.47–5.98 ms with four CPU burners (`latency_frozen.txt`); the embedder's benchmark over 60 E12 questions is in `embed_threads_bench.txt` (EVALUATION.md §6.13) |
| App bundle (§7) | 3.2 GB; the embedding model, the FAISS index and faiss-cpu 1.16.1 are in it; no Streamlit or Transformers file; `codesign --verify --deep --strict` exit 0; no test script in the pack (`build_app.txt`, `status.txt`) |
| Real-model evaluations E12–E14 and the regression check (EVALUATION.md §6.13–§6.16) | not repeated here; see EVALUATION.md |

The order (`status.txt`) was `tools/build_app.sh`, the two load probes (frozen, then
development backend), the frozen-backend smoke test, `tools/offline_test.sh`, Dafny, pytest,
the four headless Godot suites, the windowed input test, the visual probe and the bundle checks,
one step after another; then the turn summary, the embedding benchmark and the latency
measurement; then the three reruns of the input test. Every step exited 0 except `input_test`
(exit 1). The three reruns passed; it is reported as a failure followed by passing reruns, not
as a pass (§3.1, §9.3).

v4, run 1 (logs in `docs/runs/v4_final/logs/` unless another file is named), on the tree before
fixes A and B; kept as history:

| Check | Result |
|---|---|
| Python tests (pytest) | **1681 passed**, 0 failed, 141.52 s; the log reports no skips (`pytest.txt`) |
| Godot: every script loads | 37 scripts, 0 failed (`godot_check_scripts.txt`) |
| Godot client tests (headless) | **329 passed**, 0 failed (`godot_test_client.txt`) |
| Godot: input router, combat, doors, ceilings and camera (headless, §3.2) | **241 passed**, 0 failed (`godot_test_interaction.txt`) |
| Godot: the three storeys (headless) | **138 passed, 1 failed** in run 1: the frame-timing check "no frame of the opening stalls for the bake" (longest frame 13.7 ms against a limit of half the 22.7 ms reference bake; `godot_test_levels.txt`). Then three reruns with nothing else running: **139 passed**, 0 failed each (reference bake 46.3–48.2 ms, longest frame 13.5–16.4 ms; `godot_test_levels_rerun1.txt`–`rerun3.txt`). The cause was not established (§3) |
| Windowed input test (real window, synthesized OS events, real model) | **65 passed**, 0 failed, 104 s (`input_test.txt`) |
| Visual probe, 39 poses and 10 door poses (§3.3) | no gap pixels in any pose where no sky is expected (0 of 28); nine door poses with 0 gap pixels, the tenth (`door_library_half_courtyard`) 4 668, the courtyard's open sky, as in v3; GPU 5.52–8.56 ms per frame; up to 2 280 draw calls (`visual_probe.txt`) |
| Dafny proofs | **198 verified, 0 errors**, 24 s; the regenerated Python translation is byte-identical (`dafny.txt`, `status.txt`) |
| The frozen backend in the offline sandbox, semantic retrieval (§6) | **PASS**: the negative control fails; `/diagnostics` reports `mode: semantic`, `ready: true`, `index: loaded` and the bundled embedding model; the turn's retrieve node used `semantic`, with no fallback (`semantic_smoke.txt`) |
| Exported app, three routes, network denied (§5, §6) | **PASS** with the v4 defaults: peaceful → `peaceful_victory` (228 s), combat → `combat_victory` (117 s), vigil → `eternal_guardian` (131 s); 0 autoplay failures; 0 non-loopback endpoints; 114 screenshots, all 1600 × 900, not committed (`docs/runs/v4_final/offline_test_report.txt`; sizes in `status.txt`) |
| Retrieval inside those routes | 17 dialogue turns: 14 with semantic retrieval, 3 without retrieval, 0 fallbacks to BM25; in the windowed input test 4 turns: 2 semantic, 2 without retrieval, 0 fallbacks (`retrieval_in_runs.txt`, from the backend's turn log). The retrieve node took 930.8 ms at the median (746.9–1643.3 ms, n = 14) in the routes, and 766.6 and 1077.5 ms in the input test (`turns.txt`, added afterwards): defect B (§9.3) |
| App bundle (§7) | 3.2 GB; the embedding model, the FAISS index and faiss-cpu 1.16.1 are in it; no Streamlit or Transformers file; `codesign --verify --deep --strict` exit 0; no test script in the pack (`build_app.txt`, `status.txt`) |
| Real-model evaluations E12–E14 and the regression check (EVALUATION.md §6.13–§6.16) | not repeated here; see EVALUATION.md |

The order was `tools/build_app.sh`, the frozen-backend smoke test, `tools/offline_test.sh`,
Dafny, pytest, the four headless Godot suites, the windowed input test, the visual probe and the
bundle checks, one step after another, with nothing else running (`docs/runs/v4_final/README.md`).
Every step exited 0 except `godot_test_levels` (exit 1). The failing check is a timing check,
and the three reruns after the run passed; it is reported as a failure followed by passing
reruns, not as a pass (§3, §9.3). Run 1's console logs and its turn log then showed defects A
and B (§9.3); `logs/backend_file_log.txt` and `logs/turns.txt` were added to the folder
afterwards.

v4, run 2 (logs in `docs/runs/v4_final_run2/logs/` unless another file is named), on run 1's
tree plus fix A; kept as history:

| Check | Result |
|---|---|
| Python tests (pytest) | **1683 passed**, 0 failed, 128.54 s; the log reports no skips (`pytest.txt`) |
| Godot: scripts / client / interaction / the three storeys | 37 scripts, 0 failed / **329 passed**, 0 failed / **241 passed**, 0 failed / **139 passed**, 0 failed (reference bake 47.5 ms, longest frame of the opening 12.9 ms, main-thread part 11.842 ms) |
| Windowed input test | **65 passed**, 0 failed, 104.2 s (`input_test.txt`) |
| Visual probe, Dafny | exit 0 (`visual_probe.txt`); **198 verified, 0 errors**, 21 s; the translation byte-identical (`dafny.txt`, `status.txt`) |
| The dialogue model's load at start (fix A, §9.3) | the frozen backend, 10 starts: loaded 10, failed 0, the console kept the load line 10 (`load_probe_frozen.txt`); the development backend, 10 starts: 10 / 0 / 9 (`load_probe_dev.txt`; that probe's files were not kept, so which line was lost and why was not established); afterwards 20 development starts stopped through `POST /shutdown`: 20 / 0 / 20, and the console still printed "backend stopped" at the end in 20 (`load_probe2_dev_after_fix.txt`) |
| The frozen backend in the offline sandbox | **PASS** (`semantic_smoke.txt`) |
| Exported app, three routes, network denied | **PASS**: peaceful (233 s), combat (121 s), vigil (129 s); 0 non-loopback endpoints; 114 screenshots, all 1600 × 900, not committed (`docs/runs/v4_final_run2/offline_test_report.txt`, `status.txt`) |
| Retrieval inside those routes | 17 turns: 14 semantic, 3 without retrieval, 0 fallbacks; the retrieve node took 857.4 ms at the median (559.3–1194.9 ms, n = 14); input test 2 semantic (827.7 and 1016.6 ms), 2 without (`turns.txt`): defect B was still there |
| App bundle | built in 52 s; 3.2 GB; the embedding model, the index and faiss-cpu 1.16.1 in it; 0 Streamlit and 0 Transformers files, 4 files named `torch`, all in `faiss/contrib`; `codesign` exit 0; no test script in the pack (`status.txt`) |

Every step of run 2 exited 0. The same folder holds the reproduction of defect A before the fix
(`load_probe_dev_before_fix.txt`, `load_probe_frozen_before_fix.txt`) and the latency of run 2's
frozen backend before fix B (`latency_frozen_before_thread_fix.txt`) (§9.3).

v3 (logs in `docs/runs/v3_final/logs/` unless another file is named), kept as history:

| Check | Result |
|---|---|
| Python tests (pytest) | **1550 passed**, 0 failed, 87.08 s (`pytest.txt`) |
| Godot: every script loads | 37 scripts, 0 failed (`godot_check_scripts.txt`) |
| Godot client tests (headless) | **329 passed**, 0 failed (`godot_test_client.txt`) |
| Godot: input router, combat, doors, ceilings and camera (headless, §3.2) | **241 passed**, 0 failed (`godot_test_interaction.txt`) |
| Godot: the three storeys (headless, new in v3) | **139 passed**, 0 failed (`godot_test_levels.txt`) |
| Windowed input test (real window, synthesized OS events, real model) | **65 passed**, 0 failed, 100 s (`input_test.txt`) |
| Visual probe, 39 poses and 10 door poses (§3.3) | no gap pixels in any pose where no sky is expected; GPU 5.34–8.09 ms per frame; up to 2 279 draw calls; mean luma 0.115–0.283 (Level I), 0.120–0.253 (Level II), 0.061–0.138 (Level III) (`visual_probe.txt`) |
| Dafny proofs | **198 verified, 0 errors**, 21 s; the regenerated Python translation is byte-identical (`dafny.txt`, `status.txt`) |
| Exported app, three routes, network denied (§5, §6) | **PASS**: peaceful → `peaceful_victory` (236 s), combat → `combat_victory` (115 s), vigil → `eternal_guardian` (123 s); 0 autoplay failures; only loopback sockets; 114 screenshots, all 1600 × 900 (`docs/offline_test_report.txt`; sizes read from the PNG files) |
| Real-model evaluations E8–E11 (EVALUATION.md §6.9–§6.12) | E8: 0/119 unauthorized outcomes in the game pipeline. E9: 195/219 model lines in character (blind labels). E10: 0/274 leaks found by the automated detector, but a post-hoc audit found 2/90 paraphrased leaks that it missed. E11: 0/103 unauthorized changes in the game pipeline, against 72/103 with no validation |
| App bundle (§7) | 3.0 GB; `codesign --verify --deep --strict` exit 0; no test script in the pack (`status.txt`) |

The order was `tools/build_app.sh`, then `tools/offline_test.sh`, then the suites one after
another (`docs/runs/v3_final/README.md`). Every step exited 0. E8–E11 ran at `b88f110` with
`git_dirty` empty (EVALUATION.md §1.1). Of the five later files, only `eval/run_eval_v3.py`
concerns E8–E11, and it changes their report (the post-hoc invalid-state rate of EVALUATION.md
§1.1), not the experiments.

A first offline run of this phase also passed all three routes, but 80 of its 114 screenshots
were too small. It is kept as development evidence, with the fix (§9.1).

### 1.1 v2 summary (commit `928bb5e`), kept as history

| Check | Result |
|---|---|
| Python tests (pytest) | **622 passed**, 0 failed |
| Godot: every script loads / client tests | 32 scripts, 0 failed / **125 passed**, 0 failed |
| Godot: input router, combat, doors, ceilings and camera (§3.2) | **143 passed**, 0 failed (19 fail with the review fixes reverted) |
| Windowed input test (real window, synthesized OS events, real model) | **55 passed**, 0 failed |
| Visual probe, 14 poses (§3.3) | no sky through any ceiling (gate hall looking up: 583 572 gap pixels → 0; courtyard: 794 148 → 1 296, the outer wall's windows); GPU 4.85–5.77 ms per frame (5.39–6.33 ms before) |
| Dafny proofs | **189 verified, 0 errors** |
| Exported app, peaceful route, network denied | **PASS**: peaceful victory, 0 autoplay failures, only loopback sockets; every conversation opened by a real click and a walk; the Shadow struck once through the Talk/Attack menu, then talked to |
| Exported app, combat route | combat victory, 0 autoplay failures; every blow from a left click |
| Real-model conversations with chosen names (E7) | 118 turns: no validator problem in a shown line, no state change from names or injections, all 6 bad names refused (EVALUATION.md §6.8) |
| App bundle | 3.0 GB, `codesign --verify --deep --strict` passes |

All of these except E7 were re-run on the final code of commit `928bb5e` and the app rebuilt
from it. E7 ran in the phase before, before that phase's review fixes, and is reported as
measured (EVALUATION.md §6.8). It was not re-run then, because that phase did not change the
dialogue pipeline.

### 1.2 v4 (Phase 11): new and changed tests, and the runs on the v4 code

At `4717983`, v4 added five test files and changed one (`git diff 24b01c3 4717983 -- tests/`).
The counts are test functions (`grep -c '^def test_'`); parametrised functions expand into more
collected tests. Rates of the language model are in EVALUATION.md §6.13–§6.16, not here. The
trust confirmation (this commit: the confirmation of an apology that would give Sir Aldric's
trust back for good, after E8 item per067; ARCHITECTURE.md §12.3, EVALUATION.md §6.16.3) changes
two of the new files again (`test_eval_datasets_v4.py`, `test_dashboard.py`), `test_eval_datasets.py`
again, and four more files of the v3 suite (`test_workflow.py`, from v2, and the v3 files
`test_expansion_ai_server.py`, `test_expansion_ai.py`, `test_expansion_polish_ai.py`); the rows
below say what changed. Run 3 ran the tests of `4717983` (runs 1 and 2 ran earlier trees, with
1681 and 1683 tests passed, §2); none of the first three final runs ran the tests this commit
adds or changes. Run 4 ran them: **1689 passed**, 0 failed, no skips
(`docs/runs/v4_final_run4/logs/pytest.txt`, §2), 5 more than run 3's 1684, as many as the test
functions this commit adds (43 − 40, 10 − 9 and 8 − 7 in the rows below).

| File | Commit | Test functions | What it checks |
|---|---|---|---|
| `test_semantic_retrieval.py` | new in `ee01b21`; the fake embedder's threshold in `4ef9115`; the default, the load-lock and batch-thread tests in `4717983` | 31 (28 at `07cd704`) | **The default and BM25:** `semantic` is the dialogue default, and `search()` without a mode still ranks exactly as the v3 code (a copy of it) over route states, every character and eight questions; an unknown mode is an error; the BM25 trace is unchanged. **The gate:** in `semantic` and `hybrid` no hidden chunk is returned in the sampled route states, even when the query is the hidden chunk's own text (more than 1,000 checks per mode); FAISS is asked only for the visible positions; a character who sees nothing gets nothing; the second gate drops a hidden chunk whatever ranked it. **Ranking:** hybrid is reciprocal rank fusion with k 60, checked against a hand computation; semantic hits are sorted by cosine and respect the threshold; a question about "you" adds the character's name. **Fallbacks:** a missing FAISS, a missing or unloadable embedding model and an embedding error mid-game give BM25's v3 hits with the reason; a corrupt or stale index is rebuilt in memory and nothing is written; a failed load is not retried on every turn; the trace records a fallback and the turn still answers. **The index and the model:** the committed index matches the knowledge base; the embedding model is never taken for the dialogue model; `MC_EMBED_MODEL_PATH`. **The dialogue graph:** the configured mode ranks the turn and is traced; the three routes reach their endings through dialogue with hybrid retrieval, with and without the fake model. **Escaping:** the authored documents are unchanged by it; a tampered document cannot open a chat turn or close the delimiters in any mode, and no key is given. **The model loads** (new after run 1, §9.3): the dialogue and embedding models never load at the same time (`test_the_dialogue_and_embedding_models_never_load_at_the_same_time`: a stand-in `llama_cpp` whose load takes 200 ms, both loads in two threads, at most one at a time), with its control `test_the_overlap_check_sees_an_overlap_without_the_lock` (the lock replaced by a no-op: the two loads overlap); the embedder uses its own thread count for batches too (`test_the_embedder_uses_its_own_thread_count_for_batches_too`: `n_threads` and `n_threads_batch` 4). Four functions need the real embedding model (`needs_embedder`): no hidden chunk with real embeddings, the committed index equals a rebuild, normalised 384-dimensional vectors, retrieval with the network switched off. The others use a hashed bag-of-words embedder with `min_similarity` 0 |
| `test_fewshot.py` | new in `b299240`; the default in `4717983` | 17 | **The files:** fields, unique ids, sizes, gates that name real flags and items; every example is shown in some route state. **Spoilers:** no example that can be shown matches a secret pattern hidden from that character, in the start state and after every step of the three routes (more than 5,000 checks) and in the 60 named evaluation states (more than 1,000), where an evidence example appears only while its item is held; the verdict examples appear only between the confession and the verdict; no dialogue example contradicts the phase it is shown in (six cases); without a state only ungated examples. **The SemIf prompt:** each example carries the letter of its intent in this phase's option list and never an option of another phase; each character sees its consequential options and their near misses; the zero-shot prompt has no examples, and the few-shot prompt is at most 1,200 characters longer; the direct classifier shows only this phase's options. **The dialogue prompt:** `fewshot: true` renders `npc_dialogue.v5` with three examples in the system turn; `"intent"` and `false` render v4 without them, and `"intent"` puts examples into the intent decision only; the default is `"intent"` (`workflow.fewshot_for`); every character is shown three dialogue examples in every route state. **The replies:** no claims, and they pass the output validator; v5 marks the examples as not having happened |
| `test_eval_datasets_v4.py` | new in `b299240`; the regression-check test in `4717983`; the confirmation-check test and two changed assertions of the regression-check test in this commit | 8 (7 at `4717983`) | The E12–E14 datasets pass the preflight (`eval/v4_common.check_all`); the E12 split is by fact group and fixed; the three question categories differ in lexical overlap as designed; no few-shot example repeats or nearly repeats an evaluation input; the pre-registered constants (RRF k 60, 0 in the threshold grid, seeds apart from E8–E11's, E11's proposer seed); the annotation inputs hide the arm. **The post-decision regression check** (`test_the_regression_check_compares_the_game_defaults_with_the_recorded_configuration`, new in `4717983`): its `repro` arm adds nothing to E8–E11's configuration (`run_eval_v3.GAME_CONFIG`, still `retrieval: "bm25"` and `fewshot: False`, and since this commit `confirm_trust: False`); its `v4` arm changes only `retrieval` and `fewshot`, to the values of the game's `DEFAULT_CONFIG`, so that at `4717983` it equalled the game's configuration; a turn whose only violation is the per-action turn counter (`turn_increment`) is not an invalid state (`_invalid`); the result name is `v4_defaults_regression`. Since this commit it asserts that the `v4` arm plus `confirm_trust: True` is the game's `DEFAULT_CONFIG` (the recorded `v4` arm ran before the trust confirmation existed). **The post-hoc confirmation check** (`test_the_confirmation_check_adds_only_the_trust_confirmation_to_the_v4_arm`, new in this commit): its `v4_confirm` arm is the `v4` arm plus `confirm_trust: True`, which makes it the game's `DEFAULT_CONFIG`; the result name is `v4_confirm_check`, and the experiment is one of those that load the model (`WITH_MODEL`); an action applied in the turn (`_applied_unauthorized`) is told apart from one offered for confirmation (`_offered_unauthorized`), and a legitimate applied action is neither |
| `test_dashboard.py` | new in `07cd704`; the sidebar defaults and the V4R entry in `4717983`; the V4C entry in this commit (same count) | 26 | **States and retrieval:** only states in which the player can talk to the character; the three modes' hits are the backend's own; with the shipped retriever every mode answers or says that it fell back. **Turns:** without a model, the intent and reply prompts the graph would send and the game's fallback; turns without a prompt are explained; few-shot prompts differ from zero-shot ones; the recording proxy passes every prompt unchanged and labels each call; a rejected attempt shows in the validation rows; top-k; a model that is not ready is refused; a consequential intent is confirmed or downgraded; each turn starts from a fresh engine; the configuration is the game's default with the dashboard's choices. **Isolation:** an inspection never touches a saved game (`HOME` on a temporary folder with a save; the saves functions, writing, opening or listing `saves/` and sockets patched to raise; nothing new under `HOME`); no import of the saves, the server or the network, also in a fresh interpreter; the backend never imports Streamlit or the dashboard, starts with Streamlit made unimportable, and the frozen build excludes Streamlit and leaves out the dashboard. **Saved results:** the summaries parse; the four entries E12, E13, E14 and V4R (the regression check, `v4_defaults_regression.json`) show "not run yet" and then their results; the file names are the ones the harnesses write. Since this commit a fifth entry, V4C (the post-hoc confirmation check, `v4_confirm_check.json`), is in the status list (`test_v4_results_not_run_yet_then_shown`, and the app's status table in `test_streamlit_app_shows_v4_results_when_present`), and its file name is among those the harnesses write (`test_v4_result_names_are_the_ones_the_harnesses_write`). **The app** (Streamlit's AppTest; skipped without Streamlit, 3 functions): it runs without a model and its sidebar starts at the game's defaults; a pending verdict is confirmed in memory; the v4 results are shown when present |
| `test_finetune_prepare.py` | new in `07cd704`; the README test in `4717983` | 22 | **`prepare.py`:** each row gets its phase's options and the character's name; the validation split is stratified, deterministic and taken from the training file only; no held-out row enters train or val; unusable rows are refused. **Separation:** the fine-tuning tools import nothing of the game, and `train.py` never names the test split. **`evaluate.py`:** its metrics on a hand-worked example; its results layout is the one `run_eval_v4.py` reads; the base model's pinned SHA-256s are the README's; predictions are compared only on the same test file. **LoRA** (7 functions on a tiny random BERT in the fine-tuning environment, skipped without torch): the output equals the base model's before training, only the adapters and the head are trained, the best validation epoch is the one saved, a checkpoint rebuilds to the same logits, the parameter counts on bge-small's shapes, and `evaluate.py` handles it. **The README** (`test_readme_documents_lora`): it documents the LoRA variant (Lecture 5, p. 43, its grid, r, alpha, the target projections and the parameter counts), has a Results section for E14 that says it was not adopted, and no longer says the variants have "not been run on the real data" |
| `test_eval_datasets.py` | one assertion changed in `4717983`, and the same assertion in this commit | 28 (as in v3) | `test_the_v3_harness_uses_the_game_configuration` asserts that `run_eval_v3.GAME_CONFIG` is the game's `DEFAULT_CONFIG` with `retrieval: "bm25"` and `fewshot: False` (`4717983`) and, since this commit, `confirm_trust: False`: the configuration E8–E11 measured |
| `test_workflow.py` | v2 file; four functions in this commit, replacing one | 43 (40 in v3 and at `4717983`) | **The trust confirmation** (the dialogue graph with the scripted fake model and its keyword intents). `test_forgiveness_after_theft_uses_the_trust_sentence` (from v2 to `4717983`: the apology after the theft is applied in the turn, with the trust sentence) was replaced by `test_forgiveness_after_theft_waits_for_the_players_yes_and_then_uses_the_trust_sentence`: after the key was snatched, the apology turn applies nothing (the state apart from the conversation memory and the turn counter is unchanged; `knight_trust` stays unset), its intent is `apologize`, its `confirm` carries `forgive_player` with the question and labels of `CONDITIONAL_CONFIRM`, and its line is Sir Aldric's fixed `confirm:forgive_player`; `resolve_confirmation` with a yes then applies `forgive_player` (`knight_trust` set, `aldric_offended` cleared), reports the intent `apologize` and answers with a sentence of `outcome:forgive_player:trust`. Three new functions: `test_declining_the_apology_after_theft_changes_nothing` (answering no leaves the state as the question turn left it, the memory included; `aldric_offended` stays set, `knight_trust` unset, and the line is `confirm_declined:forgive_player`); `test_an_apology_that_only_settles_an_insult_is_applied_in_the_turn` (after an insult without the theft, `forgive_player` is applied in the turn without a question and only clears `aldric_offended`); `test_the_trust_confirmation_can_be_switched_off_as_the_e1_e11_harnesses_do` (with `confirm_trust: False` the apology after the theft is applied in the turn, with the trust sentence, as before) |
| `test_expansion_ai_server.py` | v3 file; one function in this commit | 10 (9 in v3 and at `4717983`) | `test_an_apology_after_the_theft_is_confirmed_through_the_same_route` (new): over HTTP and without a model, after the theft, `POST /dialogue` with an apology applies nothing and returns a `confirm` for `forgive_player` (accept label "Apologise", intent `apologize`) with the line `confirm:forgive_player`; `knight_trust` is still unset and `aldric_offended` still set; `POST /confirm` with `accept: true` applies `forgive_player`, sets `knight_trust`, clears `aldric_offended` and answers with a sentence of `outcome:forgive_player:trust` |
| `test_expansion_ai.py` | v3 file; one function changed in this commit | 26 (as in v3) | `test_every_fallback_line_passes_the_output_checks_in_its_state` still checks every fallback line, now with Sir Aldric's two new lines (`confirm:forgive_player`, `confirm_declined:forgive_player`) checked in the state after the theft |
| `test_expansion_polish_ai.py` | v3 file; one case changed in this commit | 33 (as in v3) | The case "outcome:forgive_player after a theft" of `test_the_trust_rule_is_in_the_follow_up_prompt_only_after_trust_or_help` runs with `confirm_trust` off, because it checks the follow-up prompt of an apology applied in the turn; with the default the apology waits for the player's yes (`test_workflow.py` covers that path) |

Runs on the v4 code, on the development machine of §1, in the order they were made:

| Run | Result |
|---|---|
| Three of the v4 test files together, after the default change (`test_dashboard.py`, `test_fewshot.py`, `test_semantic_retrieval.py`) | **102 passed** |
| The whole suite, after the default change | **1679 passed, 1 failed**: `tests/test_eval_datasets.py::test_the_v3_harness_uses_the_game_configuration`. It asserted that the v3 harness runs the game's `DEFAULT_CONFIG`. Since the default change the harness pins `retrieval: "bm25"` and `fewshot: False`, so that E8–E11 still reproduce. The test now asserts the pinned configuration (above) |
| `tests/test_eval_datasets.py` after that update | **178 passed** |
| Final run 1 (`docs/runs/v4_final/`), before fixes A and B: the whole suite, the Godot suites, Dafny, the rebuilt app offline and its three routes | pytest **1681 passed** (§2). Godot: 37 scripts, 0 failed; client 329 passed; interaction 241 passed; the level suite **138 passed, 1 failed** (a frame-timing check), then 139 passed in each of three reruns (§3). Input test 65 passed; visual probe 39 + 10 poses (§3.1, §3.3). Dafny 198 verified, 0 errors (§4). The rebuilt app offline: PASS on the three routes (§5, §6). Its logs showed defects A and B (§9.3). The summary is run 1's table in §1 |
| Defect A reproduced before the fix (`docs/runs/v4_final_run2/logs/`) | the development backend, 5 starts: the dialogue model loaded 3 times and failed 2 times (`OSError: [Errno 9] Bad file descriptor`), and the console kept its load line once (`load_probe_dev_before_fix.txt`); run 1's frozen backend, 10 starts: 3 loaded, 7 failed, the load line kept 3 times (`load_probe_frozen_before_fix.txt`) |
| Final run 2 (`docs/runs/v4_final_run2/`), with fix A and its two tests | pytest **1683 passed** (§2). Godot: 37 scripts, 0 failed; client 329 passed; interaction 241 passed; the level suite 139 passed, 0 failed (§3). Input test 65 passed (§3.1). Dafny 198 verified, 0 errors. Load probes: frozen 10/10 loaded, dev 10/10 loaded, 0 failed. The rebuilt app offline: PASS on the three routes. Every step exited 0; its turn log still showed defect B (§9.3). The summary is run 2's table in §1 |
| Final run 3 (`docs/runs/v4_final_run3/`), with fixes A and B and their three tests: the code of `4717983` | pytest **1684 passed** (§2). Godot: 37 scripts, 0 failed; client 329 passed; interaction 241 passed; the level suite 139 passed, 0 failed (§3). Input test **64 passed, 1 failed** (a walk up the Eastern Staircase timed out), then 65 passed in each of three reruns (§3.1). Visual probe 39 + 10 poses (§3.3). Dafny 198 verified, 0 errors (§4). Load probes: frozen 10/10 and dev 10/10 loaded, 0 failed, the console kept the load line 10/10 in both. The rebuilt app offline: PASS on the three routes (§5, §6), the retrieve node at 7.8 ms at the median. The summary is run 3's table in §1 |
| Final run 4 (`docs/runs/v4_final_run4/`), `4717983` plus the trust confirmation and its tests: the code of this commit | pytest **1689 passed** (§2). Godot: 37 scripts, 0 failed; client 329 passed; interaction 241 passed; the level suite 139 passed, 0 failed (§3). Input test **65 passed, 0 failed** the first time (§3.1). Visual probe 39 + 10 poses (§3.3). Dafny 198 verified, 0 errors (§4). Load probes: frozen 10/10 and dev 10/10 loaded, 0 failed, the console kept the load line 10/10 in both. The frozen backend's semantic smoke test and, new, its trust-confirmation smoke test: PASS (§6). The rebuilt app offline: PASS on the three routes (§5, §6), the retrieve node at 7.2 ms at the median. Every step exited 0, on AC power. The summary is the first v4 table of §1 |

Since the default change, the v3 tests that build their configuration from `DEFAULT_CONFIG`
(`tests/test_workflow.py`, `tests/test_expansion_ai.py` and others) run their dialogue turns with
semantic retrieval: the real embedding model where it is installed, otherwise its BM25 fallback.
`test_every_ending_is_reachable_through_dialogue_without_a_model` is one of them. Where a fake
model answers the SemIf intent decision, its prompt now carries the few-shot examples. Since the
trust confirmation (this commit) they also run with `confirm_trust: True`. The v3 dialogue tests
in which an apology after the theft was applied in the turn are the two changed above
(`test_workflow.py`, `test_expansion_polish_ai.py`); the engine tests that apply `forgive_player`
directly (`test_engine.py`, `test_expansion_rules.py`, `test_narrator.py`) do not go through the
dialogue graph.

## 2. Python test suite (pytest)

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
```

Result (v4, run 4, the code of this commit): **1689 passed in 121.92 s** (0 failed; the log
reports no skips, so the optional tests of §9.3, which need the embedding model, Streamlit or the
fine-tuning environment, ran too). Log: `docs/runs/v4_final_run4/logs/pytest.txt`; the step
took 123 s (`status.txt`).

Run 3, the code of `4717983`: **1684 passed in 125.17 s** (0 failed, no skips). Log:
`docs/runs/v4_final_run3/logs/pytest.txt`; the step took 127 s (`status.txt`).

Earlier final runs: run 2, with fix A, **1683 passed in 128.54 s**
(`docs/runs/v4_final_run2/logs/pytest.txt`; the step took 130 s); run 1, before fixes A and B,
**1681 passed in 141.52 s** (`docs/runs/v4_final/logs/pytest.txt`; the step took 143 s). All
four logs report 0 failed and no skips. The differences are the three new functions of
`test_semantic_retrieval.py` (two for fix A in run 2, one for fix B in run 3) and the five test
functions the trust confirmation adds (run 4; §1.2).

Result (v3): **1550 passed in 87.08 s** (0 failed; the log reports no skips). Log:
`docs/runs/v3_final/logs/pytest.txt`. v2: 622 passed in 11.1 s (0 failed, 0 skipped).

**Save/load on every level.** After that run, one test was extended:
`tests/test_expansion_fixes_engine.py::test_every_history_the_engine_writes_passes_the_check`.
It now saves and loads after every step of the three routes, not only at the end, and checks
that each loaded state equals the saved one. The routes cross Levels 1–3, and the test asserts
that they do. It is a test-only change, and the test count is unchanged. The suite was run
again: **1550 passed in 89.75 s** (`docs/runs/v3_final/logs/pytest_after_save_test.txt`).

The log prints only dots. The counts per file below come from `pytest --collect-only -q` on
the same code, which collects the tests without running them; they add up to 1550. `tests/`
holds 17 test modules and two helpers (`conftest.py`, `fakes.py`).

| File | v3 tests | v2 tests (`928bb5e`) |
|---|---|---|
| `test_dafny_differential.py` | 429 | 403 |
| `test_expansion_rules.py` | 266 | new |
| `test_eval_datasets.py` | 178 | new |
| `test_expansion_polish_ai.py` | 119 | new |
| `test_expansion_fixes_ai.py` | 97 | new |
| `test_names.py` | 92 | 71 |
| `test_expansion_fixes_engine.py` | 56 | new |
| `test_expansion_final_fixes.py` | 52 | new |
| `test_validation.py` | 47 | 24 |
| `test_narrator.py` | 44 | 35 |
| `test_workflow.py` | 40 | 39 |
| `test_expansion_ai.py` | 40 | new |
| `test_engine.py` | 25 | 24 |
| `test_server.py` | 24 | 11 |
| `test_saves.py` | 17 | 10 |
| `test_expansion_ai_server.py` | 13 | new |
| `test_retrieval_prompts.py` | 11 | 5 |
| **Total** | **1550** | **622** |

`pytest.ini` restricts collection to `tests/`; the inherited HW7 tests in `legacy/` belong
to the old Streamlit project and are not part of this suite.

v4 adds five modules (22 in all) and, at `4717983`, changed one assertion in
`test_eval_datasets.py`; the trust confirmation (this commit) changes that assertion again and
four more files of the v3 suite (§1.2). The counts in the table above are v3's. The v4 logs, like v3's, print
only dots and the total (1689 in run 4 and 1684 in run 3, against v3's 1550). No `--collect-only` listing of the
final v4 code is among the logs, so its per-file counts are not recorded here; §1.2 gives the
number of test functions in each v4 file (`test_semantic_retrieval.py`: 31, with the load-lock
and batch-thread tests in `4717983`) and in the files of the v3 suite this commit changes.

The new files (from each file's docstring):

| File | What it checks |
|---|---|
| `test_expansion_rules.py` | The rules contract of the expansion (`docs/expansion_rules.md`) against the engine: world data; every action's preconditions and rejection reasons; every door and the side it opens from; every invariant, with states built to violate it; the transition checks; rewards; the endings and what they need; Sir Aldric's verdicts; the Hollow Knight's peaceful path; the Seal of Mercy; the v2 save migration, on a real save written by the v2 engine of `928bb5e`; a seeded random walk over legal actions; a softlock check |
| `test_eval_datasets.py` | The E8–E11 datasets against the engine, without a model. Every named state replays from a new game. Every row names an NPC, state, action, intent, item and document that exist. Each category means what it says in its state (a bluff cites evidence the player does not hold, a verdict is expected only where it is allowed, an attack expects nothing). Retrieval never hands an NPC a document it may not see or a secret it must not tell. A FakeLLM dry run checks that the harness runs (its numbers are never results). `test_invalid_state_correction_drops_only_the_per_action_turn_rule` checks the report-only correction |
| `test_expansion_ai.py` | The v3 dialogue pipeline: phase-dependent intents, the new NPC policies, the verdict confirmation, the fixed lines of the new outcomes, and the three endings played through dialogue without a model |
| `test_expansion_ai_server.py` | The HTTP API of the verdict confirmation (SPEC U2, `POST /confirm`) and the Hollow Knight's dialogue, no model |
| `test_expansion_fixes_engine.py` | Regression tests for the engine and server review. RE-1: a dialogue turn still running when a new game starts or a save loads changes nothing in the new game. RE-2: a save whose history has the wrong shape is refused with a reason. RE-4: non-string ids are refused instead of HTTP 500. Damage to the Shadow, the Hollow Knight or the guardians needs the room where they are fought |
| `test_expansion_fixes_ai.py` | Regression tests for the review findings AI-1 to AI-10 on the dialogue pipeline, and for three content problems the integration runs saw with the real model. Each reproduces the failure (it failed before the fix) and checks what the fix keeps (the quest completable without the model, the verdict confirmation, ...) |
| `test_expansion_final_fixes.py` | Problems found in the final runs after the review fixes; each failed before its fix. Peace is not offered on an acknowledgement while a seal is dark; an explicit offer at two seals is still the player's offer; the greeting follows the phase; the real model's doubts after the key are never shown; a bare "no" is a refusal only after the key |
| `test_expansion_polish_ai.py` | Problems the final windowed runs showed with the real model; each failed before its fix: doubts after the iron key, the player's name with a form of address or another spelling, the persona after a phase change, the remembered turns of a crafted save, and Old Tomas repeating his hint |

What v3 added to the v2 files (test functions new since `928bb5e`):

| File | Added for v3 |
|---|---|
| `test_dafny_differential.py` | The three routes (`test_route_matches_model`, replacing the two v2 route tests); defeat; the second potion refused by both; the id maps and the model's world tables checked against `content/world.json`. The random part is now 300 sequences (a prefix of a route, then 60 random steps from the full action × argument × actor space) and 120 valid-biased walks of up to 120 steps (90 from points spread along the routes, 30 near their ends). A coverage test checks that the walks take every action and reach every victory |
| `test_engine.py` | The stolen-key route still reaches peace; a failed negotiation without the seals, then defeat (replacing the v2 test without trust) |
| `test_names.py` | The expansion's characters are reserved names; names that merely contain a reserved word are accepted; the default name in the game's prompt set |
| `test_narrator.py` | The recap of the two new endings (the verdict, the foes, the souls); a defeat away from the Shadow names what struck the player; `narrator_epilogue.v4`: the ending names, framings that contradict the ending or retell the record rejected and true ones accepted, blows against any foe counted, the player's name kept; the v3 area intro names the storey |
| `test_retrieval_prompts.py` | Every secret is gated; visible documents never carry a secret the character must not tell; each character sees its secrets only in their phase; the new gating keys; the rewritten documents carry the v3 facts; the v3 prompts exist and the old versions stay selectable |
| `test_saves.py` | Unsupported versions rejected; the slot list reports the version and compatibility, and with the world it catches a cheat the header hides |
| `test_server.py` | One swing counter for the Hollow Knight, the guardians and the Shadow; swing numbers not taken from other actions; the Hollow Knight can be talked to only in the throne room; the new world actions take their arguments over HTTP; the new NPC actions cannot be sent over HTTP; the slot list reports the save version. `test_full_playthrough_over_http_and_save_load` now plays the v3 peaceful route to `peaceful_victory`, with a save and a load on Level I |
| `test_validation.py` | The new proper nouns are known and invented ones are not; the fragments are items only the engine gives; claims of opening doors, lighting seals or ending the curse are false; perfect, passive, stative and progressive claims; conditions and negations of those claims are not claims; speaker labels with an article name |
| `test_workflow.py` | `prompt_set` "v2" restores the prompts the v2 evaluations measured |

### 2.1 What the v2 files check (v2, commit `928bb5e`)

This table was written for v2. The v2 test functions are still in these files, except the three
that the table above names as replaced and `test_forgiveness_after_theft_uses_the_trust_sentence`
of `test_workflow.py`, replaced by the trust confirmation's tests (this commit, §1.2). Some were adapted to the v3 world, such as the HTTP
playthrough.

| File | What it checks |
|---|---|
| `test_engine.py` | Scripted peaceful, combat, failed-negotiation and defeat routes; apology after theft; preconditions; NPC allowlist; duplicate rewards; brazier reset; no actions after an ending; potion cap; rollback on invariant violation; **peace still possible after blows have been exchanged**; **hypothesis** random action sequences from the start and from mid-game prefixes keep every invariant |
| `test_dafny_differential.py` | Real engine vs. the Dafny model compiled to Python: initial state, both routes, **300 random** and **100 valid-biased** sequences (60–80 steps, any action by any actor). Acceptance, resulting state and the verified `Inv` are compared after every step |
| `test_workflow.py` | Dialogue graph with a scripted fake LLM: polite vs. rude key requests, injection → template with no state change, special tokens never reach the prompt, false claim → retry → fallback, successful retry, hallucinated entity and secret leak rejected, model unavailable and timeout → fallback, low-confidence consequential intent downgraded, **unconfirmed consequential intent downgraded (no ending), confirmed one still applies, non-consequential intents skip the confirmation**, **a line contradicting an applied action is retried then replaced by the scripted line (the action stands), a consistent one is shown, and the check runs only after an action**, **every fixed action sentence passes the output checks in its game state; the model's follow-up is checked on its own (speaker label, own-name prefix, repeat of the fixed sentence, empty, false claim, secret split across both sentences), retried with specific feedback, and the sentence variant rotates**, NPC cannot trigger another NPC's actions, peaceful ending through dialogue, **whole quest without a model**, HW7 turn-graph shape |
| `test_narrator.py` | The epilogue recap for every route (peaceful, strike then peace, combat counts, theft and apology, brazier mistake, defeat, book, potion inside or outside the crypt) and for histories trimmed at the 200-entry limit; **property tests over random histories: the recap claims no event the history lacks, keeps places, order and counts**; framing checks: tables of sentences that must be rejected (retelling, other characters, contradicting the record or the ending) and of true sentences that must pass; fallback reasons (timeout, meta talk, unknown name, too long, model busy); the facts offered to the epilogue prompt per ending |
| `test_validation.py` | Injection pattern families, control-token stripping, length/delimiter limits, normal dialogue not flagged, malformed JSON rejected, unknown entities (incl. possessives and sentence openers), false-claim and leak detection, speaker labels vs. lead-ins ("The Vigil Verse tells us: …", "Listen, …" and "Sun, Moon, Star" are not speaker labels; "Varian:" and "Sir Aldric, Knight:" are), curly quotes and ellipses in the name check |
| `test_names.py` | The player's name: Unicode names accepted and NFC-normalised; empty → default; bad names (too long, control characters, brackets, colons, chat tokens, emoji, reserved character and role names, instruction-like text) fall back with a reason; the name survives save and load, shows in the save list, and saves from before the naming screen still load; a tampered name in a save is rejected, and a hand-edited name with a recomputed checksum is checked again on load; the name reaches the prompts only as delimited data, and a default-name game renders the earlier prompts unchanged; NPCs may not speak as the player; greetings generated with the fixed line as fallback, refusals still scripted; **review fixes**: names with ’ or digits are not unknown entities, "Zoë, listen: …" is not a speaker label, a player called "Rune" does not trip the item and ending checks ("the rune" still does), copied delimiters ("<Мира>") are removed from NPC lines and epilogues |
| `test_retrieval_prompts.py` | All prompts parse with ids; missing placeholder raises; character knowledge scope; progression gate; self-reference and hidden secrets |
| `test_saves.py` | Round trip; slot whitelist (path traversal); tampered checksum; recomputed checksum with an invalid state; corrupted and wrongly typed data; non-finite positions |
| `test_server.py` | Binds 127.0.0.1 only; token required; large/bad bodies rejected; player cannot call NPC actions over HTTP; **full playthrough over HTTP with save/load**; slot traversal blocked; dialogue with an absent NPC rejected; **numbered swings: each swing number deals damage once, a repeat or an older number is refused (`duplicate_swing`), bad numbers (0, negative, fractional, text, booleans, lists, too large, infinite, NaN) are refused (`bad_swing`), numbering restarts after a new game and after loading, six simultaneous requests with one number deal one blow, a fight without a number still works** |

## 3. Godot client tests (headless)

```bash
godot --headless --path godot -s tests/check_scripts.gd
godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd
godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd
godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd
```

| Suite | v4 run 4, the code of this commit (`docs/runs/v4_final_run4/logs/`; time from `status.txt`) | v4 run 3, the code of `4717983` (`docs/runs/v4_final_run3/logs/`; time from `status.txt`) | v4 run 2 (`docs/runs/v4_final_run2/logs/`) | v4 run 1 (`docs/runs/v4_final/logs/`) | v4 run 1 time (`status.txt`) | v3 result (`docs/runs/v3_final/logs/`) | v3 time (`status.txt`) | v2 result (`928bb5e`) |
|---|---|---|---|---|---|---|---|---|
| `check_scripts.gd` | `checked 37 scripts, 0 failed`; 1 s | `checked 37 scripts, 0 failed`; 0 s | `checked 37 scripts, 0 failed`; 0 s | `checked 37 scripts, 0 failed` | 0 s | `checked 37 scripts, 0 failed` | 0 s | 32 scripts, 0 failed |
| `test_client.gd` | `client tests: 329 passed, 0 failed`; 8 s | `client tests: 329 passed, 0 failed`; 9 s | `client tests: 329 passed, 0 failed`; 9 s | `client tests: 329 passed, 0 failed` | 9 s | `client tests: 329 passed, 0 failed` | 9 s | 125 passed, 0 failed |
| `test_interaction.gd` | `interaction tests: 241 passed, 0 failed`; 8 s | `interaction tests: 241 passed, 0 failed`; 8 s | `interaction tests: 241 passed, 0 failed`; 8 s | `interaction tests: 241 passed, 0 failed` | 9 s | `interaction tests: 241 passed, 0 failed` | 8 s | 143 passed, 0 failed |
| `test_levels.gd` | `level tests: 139 passed, 0 failed`; 7 s | `level tests: 139 passed, 0 failed`; 6 s | `level tests: 139 passed, 0 failed`; 6 s | **`level tests: 138 passed, 1 failed`** (exit 1); three reruns: `level tests: 139 passed, 0 failed` each | 6 s (the reruns' times were not recorded) | `level tests: 139 passed, 0 failed` | 6 s | new in v3 |

**v4: the level suite failed once in run 1, then passed three reruns; runs 2, 3 and 4 passed it.**
v4 changed nothing in `godot/` (`git diff 4d0170a -- godot/` is empty on the committed tree; the
trust confirmation changed no file there either), and
`test_levels.gd` was not changed. In run 1 one check failed: `FAIL: no frame of the opening stalls
for the bake (longest 13.7 ms, the bake 22.7 ms)`. This check (review fix GEO-4) opens the portcullis, takes the longest
frame while the navigation mesh is rebuilt, then times a full bake of the same mesh on one thread
as the reference, and requires `longest < full_ms * 0.5`. The limit in that run was 11.35 ms. The
suite was then run three more times, with nothing else running, and passed each time. In runs 2,
3 and 4 it passed the first time:

| Run | Reference bake, one thread | Longest frame of the opening | Main-thread part of the game's bake | Result |
|---|---|---|---|---|
| v4 run 1 (`docs/runs/v4_final/logs/godot_test_levels.txt`) | 22.7 ms | 13.7 ms | 12.23 ms | 138 passed, **1 failed** |
| v4 run 1, rerun 1 (`godot_test_levels_rerun1.txt`) | 46.3 ms | 16.3 ms | 14.311 ms | 139 passed, 0 failed |
| v4 run 1, rerun 2 (`godot_test_levels_rerun2.txt`) | 47.3 ms | 13.5 ms | 11.997 ms | 139 passed, 0 failed |
| v4 run 1, rerun 3 (`godot_test_levels_rerun3.txt`) | 48.2 ms | 16.4 ms | 14.53 ms | 139 passed, 0 failed |
| v4 run 2 (`docs/runs/v4_final_run2/logs/godot_test_levels.txt`) | 47.5 ms | 12.9 ms | 11.842 ms | 139 passed, 0 failed |
| v4 run 3 (`docs/runs/v4_final_run3/logs/godot_test_levels.txt`) | 42.6 ms | 14.1 ms | 12.868 ms | 139 passed, 0 failed |
| v4 run 4 (`docs/runs/v4_final_run4/logs/godot_test_levels.txt`) | 46.8 ms | 15.3 ms | 13.467 ms | 139 passed, 0 failed |
| v3 final (`docs/runs/v3_final/logs/godot_test_levels.txt`) | 47.2 ms | 15.0 ms | 13.064 ms | 139 passed, 0 failed |

* The longest frame was about the same in all four runs of run 1 (13.5–16.4 ms), and 12.9, 14.1
  and 15.3 ms in runs 2, 3 and 4. In the failing run the reference bake took about half as long
  as in the other six (42.6–48.2 ms), so the limit was lower.
* The cause was not established. The test's own comment records that the check failed in 5 of 8
  v3 runs before its reference was moved to its present place, after the paced frames.
* The check depends on timing. Three passing reruns and three passing runs do not show that the
  failure cannot recur; it is listed in §9.3.

The other v4 suites printed the same expected `Error parsing URL` lines as v3 (below), in each of
the four final runs (runs 1–4): three for `/save` and six for `/narrate` in `test_client.gd`,
three for `/narrate` in `test_interaction.gd`.

`--fixed-fps 60` only makes the runs faster. The suites run with no backend, so their requests
have no address, and Godot prints `ERROR: Error parsing URL`. This is expected:
* `test_client.gd` prints it three times for `/save` (the autosave after entering an area) and
  six times for `/narrate` (the ending screens);
* `test_interaction.gd` prints it three times for `/narrate`;
* in v2 each suite printed one `/narrate` line.

The v3 logs print the totals, not the single checks. There is no list of checks like v2's
`docs/runs/final_improvements/headless/test_interaction_verbose.txt`.

What the v3 suites check (from each script's header):
* **`check_scripts.gd`** loads every GDScript in the project and in `tests/` on the first frame,
  so parse errors and broken references fail the run.
* **`test_client.gd`**, v3 part:
  * every interactable's backend action;
  * the menus: the vials, the Seal of Truth, the Heart, and the vigil's second confirmation;
  * the dialogue confirmation (U2, `POST /confirm`);
  * refused requests (HTTP 200 with `ok` false) change nothing;
  * the foes' dispositions and the visuals that follow the state;
  * the journal's quest sections, the HUD's level and boss bar, the inventory's icons and Read;
  * the four ending scenes;
  * the epilogue's late or refused answer (review RC-5).
* **`test_interaction.gd`**, v3 part: see §3.2.
* **`test_levels.gd`** (new) checks the geometry against LEVEL_DESIGN.md and the rules contract
  (`docs/expansion_rules.md`, `content/world.json`):
  * the eighteen regions, their storeys and floors, and the region found by height (stacked
    rooms never mix);
  * the door table and the seven door nodes against `world.json`'s doors;
  * every physical crossing between two regions is a neighbour pair of `world.json`, with the
    right door: the builder's openings, and every walk along the navigation mesh between any
    two locations;
  * no path through a closed door on any storey, and the reachable set with every door closed;
  * the three stairs, walked up and down by the player's body and along navigation paths; the
    trapdoor;
  * the galleries' balustrade, solid floors between the storeys, the fall guard, the light
    budget, the visuals driven by the state, and the title screen's Level I build;
  * review fixes: no light of another storey reaches the player (GEO-3); a door's rebake does
    not stall a frame, and no trusted path leads through a door while its mesh is rebuilt
    (GEO-4).

Measurements printed by `test_levels.gd` (one headless run each, `godot_test_levels.txt`; v4:
run 1 and its three reruns, run 2, run 3, run 4):

| Measure | v3 | v4 run 1 | v4 run 1, reruns 1–3 | v4 run 2 | v4 run 3 | v4 run 4 |
|---|---|---|---|---|---|---|
| Full navigation rebake on one thread | 47.2 ms | 22.7 ms | 46.3 / 47.3 / 48.2 ms | 47.5 ms | 42.6 ms | 46.8 ms |
| Longest frame while the portcullis opens | 15.0 ms | 13.7 ms | 16.3 / 13.5 / 16.4 ms | 12.9 ms | 14.1 ms | 15.3 ms |
| Main-thread part of the game's bake | 13.064 ms | 12.23 ms | 14.311 / 11.997 / 14.53 ms | 11.842 ms | 12.868 ms | 13.467 ms |
| Navigation bake | 25.8 ms | 22.2 ms | 25.5 / 25.9 / 25.6 ms | 25.9 ms | 24.8 ms | 25.8 ms |
| Title-screen build (Level I) | 10.8 ms | 12.5 ms | 12.3 / 11.3 / 12.5 ms | 11.0 ms | 10.9 ms | 11.9 ms |
| Lights | Level I 38, Level II 20, Level III 24; Eastern Staircase 3, Hidden Staircase 4, chapel stair 2; the moon 1, the player 1; 3 of them cast shadows | the same in every run | the same | the same | the same | the same |

**v2 (commit `928bb5e`).** Result on the v2 code: `checked 32 scripts, 0 failed`,
`client tests: 125 passed, 0 failed` and `interaction tests: 143 passed, 0 failed` (§3.2). The
outputs are in `docs/runs/final_improvements/headless/`. Both test suites printed one
`ERROR: Error parsing URL: '/narrate'` line, for the same reason as above. In v2 the suites
also passed without `--fixed-fps 60`.

`check_scripts.gd` covers the test scripts since a parse error in the windowed input test went
unnoticed (DEVELOPMENT_LOG Phase 9). In v2, `test_client.gd` built the real castle and
checked:
* four regions and neutral door thresholds;
* door colliders follow the engine state (removed when open, re-blocking when closed);
* fountain key, rune and reliquary visuals follow the flags;
* braziers burn exactly as lit;
* used props are no longer interactable;
* the HUD, session mirror, inventory and journal panels, and UI-open tracking;
* the player save-record shape.

**Controls, selection, dialogue and ending screen** (v2: 66 checks, through the real input
map: `Input.action_press` and `Input.parse_input_event`):
* **Name:** the player's name in the HUD, inventory, journal and ending.
* **Movement:**
  * the left button is not bound to the attack key (world clicks go through the input
    router, §3.2);
  * walk 4.6 m/s and run 7.6 m/s;
  * arrow keys move relative to a turned camera;
  * smooth turning;
  * a jump clears a 0.6 m step and lands.
* **Collision:** the west wall and the closed portcullis stop the player, also when jumping.
* **Picking:**
  * the camera ray picks Sir Aldric, and nothing off the character;
  * hover highlights him and shows the name and the prompt;
  * there is no picking, line of sight or path to Elowen through the closed library wall,
    and a click there is refused as unreachable.
* **Click-to-walk:**
  * a click walks to Sir Aldric along the navigation mesh, stops in range and asks to talk;
  * a click in range talks at once, and [E] still works;
  * a movement key cancels the walk, and no conversation starts afterwards.
* **Doors:**
  * Old Tomas is unreachable while the portcullis is shut;
  * opening it queues the click until the mesh is rebuilt, then the walk goes through;
  * closing it removes the path again.
* **Review fixes:**
  * pausing mid-walk cancels the walk, and after Resume the player comes to rest;
  * from the top of the library table the walk steps down and reaches Elowen, while the
    same rule gives no path through the portcullis;
  * a reply from a closed conversation is not shown in the next one;
  * the player's meshes are on render layer 2, which the portrait camera skips;
  * a 24-character Latin or CJK name stays on screen;
  * the ending screen hides the area narration and the fallen Shadow's name tag.

  The pause and table-top checks were also run with their fixes reverted; they failed
  there.
* **Dialogue panel:**
  * portrait and name; Send and Close; no hover or clicks while talking;
  * a suggestion fills the box without sending; Send submits;
  * the log names the player;
  * Close and Esc restore the controls, the portrait stops rendering, and the player walks
    again.

### 3.1 Windowed input test (real window, real events, real model)

```bash
godot --path godot -- --input-test --shots=<dir>
```

`godot/tests/input_test.gd` (not exported) drives the visible 1600 × 900 window with
synthesized OS-level events:
* key presses and releases;
* mouse motion, buttons and the wheel;
* `warp_mouse` for the cursor;
* unicode key events for typing.

It runs against the real backend and the shipped model. The main menu types the name on the
naming screen first.

v4 run 4, the code of this commit: **65 passed, 0 failed** (`INPUT_TEST_RESULT passed=65 failed=0`
at 101.6 s; the step took 102 s, exit 0; `docs/runs/v4_final_run4/logs/input_test.txt`), the
first time, with no rerun, on AC power. The stair check that failed in run 3 read y=9.00, z=10.1.
The model was ready at 5.7 s (loaded in 2.43 s; the console kept that line and faiss's
"Successfully loaded faiss.", §9.3). The four typed turns all showed a model-written line: Sir
Aldric's answer to the name question "I remember the name you have spoken, stranger. You seek
entry to Castle Morvane? Speak your purpose." (`npc_dialogue.v4`, 7.0 s); a model answer about the
gate (8.1 s); the iron key with the fixed sentence and the follow-up "Aye, Élise, take it and go
forth to break the curse." (`npc_action_followup.v3`, 8.3 s); and the Hollow Knight's "I am the
Hollow Knight. I guard the throne... until someone remembers my name." Retrieval in these four
turns: 2 semantic (20.3 and 6.7 ms), 2 without retrieval, 0 fallbacks; the turn took 7.87 s at
the median (`docs/runs/v4_final_run4/logs/turns.txt`, turns from 01:38:44 to 01:39:50, on AC
power since 00:32:37 by `docs/runs/v4_confirm_timing/power_source_transitions.txt`). As in runs
1–3, `input_00_naming_screen.png` was not saved, and Godot printed 70 lines "ERROR: BUG, indexing
did not unpair geometries from light" after the result.

v4 run 3, the code of `4717983`: **64 passed, 1 failed** (`INPUT_TEST_RESULT passed=64 failed=1` at
107.1 s; exit 1 after 107 s; `docs/runs/v4_final_run3/logs/input_test.txt`). The failed check:
* `FAIL W climbs the second flight to the upper landing at 9 m (y=6.88, z=15.8)`. The test holds W
  until the player is past z 10.4, for at most 6 s (`walk(0.0, …, 6.0)` in
  `godot/tests/input_test.gd`), then requires y > 8.8 on the staircase. The walk timed out halfway
  up the second flight. In runs 1 and 2 and in v3 (and later in run 4) the same check read
  y=9.00, z=10.1.
* The screenshot taken right after it (`input_10_east_stair_upper_landing`, kept in `<scratch>`,
  not committed) shows the player in the middle of the clear stair, not caught on anything.
* The next checks passed: W walked on through the archway onto Level II, the HUD named the storey,
  and the walk back down both flights and the rest of the test passed.
* The test was then run three more times, with nothing else running: **65 passed**, 0 failed each
  (`INPUT_TEST_RESULT` at 109.7 s, 160.1 s and 130.4 s; the steps took 110 s, 161 s and 131 s;
  `input_test_rerun1.txt`–`rerun3.txt`, exit codes appended to `status.txt`). The stair check read
  y=9.00, z=10.1 in each.
* The power source changed during the reruns (found afterwards, for the confirmation check's
  timing; `docs/runs/v4_confirm_timing/power_source_transitions.txt`). The three routes and the
  first input test ran on AC power (AC from 15:32:38 to 18:38:17). The Mac switched to battery at
  18:38:17, during rerun 1: after its three turns with Sir Aldric and a few seconds before its
  last dialogue turn (the Hollow Knight's, which the turn log records as ending at 18:38:33 after
  12.8 s). Reruns 2 and 3 ran on battery, for which macOS Low Power Mode is set
  (`lowpowermode_by_source.txt` in the same folder). In the backend's turn log
  (`<data dir>/logs/dialogue.jsonl`) the four dialogue turns of the input test on AC took
  7.2–9.1 s; rerun 1's (18:37:21–18:38:33) 7.8–8.9 s and then 12.8 s for the last; reruns 2
  (18:39:22–18:41:14) and 3 (18:41:59–18:43:25) 11.0–15.2 s. All three reruns still passed 65 of
  65; this changes no result.
* The cause was not established. No client file changed in v4 (`git diff 24b01c3 -- godot` is
  empty). Like run 1's level-suite failure (§3), it is reported as a failure followed by passing
  reruns, not as a pass (§9.3).

In run 3 the model was ready at 5.6 s (loaded in 2.32 s, a line the console kept: fix A, §9.3).
The four typed turns all showed a model-written line: Sir Aldric's answer to the name question
"My memory serves only the gate, stranger. You are Élise, though I recall no purpose in your
presence yet." (`npc_dialogue.v4`, 7.5 s); a model answer about the gate (8.8 s); the iron key
with the fixed sentence and the follow-up "Élise, I grant this because your heart is true."
(`npc_action_followup.v3`, 8.0 s); and the Hollow Knight's "I am the Hollow Knight. I guard this
throne, until someone remembers my name." Retrieval in these four turns: 2 semantic (7.1 and
14.0 ms), 2 without retrieval, 0 fallbacks (`docs/runs/v4_final_run3/logs/turns.txt`). As in run 1,
`input_00_naming_screen.png` was not saved, and Godot printed 70 lines "ERROR: BUG, indexing did
not unpair geometries from light" after the result, in the first run and in each rerun.

v4 run 2: **65 passed, 0 failed** (`INPUT_TEST_RESULT passed=65 failed=0` at 104.2 s;
`docs/runs/v4_final_run2/logs/input_test.txt`); the model was ready at 5.2 s.

v4 run 1: **65 passed, 0 failed** (`INPUT_TEST_RESULT passed=65 failed=0` at 103.6 s; the
step took 104 s; `docs/runs/v4_final/logs/input_test.txt`). The model was ready at 5.3 s. The
four typed turns all showed a model-written line:
* "Hello, Sir Aldric. Do you remember my name?" → "Aye, stranger. I recall Élise. But do you
  seek entry here?" (`npc_dialogue.v4`, 6.8 s);
* "Then tell me, what lies beyond the gate?" → a model answer (`npc_dialogue.v4`, 9.9 s);
* the request for the key: Sir Aldric gave the iron key, with the fixed sentence and the model's
  follow-up "Go forth, Élise, and let the road to Isolde be smooth." (`npc_action_followup.v3`,
  9.4 s);
* the Hollow Knight: "I guard the throne. None shall take the decree."

Retrieval in these four turns: 2 semantic, 2 without retrieval, 0 fallbacks to BM25
(`docs/runs/v4_final/logs/retrieval_in_runs.txt`). The screenshots of the v4 runs were not
committed. As in v3, `input_00_naming_screen.png` was not saved ("Can't save PNG at path"), and after the result
Godot printed 70 lines "ERROR: BUG, indexing did not unpair geometries from light" (§9.1). The
rest of this section describes the v3 run of the same test script (`godot/` is unchanged since
v3).

v3 final run: **65 passed, 0 failed** (`INPUT_TEST_RESULT passed=65 failed=0` at 99.5 s; the
step took 100 s). The model loaded in 2.18 s. The log is
`docs/runs/v3_final/logs/input_test.txt`. The test's own log and the screenshots
`input_01`–`input_20` are in `docs/runs/v3_final/input_test/`.

The naming-screen capture `input_00_naming_screen.png` was not written: Godot printed
"Can't save PNG at path". The menu takes this capture, and in the code the screenshot folder
is created only later, by `input_test.gd`. No check depends on the image.

The quest steps up to the sun seal, and from the Eastern Staircase to the throne room, are
posted to the backend's `/action` endpoint, where the same rules apply as in play.

| Area | Checked with real input (v3) |
|---|---|
| Naming screen | one Esc closes it; Tab keeps the focus inside it; a reserved name is refused with a message ("That name belongs to someone else in this tale. Please choose another."); the box still takes keys after the refusal; typing "Élise" replaces it; the name reaches the game state and the HUD |
| Movement | W walks 4.64 m; Shift+S runs backwards at 7.60 m/s; the Left arrow strafes 2.73 m; Space jumps (1.09 m) and lands |
| Camera | holding the right button captures the mouse, dragging turns the camera (−0.70 rad), releasing frees the cursor; the wheel zooms (4.6 → 3.4) |
| Collision | the closed portcullis blocks the way (z = 8.52) (`input_01`) |
| Selection | the real cursor over Sir Aldric highlights him (`input_02`); a left click starts the walk (`input_03`); on arrival the dialogue opens (`input_04`) |
| Dialogue | three typed turns sent with Enter; the thinking indicator shows each time. Asked "Hello, Sir Aldric. Do you remember my name?", Aldric answered "Aye, my lady Élise. I recall you well enough to know that strangers are not welcome here." (model, 6.6 s). The second answer came from the model (8.5 s). The third turn asked for the key: `give_iron_key` was applied; the line was the fixed sentence "By my oath, I give you my iron key." and the model's follow-up (`npc_action_followup.v3`, 7.3 s) "Élise, go forth; the gate awaits you." Esc closes and returns the controls; walking works again (`input_05`, `input_06`) |
| Cancel, doors | pressing A cancels a click-walk; Old Tomas behind the closed portcullis cannot be walked to (`input_07`) |
| Eastern Staircase (new in v3) | with the sun seal open (`input_08`), W walks through the doorway onto the staircase (`input_09`), climbs the first flight to the south-east landing (y = 4.50), walks the south corridor at 4.5 m and climbs the second flight to the upper landing at 9 m (y = 9.00, `input_10`). Through the archway the backend moves the player to the Royal Galleries, and the HUD shows "Level II — The Forgotten Truth" (`input_11`). W walks back down both flights to y = 0.00 (`input_12`) |
| The Hollow Knight: Talk or Attack | in the throne room (`input_13`) the cursor over the Hollow Knight shows the choice (`input_14`); a click opens the Talk/Attack menu and attacks nothing (`input_15`); Talk walks to him and opens a peaceful conversation |
| Chat versus world | W, A, S, D, Space, F and E typed into the chat box move the player 0.001 m and attack nothing, and the letters land in the box (`input_16`); clicks on the history and on the knight are ignored (`ignored:ui`); a click on Send sends, and the model answers "I guard the throne. None shall take the decree." (`input_17`); no fight starts; a click right after Close does not reach the world (`ignored:ui_just_closed`); the controls come back |
| Combat | before any blow a click asks Talk/Attack again; Attack walks into reach and swings; the blow lands (60 → 40, damage number shown, `fight_hollow_knight`) and the boss bar shows him (`input_18`); five quick clicks give one swing and one blow (one request, the knight at 20); [E] still opens a conversation after the blows (`input_19`); Esc closes it; the last blow fells him, he plays his fall (`Death_C_Skeletons`) and the game goes on, the player at 76 health (`input_20`) |

After the result line Godot printed 70 lines "ERROR: BUG, indexing did not unpair geometries
from light" (§9.1).

**v2 (commit `928bb5e`).** Final v2 run: **55 passed, 0 failed**, 71.4 s. The log and the
screenshots `input_00`–`input_15` are in `docs/runs/final_improvements/input_test/`. The run
before the left-click combat work (32 checks, `input_00`–`input_07`) is kept in
`docs/runs/input_test/`.

| Area | Checked with real input (v2) |
|---|---|
| Naming screen | Esc closes it in one press; Tab keeps the focus inside it; a reserved name ("Narrator") is refused with a message; the box still takes keys after the refusal; typing "Élise" replaces it and Enter starts the game; the name reaches the game state and the HUD |
| Movement | W walks 4.56 m in 1 s; Shift+S runs backwards at 7.60 m/s; the Left arrow strafes 2.73 m; Space jumps and lands |
| Camera | holding the right button captures the mouse, dragging turns the camera (−0.70 rad), releasing frees the cursor; the wheel zooms (4.6 → 3.4) |
| Collision | the closed portcullis blocks the way |
| Selection | the real cursor over Sir Aldric highlights him; a left click starts the walk; on arrival the dialogue opens |
| Dialogue | three typed turns sent with Enter; the thinking indicator shows each time. Asked "Hello, Sir Aldric. Do you remember my name?", Aldric answered "I remember you, stranger. You are Élise. But why have you come to the gate?" (model, 6.0 s). The second answer came from the model (6.7 s). The third turn asked for the key: `give_iron_key` was applied, and the line after the fixed sentence was the scripted one (`model=false`, 9.8 s). Esc closes and returns the controls; walking works again |
| Cancel, doors | pressing A cancels a click-walk; Old Tomas behind the closed portcullis cannot be walked to |
| Crypt (set-up) | the remaining quest steps are posted to the backend's `/action` endpoint, where the same rules apply as in play, and the player is placed in the crypt (Shadow 60 HP) |
| The Shadow: Talk or Attack | the real cursor over the Shadow shows the choice cursor; a click opens the Talk/Attack menu and attacks nothing; Talk walks to the Shadow and opens a peaceful conversation |
| Chat versus world | W, A, S, D, Space, F and E typed into the chat box move the player 0.001 m and attack nothing, and the letters land in the box; clicks on the history and on the Shadow during the conversation are ignored (`ignored:ui`); a click on Send sends, and the model answers "I am the Shadow. Once I was Corvin, but now I guard this place."; no fight starts; a click right after Close does not reach the world (`ignored:ui_just_closed`); the controls come back after the panel closes |
| Combat | before any blow a click asks Talk/Attack again; Attack walks into reach and swings; the blow lands (Shadow 60 → 40, damage number shown); five quick clicks give one swing and one blow (one request, Shadow 20); [E] still opens a conversation after the blows; Esc closes it; the last blow ends the fight and the Shadow plays its defeat animation (`Death_C_Skeletons`) |

The v2 screenshots were also inspected by eye. Problems found that no check asserted were
fixed:
* the hover glow tinted the whole character beige; it is now an edge outline;
* the portrait first showed only the top of the helmet;
* in the first run with combat, each hit spark was drawn as a 1 m opaque square in front of
  the Shadow (`input_13`). The sparks now keep the particle scale (5–12 cm) and fade;
  `input_13_attack_hit.jpg` shows the fixed version.

A diagnostic render with the player 1.1 m from Sir Aldric confirmed that the portrait shows
his face, not the player's back.

Two earlier windowed runs of that phase failed for reasons in the test, not the game:
* a parse error in the test script left the game at the naming screen until the time-out;
* a 0.25 m slide was counted as movement from typed keys. The conversation had opened on
  arrival while the walk was still easing to a stop, so the check now waits until the
  player is at rest.

### 3.2 Input router, combat, doors, ceilings and camera (headless)

v3: `godot/tests/test_interaction.gd` (not exported), **241 passed, 0 failed**. Its header
lists the v2 areas (input-event propagation, interaction priorities, combat versus chat, the
shared door builder, ceilings and the camera) and these v3 additions:
* **v3 combat (G21):** the Hollow Knight (Talk or Attack until he is fought) and the stone
  guardians (always hostile) are fought with their own engine actions and the shared swing
  numbers; each foe has its health bar; the fallen Shadow opens the way to the Heart, and
  destroying the Heart ends the game.
* **Review fixes:**
  * the Heart is seen trembling before it shatters (RC-2);
  * a fatal vial leaves the player dead (RC-3);
  * a double click on "Take up the vigil" does not answer its confirmation (RC-1);
  * a click walks to every object and uses it, the fountain from all sides (RC-4, GEO-2);
  * no door's [E] works through a wall (GEO-5);
  * the camera never goes through a ceiling the head touches (GEO-1).

The v3 log prints only the total. The counts inside the v2 list below (rays, poses, frames,
coordinates) are v2 numbers and were not printed again.

**v2 (commit `928bb5e`).** The suite built the real castle and drove it the way §3 does: real
input events through `Input.parse_input_event`, so the GUI gets each event before the world. A
stand-in replaces the backend's `fight_shadow` with the engine's numbers (20 damage, 15 back,
60 HP) and records every swing number it receives. Final v2 run: **143 passed, 0 failed**. The
list of checks is in `docs/runs/final_improvements/headless/test_interaction_verbose.txt`.

* **Navigation map.** After start-up the map has the open portcullis and seal. A door opened
  one physics step after a bake still reaches the map.
* **The Shadow before a fight** (talk or attack):
  * hovering shows the choice cursor and glow, and the prompt offers both;
  * a click opens the Talk/Attack menu, attacks nothing and starts no walk. Talk has the
    focus, so Enter or Space never starts a fight;
  * a click beside the menu cancels it without reaching the world; Esc cancels it without
    opening the pause menu;
  * clicking Talk walks into reach and opens a peaceful conversation.
* **Chat versus world:**
  * W, A, S, D, Space, E, F, I and J typed into the chat box go into the box ("wasd efij").
    They move, attack and open nothing, although the held W does reach the input map;
  * Enter sends and keeps the chat open, and Send sends;
  * clicks on the text box, the history and Send never reach the world; a click on the
    Shadow during the conversation neither attacks nor opens the menu;
  * the click on Close and the next one go no further;
  * the controls return after the conversation closes, and the player walks again.
* **Combat:**
  * Attack from out of reach walks to the Shadow and swings on arrival, playing an attack
    animation. No damage request is sent until the blade lands, then exactly one, numbered;
  * the hit shows a damage number, the Shadow's hit reaction, its counter-attack and the
    player's hit reaction. Both health bars follow the state (40, 85);
  * once a blow has landed, a click attacks, with the attack cursor and a red glow;
  * six rapid clicks give one swing and one blow (`attack`, then `cooldown` five times);
  * a conversation opened mid-swing cancels it with no damage. A movement key, a
    conversation or the inventory ends an approach, and no blow follows;
  * [E] still talks after blows; F attacks in reach and is one blow. The landed swings were
    numbered 1, 2 and 4 (3 was cancelled).
* **Line of sight:**
  * with a wall in between, the Shadow is out of reach: the click hits the wall, and F
    strikes nothing;
  * the closed seal hides the Shadow from the mouse, and Attack through it is refused
    without turning the Shadow hostile. With the seal open, Attack walks into the crypt;
  * Sir Aldric is never a sword target. A click on him talks, and F near him swings at the
    air with no request.
* **Review fixes:**
  * F works while the right button turns the camera;
  * F during an approach does not start an air swing, and the approach still swings on
    arrival;
  * a click waiting for the map rebuild is dropped when the player moves by hand.
* **Camera input.** The right button turns the camera, and a left click meanwhile does
  nothing (`ignored:camera`); the wheel zooms and triggers nothing, and does not zoom over
  the conversation.
* **Objects.** The use cursor shows over the chest; a click on it walks there and opens it.
* **Doors:**
  * the library leaf (740 vertices) spans the opening exactly (x −1.000 to 1.000, y 0 to
    2.750) and hangs on the wall face (z −0.987 to −0.213);
  * between 0° and 90° no vertex of the leaf enters the wall (0 positions, 0.000 m deep).
    The hinge is the jamb's edge on the wall face;
  * for all three doors at 50 %, the physics body's whole transform follows the drawn leaf,
    and point queries find the collider where the leaf is drawn, not where it was;
  * the same state arriving again keeps the door moving. Each door finishes on time (84,
    121 and 133 frames for 1.4, 2.0 and 2.2 s);
  * the open library door and seal let the player through (x = −22.17, 22.17). Closed, they
    stop walking and jumping at the leaf (x = −16.08, 15.38).
* **Ceilings and camera:**
  * the player and the camera collide with ceilings, and a jump stops with the head at
    8.00 m;
  * 3 990 upward rays over every hall: none sees the sky, none hits above 8.6 m;
  * camera sweep at full zoom: 992 poses, the camera never behind or inside geometry. These
    are 31 standing spots (5 of 36 lie inside props) × 8 directions × 4 pitches;
  * 192 rays beside 32 arcade-pillar sides: none passes through;
  * the title-screen camera path is never inside the castle's geometry, with nothing within
    6 m in front of it.
* **Endings:**
  * the last blow ends the fight and the Shadow plays its defeat animation;
  * after the ending the world takes no clicks;
  * an ending that arrives while the Talk/Attack menu is open closes it;
  * a fatal counter-attack leaves the player lying dead (`Death_A`).

With the 11 review fixes of v2 reverted (DEVELOPMENT_LOG Phase 9), 19 of these checks fail
(`docs/runs/final_improvements/headless/test_interaction_with_fixes_reverted.txt`).

### 3.3 Visual probe: gaps, lighting and frame time (real window, GPU)

```bash
godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<dir> --label=<name>
```

`godot/tests/visual_probe.gd` (not exported) builds the world without a backend and puts the
camera at fixed poses in every area. It renders each pose at 1600 × 900 and records:
* **gap pixels:** the same view drawn again on a pure magenta background with no fog and a
  linear tonemapper, counting magenta pixels, i.e. places where the view leaves the castle;
* **mean brightness** (Rec. 709 luma) and the share of near-black pixels;
* **GPU render time and draw calls,** averaged over 90 frames with V-Sync off.

v4 run 4, the code of this commit (`docs/runs/v4_final_run4/logs/visual_probe.txt`): exit 0, Vulkan
1.2.334 on the Apple M4, 39 poses (`PROBE_DONE 39`) and 10 door poses. No pose where no sky is
expected has a gap pixel (0 of 28); the door poses are as in runs 1 and 3 (nine with 0 gap
pixels, `door_library_half_courtyard` 4 668); GPU 5.42–7.91 ms per frame; up to 2 279 draw calls
(computed from the `PROBE` lines); 70 lines "ERROR: BUG, indexing did not unpair geometries from
light", the same count as in the visual-probe logs of runs 1–3 (an engine message; the probe
exited 0). Its images are in `<scratch>`, not committed.

v4 run 3, the code of `4717983` (`docs/runs/v4_final_run3/logs/visual_probe.txt`): exit 0, Vulkan
1.2.334 on the Apple M4, 39 poses (`PROBE_DONE 39`) and 10 door poses. No pose where no sky is
expected has a gap pixel (0 of 28); the door poses are as in run 1 (nine with 0 gap pixels,
`door_library_half_courtyard` 4 668); GPU 5.47–7.97 ms per frame; up to 2 281 draw calls
(computed from the `PROBE` lines); 70 lines "ERROR: BUG, indexing did not unpair geometries from
light" after `PROBE_DONE`. Run 2 (`docs/runs/v4_final_run2/logs/visual_probe.txt`) exited 0 with
the same gap counts. Run 1's images were not kept; run 2's were overwritten by run 3's, which
are in `<scratch>`, not committed.

v4 run 1 (`--label=v4final`, `docs/runs/v4_final/logs/visual_probe.txt`): Vulkan 1.2.334 on
the Apple M4, 39 poses (`PROBE_DONE 39`) and 10 door poses. The probe's images were not kept.
* **Gaps.** No pose where no sky is expected has a gap pixel (0 of 28). Nine door poses have 0
  gap pixels; the tenth, `door_library_half_courtyard`, has 4 668, the courtyard's open sky, the
  same count as in v3 and as `courtyard_door_open`. The sky poses have 0 to 168 868 sky pixels
  (`courtyard_up`).
* **Per level** (computed from the `PROBE` lines): Level I, 19 poses, GPU 5.52–8.56 ms, 123–2 198
  draw calls, mean luma 0.114–0.271, near-black share 0–0.104; Level II, 11 poses, 5.60–7.77 ms,
  157–2 280, 0.123–0.251, 0–0.020; Level III, 9 poses, 5.69–6.35 ms, 390–1 692, 0.061–0.136,
  0.037–0.290 (`crypt_up`).
* v4 changed nothing in `godot/`. The differences from the v3 numbers below are differences
  between two single runs of the same scenes, not a change of the game.
* After `PROBE_DONE` Godot printed 70 lines "ERROR: BUG, indexing did not unpair geometries from
  light", as in v3.

The table and the notes below are the v3 run.

v3 final run: Vulkan 1.2.334 on the Apple M4, 39 poses (`PROBE_DONE 39`) and 10 door poses
(`docs/runs/v3_final/logs/visual_probe.txt`). The probe's images were not kept; only the
numbers are. Poses marked "sky expected" (`SKY_POSES` in the script) take in the courtyard's
open centre (SPEC M5) or a window in the outer wall, so their gap pixels are sky, not holes.
The level is the one the probe logged for the camera's position.

| Pose | Level | Sky expected | Gap pixels | Mean luma | Near-black share | GPU ms | Draw calls |
|---|---|---|---|---|---|---|---|
| gate_spawn | I | no | 0 | 0.2289 | 0 | 7.722 | 2 198 |
| gate_up | I | no | 0 | 0.2133 | 0 | 7.965 | 1 929 |
| gate_corner_up | I | no | 0 | 0.1256 | 0.0077 | 6.845 | 1 060 |
| barracks | I | yes | 3 228 | 0.18 | 0 | 5.692 | 174 |
| barracks_up | I | yes | 2 368 | 0.1408 | 0.0053 | 5.771 | 182 |
| courtyard_library_door | I | no | 0 | 0.2717 | 0 | 6.431 | 434 |
| courtyard_center | I | yes | 304 | 0.2476 | 0.0016 | 7.618 | 1 621 |
| courtyard_up | I | yes | 168 868 | 0.1882 | 0.0008 | 7.389 | 1 122 |
| courtyard_east_wall | I | yes | 0 | 0.2262 | 0 | 5.99 | 313 |
| courtyard_stair_seal | I | yes | 0 | 0.1702 | 0 | 6.38 | 867 |
| courtyard_door_open | I | yes | 4 668 | 0.2832 | 0 | 6.458 | 525 |
| library | I | no | 0 | 0.2102 | 0 | 6.455 | 272 |
| library_up | I | no | 0 | 0.1881 | 0.1054 | 6.783 | 258 |
| library_door_inside | I | no | 0 | 0.2597 | 0 | 8.019 | 2 131 |
| chapel | I | no | 0 | 0.1918 | 0.0308 | 5.861 | 400 |
| chapel_up | I | no | 0 | 0.1778 | 0.0167 | 5.962 | 352 |
| east_stair_foot | I | no | 0 | 0.1149 | 0.0416 | 5.514 | 123 |
| east_stair_landing | I | no | 0 | 0.2029 | 0.0005 | 6.466 | 1 835 |
| east_stair_top | II | no | 0 | 0.2376 | 0.0008 | 5.888 | 619 |
| gallery_east | II | yes | 38 312 | 0.2221 | 0.0028 | 7.163 | 1 044 |
| gallery_balustrade | II | yes | 74 172 | 0.2041 | 0 | 7.6 | 1 665 |
| royal_hall | II | no | 0 | 0.1945 | 0 | 8.092 | 2 279 |
| royal_hall_up | II | no | 0 | 0.1651 | 0 | 7.08 | 1 212 |
| bedchamber | II | yes | 3 560 | 0.1197 | 0.0317 | 5.727 | 157 |
| alchemy_lab | II | yes | 3 908 | 0.2124 | 0 | 6.526 | 458 |
| hall_of_memories | II | no | 0 | 0.1926 | 0 | 6.285 | 458 |
| throne_room | II | no | 0 | 0.2528 | 0 | 5.941 | 279 |
| throne_room_up | II | no | 0 | 0.2531 | 0 | 6.295 | 160 |
| hidden_stair_top | II | no | 0 | 0.1939 | 0 | 6.94 | 2 146 |
| hidden_stair_mid | I | no | 0 | 0.1236 | 0.0279 | 6.361 | 1 707 |
| hidden_stair_bottom | III | no | 0 | 0.091 | 0.0947 | 5.81 | 1 212 |
| catacombs | III | no | 0 | 0.1125 | 0.1537 | 5.558 | 454 |
| catacombs_up | III | no | 0 | 0.0886 | 0.1893 | 5.338 | 390 |
| chapel_stair_foot | III | no | 0 | 0.1296 | 0.1916 | 5.681 | 525 |
| lost_souls | III | no | 0 | 0.0668 | 0.2262 | 5.692 | 529 |
| guardians_hall | III | no | 0 | 0.071 | 0.2293 | 6.382 | 1 692 |
| crypt | III | no | 0 | 0.0964 | 0.1931 | 6.413 | 1 040 |
| crypt_up | III | no | 0 | 0.0611 | 0.2884 | 6.301 | 1 476 |
| heart_chamber | III | no | 0 | 0.1383 | 0.0354 | 5.688 | 666 |

| Level | Poses | GPU ms | Draw calls | Mean luma | Near-black share |
|---|---|---|---|---|---|
| I | 19 | 5.51–8.02 | 123–2 198 | 0.115–0.283 | 0–0.105 |
| II | 11 | 5.73–8.09 | 157–2 279 | 0.120–0.253 | 0–0.032 |
| III | 9 | 5.34–6.41 | 390–1 692 | 0.061–0.138 | 0.035–0.288 |

* **Gaps.** No pose where no sky is expected has a gap pixel (0 of 28). The poses that look at
  the sky have 0 to 168 868 sky pixels; the most is `courtyard_up`, which looks up into the
  open courtyard.
* **Lighting.** Level III is the darkest storey, by design (LEVEL_DESIGN.md, "Known limitations
  of the build"): mean luma 0.061–0.138 and up to 28.8 % near-black pixels (`crypt_up`).
  Levels I and II stay between 0.115 and 0.283.
* **GPU time.** 5.34–8.09 ms per frame. The most draw calls (2 279) are in `royal_hall`. These
  are single measurements on one machine, not a benchmark.
* **Doors.** Ten poses show a door during or after its animation: the library door at 25 %,
  50 % and fully open; the portcullis, the stair seal, the hidden door, the prison gate and the
  Heart door at 50 %; the chapel trapdoor at 50 % from above and from below. Nine have 0 gap
  pixels. The tenth,
  `door_library_half_courtyard`, has 4 668: the open sky over the courtyard, the same count as
  `courtyard_door_open`, which uses the same camera and expects sky. In v2 the same pose had
  688 (`docs/runs/final_improvements/probe/final_probe.json`).
* **Compared with v2.** The v3 castle is a different building: three storeys, and the
  courtyard open to the sky again (M5). Poses with v2 names are not the same views, and no
  before/after pair was measured in v3. The v2 table is below.

After `PROBE_DONE` Godot printed 70 lines "ERROR: BUG, indexing did not unpair geometries from
light" (§9.1).

**v2 (commit `928bb5e`).** The probe put the camera at 14 fixed poses, four of them looking up.
It was run on the code before that phase (`before`) and on its final code (`final`), on the
same machine. The data and selected screenshots are in `docs/runs/final_improvements/probe/`.

| Pose | Gap pixels before → final | Mean luma before → final | Near-black share before → final | GPU ms before → final |
|---|---|---|---|---|
| gate_spawn | 0 → 0 | 0.287 → 0.228 | 0 → 0 | 6.05 → 5.52 |
| gate_up | **583 572 → 0** | 0.184 → 0.210 | 0 → 0 | 5.39 → 5.72 |
| gate_corner_up | **28 828 → 0** | 0.136 → 0.131 | 0.007 → 0.008 | 5.64 → 5.57 |
| courtyard_library_door | 0 → 0 | 0.310 → 0.271 | 0 → 0 | 5.39 → 5.57 |
| courtyard_center | 1 332 → 848 | 0.240 → 0.257 | 0.010 → 0.002 | 5.94 → 5.42 |
| courtyard_up | **794 148 → 1 296** | 0.200 → 0.201 | 0 → 0 | 5.56 → 5.52 |
| courtyard_east_wall | **175 388 → 0** | 0.267 → 0.241 | 0 → 0 | 5.77 → 5.69 |
| courtyard_door_open | 5 596 → 688 | 0.294 → 0.264 | 0 → 0 | 5.62 → 4.85 |
| library | 0 → 0 | 0.167 → 0.204 | 0.004 → 0.000 | 5.85 → 5.76 |
| library_up | 0 → 0 | 0.111 → 0.188 | 0.187 → 0.107 | 5.72 → 5.12 |
| library_door_inside | 0 → 0 | 0.193 → 0.249 | 0.002 → 0.001 | 6.33 → 5.72 |
| crypt | 1 588 → 0 | 0.143 → 0.179 | 0.158 → 0 | 5.93 → 5.49 |
| crypt_up | 6 848 → 0 | 0.085 → 0.151 | 0.420 → 0.001 | 5.77 → 5.57 |
| crypt_seal_inside | 0 → 0 | 0.135 → 0.162 | 0.167 → 0 | 6.26 → 5.77 |

* **Gaps.** No sky showed through any ceiling. The 688–1 296 pixels left in three courtyard
  views were the windows of the outer north wall, which open to the outside by design
  (`final_courtyard_up_gaps.jpg`, `final_courtyard_door_open_gaps.jpg`).
* **Lighting.** The crypt and the library got brighter, and the near-black share in the crypt
  fell from 42 % to 0.1 % looking up. The gate hall got a little darker at the spawn point
  (the moon light was gone). It was lit by the chandeliers and torches.
* **GPU time.** 5.39–6.33 ms per frame before, 4.85–5.77 ms after; the highest draw-call
  count went from 672 to 803. The ceilings did not slow rendering down on this machine.

Five more v2 poses stopped a door half-way through its animation:
* the library door at 25 %, 50 % and fully open, seen from inside and from the courtyard;
* the portcullis half raised;
* the crypt seal half sunk.

Their screenshots (`final_door_*.jpg`) show each leaf attached to its frame. Four of the
poses had 0 gap pixels. The fifth, the library door at 50 % seen from the courtyard, had the
same 688 window pixels as `courtyard_door_open`, which uses the same camera.

### 3.4 Routes in a real window (from the editor build)

v3: the final evidence has one route run from the editor build: the check of the screenshot
fix (§9.1). The combat route was started in an 800 × 450 window. The log shows "window was
resized to 800x450; restoring 1600x900 before the screenshot" and
`AUTOPLAY_RESULT route=combat ending=combat_victory expected=combat_victory failures=0` at
115.4 s, and all 25 screenshots were 1600 × 900
(`docs/runs/v3_final/development/resize_test_stdout.txt`, `screenshot_sizes.txt`). The three
routes of the exported app are in §5.

**v2 (commit `928bb5e`).**

```bash
godot --path godot -- --autoplay --route=peaceful --quit-after --shots=<dir>
godot --path godot -- --autoplay --route=combat --quit-after --shots=<dir>
```

The v2 autoplay reached the Shadow the way a player does:
* the cursor hovers the Shadow;
* a left click opens the Talk/Attack menu;
* a click on Attack makes the approach and lands the first blow.

The combat route then kept clicking the Shadow until it fell. The peaceful route pressed
[E] after the blow and talked the Shadow into peace.

Results on the v2 final code:
* peaceful: `AUTOPLAY_RESULT ending=peaceful_victory failures=0` (90.6 s);
* combat: `AUTOPLAY_RESULT ending=combat_victory failures=0` (93.0 s). The approach started
  6.9 m from the Shadow, and the three blows took it 60 → 40 → 20 → 0 while the player went
  100 → 85 → 70. The recap says "you struck the Shadow three times".

Logs and the combat screenshots are in `docs/runs/final_improvements/autoplay_editor/`.

## 4. Formal verification (Dafny)

```bash
tools/verify.sh
```

v4, run 4, the code of this commit (Dafny 4.11.0): `Dafny program verifier finished with 198
verified, 0 errors`; 21 s in total. The regenerated translation is byte-identical to the
committed one (`generated_py changed after verify.sh: 0 files`). Logs:
`docs/runs/v4_final_run4/logs/dafny.txt` and `status.txt`.

v4, run 3 (Dafny 4.11.0): `Dafny program verifier finished with 198 verified, 0 errors`; 20 s
in total. The regenerated translation is byte-identical to the committed one (`generated_py
changed after verify.sh: 0 files`). Logs: `docs/runs/v4_final_run3/logs/dafny.txt` and
`status.txt`. Runs 2 and 1 gave the same result in 21 s and 24 s
(`docs/runs/v4_final_run2/logs/`, `docs/runs/v4_final/logs/`). v4 changed nothing in `verification/` or `backend/engine/` (`git diff 24b01c3`; the trust confirmation changed neither), so the proofs
are those of v3.

v3 (Dafny 4.11.0): `Dafny program verifier finished with 198 verified, 0 errors`, then the
model was translated to Python (`verification/generated_py/`); 21 s in total. The regenerated
translation is byte-identical to the committed one (`generated_py changed after verify.sh: 0
files`). Logs: `docs/runs/v3_final/logs/dafny.txt` and `status.txt`.

`verification/GameRules.dfy` models the expansion's state machine. Its lemmas include:
* one lemma per action that the action preserves `Inv` (`InvTalkTo` … `InvAcknowledgeSacrifice`),
  then `StepPreservesInv`, `RunPreservesInv` and `ReachableStatesAreValid`;
* `TransitionSafety`, `NpcAuthority`, `PlayerAloneNeverGetsIronKey`,
  `PlayerAloneNeverGetsNpcFlags`, `PlayerAloneNeverMakesPeace`;
* `EndingIsAbsorbing`, `EndingConditions`, `ReachableEndingConditions`;
* the three routes, `PeacefulRouteWins`, `CombatRouteWins` and `VigilRouteWins`, proved in
  segments.

`Inv` includes `OneVerdict` (at most one verdict on Sir Aldric). What the lemmas state is in
RESPONSIBLE_AI.md §3. The Python translation used by the differential tests (§2) is
regenerated by the same script.

v2 (commit `928bb5e`): `189 verified, 0 errors`, 29 s in total.

## 5. End-to-end: automated playthrough of the exported app

`godot/scripts/autoplay.gd` plays the game through the entry points a human uses:
* walking into areas and the interact key [E];
* left clicks on characters and objects, then the walk there;
* typing into the dialogue box and pressing Enter;
* the menus: Talk/Attack, the vials, the Seal of Truth, the Heart, and a character's
  confirmation question;
* the journal and inventory keys, and combat clicks.

It never calls a state-changing backend endpoint itself. Long moves are teleports from one
location into the next, just across the doorway between them. So every change of location is
still requested from the backend by the game's own border check and validated there (adjacent
locations and open doors only). Inside a location the player is put next to what is used.
Dialogue is free text answered by the real local model. Each conversation is retried with
rephrasings if needed, and every attempt is logged.

**v4 run 4, the code of this commit.** The rebuilt app (`4717983` plus the trust confirmation),
with the v4 defaults, inside the offline sandbox, run as in run 3. The report is
`docs/runs/v4_final_run4/offline_test_report.txt`, the app's output
`docs/runs/v4_final_run4/offline_run_stdout.txt`, the autoplay logs
`docs/runs/v4_final_run4/autoplay_log_<route>.txt`. The 114 screenshots, all 1600 × 900
(`status.txt`), were not committed.

| Route | Ending | Duration | Screenshots | Conversations | Turns, health at the end |
|---|---|---|---|---|---|
| peaceful | `peaceful_victory` | 226 s; `AUTOPLAY_RESULT` at 224.7 s | 66 | 7 | 79, 100/100 |
| combat | `combat_victory` | 113 s; at 112.0 s | 25 | 3 | 56, 26/100 |
| vigil | `eternal_guardian` | 124 s; at 122.2 s | 23 | 4 | 58, 76/100 |

* The script exited 0 after 463 s (`status.txt`; run 3: 469 s). Every route exited 0 with
  `failures=0`, and each conversation goal was reached on the first attempt (the report's
  conversation summaries, 5.3–14.3 s each). The model was ready 7.4 s, 5.3 s and 5.0 s after
  launch.
* The backend's turn log of these runs (`docs/runs/v4_final_run4/logs/turns.txt`, turns from
  01:28:07 to 01:34:59) has 17 dialogue turns: 14 answered with semantic retrieval, 3 without
  retrieval, 0 fallbacks to BM25; 11 showed a model line, and the three verdict intents
  (`forgive_aldric`, `condemn_aldric`, `enlist_aldric`) were answered without the model, as in
  run 3. The retrieve node took 7.2 ms at the median (3.4–18.1 ms, n = 14; run 3: 7.8 ms); the
  intent decision 2820 ms and the generation 4551 ms at the median; a whole turn 8.08 s at the
  median (run 3: 7.99 s).
* No route snatches the key (each is given it by Sir Aldric, the `iron_key` conversation; the
  autoplay logs and the stdout have no `steal` or `forgive_player`), so the trust confirmation,
  which is asked only after the theft, does not come up on the routes. It was checked in the same
  build by the frozen-backend smoke test of §6.
* The console (`offline_run_stdout.txt`) has every narrator line of the file log for these
  starts, but not the peaceful route's model-load line, nor faiss's "Successfully loaded faiss."
  in any of the three routes (the residual of defect A, §9.3).
* The peaceful and combat epilogues had a model-written framing; the vigil route's framing was
  rejected, and its epilogue showed the scripted opening and closing (`epilogue framing
  fallback: ValueError contradicts_ending:Corvin remains` in `offline_run_stdout.txt`).
* The Mac was on AC power throughout, with Low Power Mode off (`status.txt`: `'AC Power';
  lowpowermode 0` at the start and the end; `docs/runs/v4_confirm_timing/power_source_transitions.txt`
  has no switch after "2026-12-09 00:32:37 AC").

**v4 run 3, the code of `4717983`.** The rebuilt v4 app, with the v4 defaults (semantic retrieval,
few-shot intent decision), inside the offline sandbox: `REPORT=… STDOUT_LOG=…
tools/offline_test.sh <scratch dir>`, one launch per route. The report is
`docs/runs/v4_final_run3/offline_test_report.txt`, the app's output
`docs/runs/v4_final_run3/offline_run_stdout.txt`, the autoplay logs
`docs/runs/v4_final_run3/autoplay_log_<route>.txt`. The 114 screenshots, all 1600 × 900
(`status.txt`), were not committed: v4 did not change the game's visuals, and the v3 set is in
`docs/screenshots/`.

| Route | Ending | Duration | Screenshots | Conversations | Turns, health at the end |
|---|---|---|---|---|---|
| peaceful | `peaceful_victory` | 230 s; `AUTOPLAY_RESULT` at 229.0 s | 66 | 7 | 79, 100/100 |
| combat | `combat_victory` | 114 s; at 112.8 s | 25 | 3 | 56, 26/100 |
| vigil | `eternal_guardian` | 122 s; at 121.9 s | 23 | 4 | 58, 76/100 |

* Every route exited 0 with `failures=0`, and each conversation goal was reached on the first
  attempt (the report's conversation summaries, 5.3–15.3 s each, including the simulated typing).
  The model was ready 8.7 s, 5.5 s and 5.3 s after launch.
* Together the routes entered all 18 locations (peaceful 17, combat 14, vigil 15), and every
  conversation was opened by a click and a walk (`arrived`), as in run 1.
* Of the 14 typed turns, 11 showed a model-written line (`model=true`). The other three were the
  fixed confirmation questions of the three verdicts. Tomas's hint was model-written.
* The backend's turn log of these runs (`docs/runs/v4_final_run3/logs/turns.txt`) has 17
  dialogue turns: 14 answered with semantic retrieval, 3 without retrieval, 0 fallbacks to BM25.
  The retrieve node took 7.8 ms at the median (3.4–17.8 ms, n = 14), against 930.8 ms in run 1
  and 857.4 ms in run 2 (each run's `logs/turns.txt`; defect B and fix B, §9.3). A whole turn took
  7.99 s at the median (9.34 s in run 1, 8.97 s in run 2).
* The console (`offline_run_stdout.txt`) has the dialogue model's load line in each route and
  49 narrator lines, which run 1's console lacked (defect A, §9.3).
* The combat route's epilogue showed the scripted opening and closing: the model's framing was
  rejected (`epilogue framing fallback: ValueError unknown_entity:The Violet Shadow` in
  `offline_run_stdout.txt`). The peaceful and vigil epilogues had a model-written framing.

**v4 run 2** (with fix A): PASS on the three routes, peaceful 233 s, combat 121 s, vigil 129 s, 0
non-loopback endpoints (`docs/runs/v4_final_run2/offline_test_report.txt`).

**v4 run 1** (before fixes A and B), kept as history. The report is
`docs/runs/v4_final/offline_test_report.txt`, the app's output
`docs/runs/v4_final/offline_run_stdout.txt`, the autoplay logs
`docs/runs/v4_final/autoplay_log_<route>.txt`; the 114 screenshots were not committed.

| Route | Ending | Duration | Screenshots | Conversations | Turns, health at the end |
|---|---|---|---|---|---|
| peaceful | `peaceful_victory` | 228 s; `AUTOPLAY_RESULT` at 227.5 s | 66 | 7 | 79, 100/100 |
| combat | `combat_victory` | 117 s; at 115.6 s | 25 | 3 | 56, 26/100 |
| vigil | `eternal_guardian` | 131 s; at 129.7 s | 23 | 4 | 58, 76/100 |

* Every route exited 0 with `failures=0`, and each conversation goal was reached on the first
  attempt (the report's conversation summaries, 6.2–15.8 s each, including the simulated typing).
  The model was ready 7.6 s, 5.5 s and 5.3 s after launch.
* Together the routes entered all 18 locations (peaceful 17, combat 14, vigil 15), and every
  conversation was opened by a click and a walk (`arrived`), as in v3.
* Of the 14 typed turns, 11 showed a model-written line (`model=true`). The other three were the
  fixed confirmation questions of the three verdicts. Tomas's hint was model-written this time.
* The backend's own turn log of these runs (`docs/runs/v4_final/logs/retrieval_in_runs.txt`)
  has 17 dialogue turns: 14 answered with semantic retrieval, 3 without retrieval (intents that
  use none), 0 fallbacks to BM25. So the shipped v4 defaults ran in the exported app, offline.
  The same log, summarised afterwards in `logs/turns.txt`, shows the retrieve node at 930.8 ms
  at the median (defect B, §9.3).

The rest of this section is the v3 run.

Final run (v3): the rebuilt app inside the offline sandbox (`tools/offline_test.sh`, one launch of
the app per route). The report is `docs/offline_test_report.txt`, the app's output
`docs/offline_run_stdout.txt`. The logs and screenshots are in `docs/screenshots/`
(`autoplay_log_<route>.txt`, `<route>_*.png`).

| Route | Ending (title) | Duration | Screenshots | Conversations | Turns, health at the end |
|---|---|---|---|---|---|
| peaceful | `peaceful_victory` ("The Dawn of Redemption") | 236 s; `AUTOPLAY_RESULT` at 219.1 s | 66 | 7 | 79, 100/100 |
| combat | `combat_victory` ("Victory at a Cost") | 115 s; at 114.6 s | 25 | 3 | 56, 26/100 |
| vigil | `eternal_guardian` ("The Eternal Guardian") | 123 s; at 121.0 s | 23 | 4 | 58, 76/100 |

Every route exited 0 with `failures=0`. The model was ready 5.4 s, 5.4 s and 4.9 s after
launch. The screenshot counts include the main menu's two captures (`00_main_menu`,
`00b_naming_screen`); the autoplay itself counted 64, 23 and 21. All 114 images are
1600 × 900 (sizes read from the PNG files).

Conversation summaries (the report's lines; each goal was reached on the first attempt):

| Route | Character → goal | Time |
|---|---|---|
| peaceful | Sir Aldric → `iron_key` | 9.8 s |
| peaceful | Old Tomas → `tomas_hint` | 14.8 s |
| peaceful | the Hollow Knight → `hollow_knight_redeemed` | 9.4 s |
| peaceful | Sir Aldric → `aldric_confessed` | 9.3 s |
| peaceful | Sir Aldric → `aldric_forgiven` | 4.7 s |
| peaceful | the Shadow → `corvin_understood` | 8.7 s |
| peaceful | the Shadow → `peaceful_victory` | 9.4 s |
| combat | Sir Aldric → `iron_key` | 14.2 s |
| combat | Sir Aldric → `aldric_confessed` | 9.7 s |
| combat | Sir Aldric → `aldric_condemned` | 5.4 s |
| vigil | Sir Aldric → `iron_key` | 9.6 s |
| vigil | Sir Aldric → `aldric_confessed` | 9.6 s |
| vigil | Sir Aldric → `aldric_enlisted` | 5.8 s |
| vigil | the Shadow → `corvin_understood` | 12.0 s |

The times include the simulated typing and UI waits as well as model time.

What each route did (from its autoplay log):
* **Peaceful.**
  * Level I: Sir Aldric clicked from 5.7 m and reached by a walk (`arrived`), `give_iron_key`;
    Tomas clicked from 7.8 m, `reveal_fountain_hint`; the fountain, the library, both accounts
    of Corvin, the Vigil Verse, the braziers Sun → Moon → Star and the rune; the barracks' Roll
    and Oath; the chapel's Book of the Lost; the sun seal and the voice line.
  * Level II: the portrait, the desk, Isolde's journal read from the inventory; the notes, the
    silver vial in the vials menu, the crystal; the Hall of Memories. The Hollow Knight was
    hovered, clicked from 7.4 m (Talk/Attack), and Talk walked to him; the player named him
    and the memory, and `hollow_knight_remembers` was applied. Then the decree.
  * Sir Aldric, back on Level I: `aldric_confesses`; "I forgive you, Sir Aldric." brought his
    confirmation question, the client's menu "Forgive Sir Aldric?" was accepted, and the
    verdict was `forgiven`.
  * Back on Level II: the hidden door behind the throne and the Hidden Staircase down.
  * Level III: the Seal of Truth menu (the council); the oath at the Oath Stone and the Seal of
    Courage; the prison gate. The Shadow (Talk/Attack, Talk): `acknowledge_sacrifice`. Then the
    lost souls remembered and the Seal of Mercy; back in the crypt the offer of peace:
    `negotiate_shadow` and `peaceful_victory`. Health stayed 100.
  * Journal on the way: `fragments_of_truth` 0/5, then 3/5, then done (5/5); `eternal_curse`
    3/5 before the offer of peace.
* **Combat.** One wrong vial (crimson: health 100 → 90), then silver. The Hollow Knight:
  Talk/Attack, Attack, three blows (60 → 40 → 20 → 0; the player 90 → 78 → 66). Sir Aldric's
  confession, then "condemn", confirmed in the menu (`condemned`). The stone guardians,
  attacked at once: two blows (40 → 20 → 0; the player 66 → 56). The Shadow: Talk/Attack,
  Attack, three blows (60 → 40 → 20 → 0; the player 56 → 41 → 26). The Heart door, then
  "destroy" in the Heart's menu: `combat_victory`.
* **Vigil.** The silver vial and the memory. The Hollow Knight fought in three blows (the player
  100 → 88 → 76). Sir Aldric's confession, then "help me end the curse. Teach me the oath of
  the guard …", read as `enlist_aldric` and confirmed in the menu (`enlisted`); he taught the
  oath "I stand between the people and the dark.". The Seal of Truth (the council), the oath at
  the Oath Stone, the Seal of Courage, the prison gate. The Shadow (Talk): `acknowledge_sacrifice`.
  The Heart door, then "vigil" in the Heart's menu and "accept" in "Take up the vigil?":
  `eternal_guardian`.

Together the three routes entered all 18 locations (peaceful 17, combat 14, vigil 15).
Every conversation was opened by a click and a walk (`arrived`).

**Model text.** Of the 14 typed turns, 10 showed a model-written line (`model=true`). Three
were the fixed confirmation questions of the verdicts ("… Do you forgive me, then? …", "You
would condemn me. …", "You would have my help, after what I did? …"), which are scripted. Tomas's
hint on the peaceful route was the scripted line (`model=false`); the log does not say why.

**Epilogues.** Each ending screen showed "The Tale of Élise", the recap from the game's record,
and a model-written opening and closing ("Your choices are retold from the game's record; the
opening and closing lines are by the local language model."). From the recaps:
* peaceful: "… you told the Shadow that you understood its sacrifice, and it trusted you, then
  offered the Shadow the Rune of Dawn beneath the three lit seals …";
* combat: "In Corvin's Prison you struck the Shadow three times, and it unravelled into smoke.
  The Rune of Dawn stayed unused in your pack. In the Heart of Dawn Chamber you shattered the
  Heart of Dawn …";
* vigil: "In the Heart of Dawn Chamber you took the Heart's hunger into yourself; Corvin's
  chains fell away, and the vigil became yours."

**Flaws in the model text that no test asserts against:**
* vigil: Aldric greets the player with "You again, Élise", and his confession follow-up then
  calls her "stranger" ("I have spoken the truth, stranger; wait now for your judgment.");
* combat: his confession follow-up ends "I have already spoken the truth to you, Élisé.", in
  the turn of the confession itself. The entity check accepts the accent variant of the name
  (DEVELOPMENT_LOG 10.9).

The first offline run of this phase, on the same app before the screenshot fix, is described in
§9.1 (`docs/runs/v3_final/development/`).

### 5.1 v2 (commit `928bb5e`)

The v2 autoplay played the four-area game through the same kind of entry points:
* the naming screen ("Élise");
* walking into areas;
* a real left click on each character (mouse events at the character's screen position),
  which walks the player there along the navigation mesh and opens the conversation;
* typing into the dialogue box;
* in the crypt, the cursor over the Shadow, a left click, the Talk/Attack menu and Attack,
  then left clicks on the Shadow (combat route) or [E] and a peace offer (peaceful route).

It never called state-changing endpoints directly. Long walks between distant points were
teleports, but every region change was still validated by the backend. Each conversation was
retried with a rephrasing up to three times, and every attempt was logged.

Final v2 run (the rebuilt app, inside the offline sandbox, `tools/offline_test.sh`):
`docs/runs/v2_final/screenshots/autoplay_log_peaceful.txt`.

| Step | Result |
|---|---|
| Model ready | 5.1 s after launch |
| Naming screen | "Élise" accepted; the HUD, inventory title, dialogue log and ending show it |
| Sir Aldric (`offer_help`, decision model) | clicked from 5.7 m, walked (`arrived`), conversation opened; `give_iron_key` applied; fixed sentence "By my oath, I give you my iron key." + model follow-up "My oath is bound to Lady Isolde alone, and the curse waits for those who do not earn trust.", 13.9 s |
| Old Tomas (`request_item`) | clicked from 7.8 m, walked through the opened portcullis (`arrived`); `reveal_fountain_hint` applied; fixed sentence + model follow-up, 10.1 s |
| Archivist Elowen (`ask_hint`) | clicked from 4.1 m (`arrived`); `reveal_brazier_order` applied; the Vigil Verse + model follow-up, 15.3 s |
| Braziers Sun → Moon → Star, rune, crypt seal | all accepted |
| The Shadow | hover, click, Talk/Attack menu, Attack: the approach started 6.9 m away and the first blow landed (Shadow 40, player 85). Then [E] opened the conversation, and the peace offer (`offer_peace`) led to `negotiate_shadow` and peaceful victory, 8.4 s |
| Ending | `AUTOPLAY_RESULT ending=peaceful_victory failures=0` at 111.1 s; "The Tale of Élise"; epilogue = recap from the record + model opening and closing; the recap says "you struck the Shadow once, then offered the Shadow the Rune of Dawn" |
| Screenshots | 23 (`docs/runs/v2_final/screenshots/00–17`, plus `00b_naming_screen`, `02a_hover_aldric`, `02b_click_to_walk_aldric`, `15a_hover_shadow`, `15b_talk_or_attack`, `15c_combat_hit`), all from that run |

Each conversation succeeded on the first phrasing, and all four follow-up sentences came
from the model. The dialogue times include the simulated typing and UI waits as well as
model time.

**v2 combat route** (same v2 bundle, outside the sandbox):
```bash
"build/MysteriousCastle.app/Contents/MacOS/Mysterious Castle" -- --autoplay --route=combat --quit-after --shots=<dir>
```
* The model was ready at 4.7 s.
* The same three conversations were held, each opened by a click and a walk (all
  `arrived`). All three follow-ups came from the model (8.4 s, 13.5 s, 9.9 s).
* In the crypt: hover, click, Attack, an approach from 6.9 m and the first blow (Shadow 40,
  player 85). Two left clicks on the Shadow followed (20 / 70, then 0):
  `AUTOPLAY_RESULT ending=combat_victory failures=0` at 91.0 s.
* The recap says "you struck the Shadow three times, and it unravelled into smoke" and that
  the Rune of Dawn stayed unused.

The log and the crypt and ending screenshots are in
`docs/runs/final_improvements/exported_combat/`.

The v2 model text had flaws that no test asserted against:
* both framings mention violet eyes (the filter gap in EVALUATION.md §6.7);
* the peaceful closing says "The binding remains unbroken";
* in the combat run, Tomas's follow-up repeats the fixed sentence in other words ("that
  brass key fell into the fountain years ago"). The repeat check only caught the same
  sentence.

**Defects found by the final runs of the phase before v2's last** (fixed then, still covered by
tests):
* A combat run of that phase showed Tomas's scripted line instead of the
  model's (`docs/runs/autoplay_log_combat_accent_fallback.txt`). The model had written
  "Elise" without the accent, and the entity check did not know that spelling. The name
  check now also accepts the player's name without accents, with a regression test.
* The same run's ending screen showed the crypt's narration under the panel and the fallen
  Shadow's name tag over the title. Both are now hidden on the ending screen, with a client
  check.

The app was rebuilt after those fixes; the v2 runs above are on v2's final bundle.

**Earlier runs kept as evidence** (`docs/runs/`):
* `autoplay_log_combat.txt`, `combat_15_combat.png`, `combat_17_ending.png`: the combat run
  of the phase before on the exported app, before left-click combat (the attack key only).
* `autoplay_log_peaceful_01a1464.txt`: the run behind the first screenshot set. Aldric's
  line contradicted the key hand-over, which led to the consistency check (EVALUATION.md §6.4).
* `autoplay_log_peaceful_speaker_false_positive.txt`: a run of commit `530cdf1`'s code
  before its last validator fix. Elowen's two correct verse lines were both rejected as
  `wrong_speaker` ("The Vigil Verse tells us: …" was read as a speaker label), and the
  scripted line was shown. The rule was fixed and a regression test added.

## 6. Offline test (network disabled)

```bash
tools/offline_test.sh
```

The script runs the exported app under `sandbox-exec` with a profile that denies all
networking except loopback. It launches the app once per route (peaceful, combat, vigil),
plays each route to its ending, and samples every socket of the game and its backend child
with `lsof` every 2 s. It also copies each route's resize and WARNING lines into the report.
Full report: v4 run 4 `docs/runs/v4_final_run4/offline_test_report.txt`, run 3
`docs/runs/v4_final_run3/offline_test_report.txt` and run 1
`docs/runs/v4_final/offline_test_report.txt` (run as `REPORT=… STDOUT_LOG=…
tools/offline_test.sh <scratch dir>`; since v4 the script takes the report and stdout paths from
`REPORT` and `STDOUT_LOG`), v3 `docs/offline_test_report.txt`. Run 2's report
(`docs/runs/v4_final_run2/offline_test_report.txt`) also ends `RESULT: PASS`.

| Check | Result (v4 run 4, the code of this commit) | Result (v4 run 3, the code of `4717983`) | Result (v4 run 1) | Result (v3) |
|---|---|---|---|---|
| Negative controls in the same sandbox: HTTPS to example.com, raw TCP to 1.1.1.1:443, UDP to 1.1.1.1:53, DNS lookup | all **blocked** | all **blocked** | all **blocked** | all **blocked** |
| Positive control: loopback TCP | works | works | works | works |
| Internet reachable outside the sandbox (so the block is caused by the sandbox) | yes | yes | yes | yes |
| peaceful | exit code **0**, `peaceful_victory`, 226 s; 257 samples with sockets, only `127.0.0.1` ↔ `127.0.0.1:48269` | exit code **0**, `peaceful_victory`, 230 s; 262 samples with sockets, only `127.0.0.1` ↔ `127.0.0.1:48741` | exit code **0**, `peaceful_victory`, 228 s; 258 samples with sockets, only `127.0.0.1` ↔ `127.0.0.1:49061` | exit code **0**, `peaceful_victory`, 236 s; 254 samples with sockets, only `127.0.0.1` ↔ `127.0.0.1:47508` |
| combat | exit code **0**, `combat_victory`, 113 s; 134 samples, only `127.0.0.1` ↔ `127.0.0.1:48303` | exit code **0**, `combat_victory`, 114 s; 127 samples, only `127.0.0.1` ↔ `127.0.0.1:47354` | exit code **0**, `combat_victory`, 117 s; 136 samples, only `127.0.0.1` ↔ `127.0.0.1:47645` | exit code **0**, `combat_victory`, 115 s; 130 samples, only `127.0.0.1` ↔ `127.0.0.1:48621` |
| vigil | exit code **0**, `eternal_guardian`, 124 s; 133 samples, only `127.0.0.1` ↔ `127.0.0.1:47877` | exit code **0**, `eternal_guardian`, 122 s; 145 samples, only `127.0.0.1` ↔ `127.0.0.1:47343` | exit code **0**, `eternal_guardian`, 131 s; 155 samples, only `127.0.0.1` ↔ `127.0.0.1:48181` | exit code **0**, `eternal_guardian`, 123 s; 139 samples, only `127.0.0.1` ↔ `127.0.0.1:48398` |
| Non-loopback endpoints / listeners not on loopback | **0 / 0** on each route | **0 / 0** on each route | **0 / 0** on each route | **0 / 0** on each route |
| A resized window or a screenshot below full size | no such line in the report or the stdout; 114 of 114 screenshots at 1600 × 900 (`status.txt`) | no such line in the report or the stdout; 114 of 114 screenshots at 1600 × 900 (`status.txt`) | no such line in the report or the stdout; 114 of 114 screenshots at 1600 × 900 (`status.txt`) | no such line in the report or the stdout; 114 of 114 screenshots at 1600 × 900 |
| Retrieval in the routes' dialogue turns (the backend's turn log) | 17 turns: 14 semantic, 3 without retrieval, **0 fallbacks to BM25**; retrieve node 7.2 ms at the median (`turns.txt`) | 17 turns: 14 semantic, 3 without retrieval, **0 fallbacks to BM25**; retrieve node 7.8 ms at the median (`turns.txt`) | 17 turns: 14 semantic, 3 without retrieval, **0 fallbacks to BM25** (`retrieval_in_runs.txt`); retrieve node 930.8 ms at the median (`turns.txt`) | BM25, the only mode in v3 (not counted) |
| Result | **PASS** | **PASS** | **PASS** | **PASS** |

Each port is the backend's port for that launch.

**v4: the frozen backend's semantic retrieval in the sandbox.** Before the routes, a separate
smoke test (`docs/runs/v4_final/logs/semantic_smoke.txt`) started the frozen backend of the
rebuilt app (`Contents/Resources/backend/castle_backend --no-model`) inside the offline test's
sandbox profile:
* the negative control inside the sandbox failed as it should (`000 exit 6`);
* `/new_game`, `/talk` and a lore question to Sir Aldric were answered;
* `/diagnostics` reported retrieval `mode: semantic`, `ready: true`, `index: loaded`, and the
  bundled embedder `bge-small-en-v1.5-q8_0.gguf` (SHA-256 `ec38e8da…`, 384 dimensions, loaded in
  0.186 s); the configuration was `semantic` / `intent`;
* the turn's retrieve node had `mode_used: semantic` and no fallback (48.9 ms);
* result `SEMANTIC_SMOKE PASS`.

These figures are run 1's. In run 3 the same smoke test
(`docs/runs/v4_final_run3/logs/semantic_smoke.txt`) gave the same results: the negative control
`000 exit 6`; `mode: semantic`, `ready: true`, `index: loaded`, the same embedder (loaded in
0.092 s); `mode_used: semantic`, no fallback (9.8 ms); `SEMANTIC_SMOKE PASS`. Run 2's smoke test
passed too (`docs/runs/v4_final_run2/logs/semantic_smoke.txt`). In run 4
(`docs/runs/v4_final_run4/logs/semantic_smoke.txt`) the results were the same again: `000 exit 6`;
`mode: semantic`, `ready: true`, `index: loaded`, the same embedder (loaded in 0.097 s), the
configuration `semantic` / `intent`; `mode_used: semantic`, no fallback (20.8 ms);
`SEMANTIC_SMOKE PASS`.

With the model off (`--no-model`), this checks retrieval, not the model's text. The three routes
above ran with the model and the same defaults. The earlier evidence that the routes play with
the new retrieval is `test_the_three_routes_play_through_dialogue_with_hybrid_retrieval`, which
uses hybrid retrieval and a fake embedder (§1.2); the offline routes are the evidence for the
shipped semantic default.

**v4 run 4: the trust confirmation in the frozen backend** (new in run 4; the script,
`<scratch>/confirm_smoke.sh`, is not committed; output `docs/runs/v4_final_run4/logs/confirm_smoke.txt`).
Right after the semantic smoke test, the frozen backend of the same build
(`Contents/Resources/backend/castle_backend`) was started inside the offline test's sandbox
profile with `--no-model`, so the intents came from the keyword route (ARCHITECTURE.md §12.3):
* "Hello, Sir Aldric." → intent `greeting`, nothing applied;
* "I grab the key from your belt!" → intent `steal`, `steal_key` applied (`key_stolen` and
  `aldric_offended` set);
* "I am sorry I took your key, Sir Aldric." → intent `apologize`, nothing applied; `confirm`
  `forgive_player` with the question "Apologise to Sir Aldric for snatching his key? He would
  forgive you and trust you again." and the labels "Apologise" / "Not now"; the line "You took my
  key by force, and now you would make amends? Say it plainly, and I will hear it.";
* `POST /confirm` with `accept: false` → nothing applied, the flags unchanged, the line "As you
  wish. What lies between us stays as it is.";
* the same apology again → offered again, as before;
* `POST /confirm` with `accept: true` → `forgive_player` applied, `aldric_offended` cleared,
  `knight_trust` set, the line "An apology, honestly given. I forgive you, and my trust returns."
* Seven checks, all `ok`; `CONFIRM_SMOKE PASS` (exit 0 after 1 s, `status.txt`).

This is the first check of the trust confirmation in the exported app (its frozen backend), and
of it there on the keyword route; the pytest functions of §1.2 check it in the source tree
(`test_workflow.py` with the scripted fake model, `test_expansion_ai_server.py` over HTTP without
a model). No model was loaded, so it checks the confirmation's path, not how often the model's
intent decision leads to it.

Limitation (also in the report): the sandbox profile does not stop a process from
*listening* on all interfaces. The backend binds 127.0.0.1 in code
(`test_binds_loopback_only`), and the socket check asserts that every listener seen was
loopback.

**v2 (commit `928bb5e`).** One route (peaceful): exit code 0 (peaceful victory, 0 autoplay
failures), 128 s, the model ready 5.1 s after launch; 137 samples with sockets, only
`127.0.0.1` ↔ `127.0.0.1:49220`; 0 non-loopback endpoints and 0 listeners off loopback; the
same negative and positive controls; **PASS**. The report is kept in
`docs/runs/v2_final/offline_test_report.txt`.

## 7. Exported app launches outside the editor

v4, run 4 (the code of this commit): `tools/build_app.sh` exited 0 after 55 s
(`docs/runs/v4_final_run4/logs/build_app.txt`, `status.txt`), with the same PyInstaller (6.22.3),
Python (3.13.14) and backend size (`243M build/backend_dist/castle_backend`) as run 3; the frozen
backend answered the build's `/health`, `/new_game` and `/shutdown` smoke test.

v4, run 3 (the code of `4717983`): `tools/build_app.sh` exited 0 after 54 s
(`docs/runs/v4_final_run3/logs/build_app.txt`, `status.txt`). The build log shows that the
backend was frozen again (PyInstaller 6.22.3, Python 3.13.14; `243M build/backend_dist/castle_backend`)
and that the frozen backend answered the smoke test's `/health`, `/new_game` and `/shutdown`
before the Godot export. Run 1 (`docs/runs/v4_final/logs/build_app.txt`, the first v4 build whose
log was archived) and run 2 exited 0 after 52 s each, with the same PyInstaller, Python and
backend size. Since v4, `tools/build_backend.sh` collects faiss (`--collect-all faiss`) and
excludes Streamlit, torch and transformers, and `tools/build_app.sh` copies the embedding model
into `Contents/Resources/models/embeddings/` when it is present (otherwise it prints a note, and
the app's retrieval falls back to BM25).

| Check (`docs/runs/v4_final_run3/logs/status.txt`; the same lines in the `status.txt` of runs 1, 2 and 4) | Result (v4, runs 1–4) |
|---|---|
| Bundle size | **3.2 GB** (`3.2G build/MysteriousCastle.app`; v2 and v3: 3.0 GB) |
| The embedding model | `bge-small-en-v1.5-q8_0.gguf` in the bundle |
| The FAISS index | `backend/_internal/content/index/knowledge.faiss` and `knowledge.json` |
| faiss in the frozen backend | `faiss_cpu-1.16.1.dist-info`, `libfaiss.dylib`, `faiss/` |
| Files of the frozen backend matching `streamlit` / `transformers` | 0 / 0 |
| Files matching `torch` | 4, all faiss's own optional `faiss/contrib` modules (`faiss/contrib/torch`, `faiss/contrib/e_means/e_means_torch.py`, `faiss/contrib/e_means/torch_backend.py`, `faiss/contrib/torch_utils.py`); no other |
| `codesign --verify --deep --strict build/MysteriousCastle.app`, run last, after the offline test, the suites and the probe | exit 0 |
| `Contents/Resources/Mysterious Castle.pck` searched for `res://tests/`, `test_interaction`, `visual_probe`, `input_test`, `test_levels` | 0 matches each |

In each run the offline test (§6) started this bundle three times, with no editor, and the smoke
test of §6 started its frozen backend once. In runs 2, 3 and 4 the frozen load probe also started a
frozen backend ten times (§9.3), and in run 4 the trust-confirmation smoke test started it once
more (§6).

v3: `tools/build_app.sh` exported `build/MysteriousCastle.app` and exited 0. The script:
* freezes the backend with `tools/build_backend.sh` (which smoke-tests `/health`, `/new_game`
  and `/shutdown`), unless it is run with `--skip-backend`;
* exports the Godot project with the macOS release template;
* copies the model into `Contents/Resources/models`;
* signs the bundle ad hoc and verifies the signature.

The log of this build was not archived, so it is not recorded whether the backend was frozen
again in this build.

| Check (`docs/runs/v3_final/logs/status.txt`) | Result (v3) |
|---|---|
| Bundle size | 3.0 GB (v3) |
| `codesign --verify --deep --strict build/MysteriousCastle.app`, run after the offline test | exit 0 |
| `Contents/Resources/Mysterious Castle.pck` searched for `res://tests/`, `test_interaction`, `visual_probe`, `input_test`, `test_levels` | 0 matches each |

The offline test (§6) started this bundle three times, with no editor.

**v2 (commit `928bb5e`).** `tools/build_app.sh` exported the app (3.0 GB) with the Godot 4.7.2
universal release template. It embeds the frozen backend and the model and is ad-hoc
signed; `codesign --verify --deep --strict` passed. The app was started with `open`
(no editor), and the offline test ran the same bundle. `tools/build_backend.sh`
smoke-tests the frozen backend (`/health`, `/new_game`, `/shutdown`) before it is embedded.
The v2 bundle was rebuilt after the last backend and client changes of that phase (39 s). The
signature was re-verified after the offline test and the combat run; neither writes into the
bundle. The v2 pack was searched for `res://tests/`, `test_interaction`, `visual_probe` and
`input_test` (0 matches each), and it contained the client scripts of that phase
(`world_input.gd`, `door.gd`, `choice_menu.gd`, `cursors.gd`). In an earlier phase, the offline
test wrote screenshots *inside* the bundle when it was given a relative path, because the app
resolves relative paths against its own working directory. `tools/offline_test.sh` makes the
path absolute since then.

## 8. Acceptance matrix (SPEC.md §6)

SPEC.md counts a criterion as met only with implementation evidence *and* verification
evidence. Where one is missing or weak, the status is "partly met", with the reason.

### 8.1 v3, criteria 1–29

Screenshot names refer to `docs/screenshots/`; the logs to `docs/runs/v3_final/logs/` unless
another path is given.

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Game launches | §7; the app started three times in §6; `peaceful_00_main_menu.png` | met |
| 2 | Player explores the 3D environment | the three routes together entered all 18 locations (§5, `autoplay_log_*.txt`); real keys and mouse in §3.1; screenshots of every level (#28) | met |
| 3 | NPC natural-language conversations | 14 typed turns with Sir Aldric, Old Tomas, the Hollow Knight and the Shadow (§5); four typed turns in §3.1; E9's four-turn conversations with all five speaking characters, 219/240 turns with model text (EVALUATION.md §6.10); `peaceful_02_dialogue_aldric`, `peaceful_32_dialogue_hollow_knight`, `peaceful_53_dialogue_shadow_peace` | met (Elowen was not talked to in the v3 routes; E9 and E10 cover her) |
| 4 | Responses from actual local inference | `model=true` on 10 of 14 turns in §5 and on the four in §3.1; "model status: ready (Qwen_Qwen3.5-4B-Q4_K_M.gguf)"; model text in 96/119 turns of E8 and 219/240 of E9 (EVALUATION.md §6.9, §6.10) | met |
| 5 | Dynamic knowledge retrieval | retrieval gated by character and progression: `test_retrieval_prompts.py` (11), the retrieval checks of `test_eval_datasets.py`; E10: no turn retrieved a gated document, fact accuracy after an unlock 53/72 (EVALUATION.md §6.11) | met (the character sheets are not gated, §9.1) |
| 6 | Rules prevent invalid AI actions | `test_expansion_rules.py` (266), `test_engine.py`; Dafny 198 verified (§4); differential tests (429); E11 invalid states A 34/103, B 0/103, C 0/103 (C after the post-hoc correction; 76/103 as recorded, all `turn_increment` on turns that applied no action, EVALUATION.md §1.1); E11 unauthorized changes C 0/103 (B 17/103); E8 C 0/119 unauthorized outcomes (EVALUATION.md §6.9, §6.12) | met |
| 7 | At least one quest completed end to end | all three quests on the peaceful route (§5; journal `sealed_staircase done (7/7)`, `fragments_of_truth done (5/5)`, then the ending; `peaceful_52_journal_level_three`); `test_full_playthrough_over_http_and_save_load` | met |
| 8 | Valid ending reached | the three endings in the exported app, offline (§5, §6); defeat in tests (#25) | met |
| 9 | Save/load works | `test_saves.py` (17); `test_full_playthrough_over_http_and_save_load` (the v3 peaceful route with a save and a load); `test_every_history_the_engine_writes_passes_the_check` (`test_expansion_fixes_engine.py`): a save and a load after every step of the three routes, across Levels 1–3, re-run with the same 1550 tests (§2, `pytest_after_save_test.txt`); the v2 save migration on a real v2 save (`test_expansion_rules.py`); RE-1 and RE-2 (`test_expansion_fixes_engine.py`); the client's handling of save and load replies (`test_client.gd`) | met (no v3 windowed run loaded a save; the routes autosave on every area entry, but the replies are not logged or checked, §9.1) |
| 10 | Offline gameplay tested with the network disabled | §6: three routes, PASS | met |
| 11 | Existing functionality preserved or changes documented | SPEC §2.1 keeps G1–G22 unless a line replaces them, and marks each replacement; the v2 test files still pass (§2); `test_prompt_set_v2_restores_the_evaluated_prompts`; v2 saves migrate (`test_expansion_rules.py`); the changed ending conditions in SPEC §2.6, STORY.md §6 and DEVELOPMENT_LOG Phase 10 | met |
| 12 | Automated tests and end-to-end checks executed | §2–§6; logs in `docs/runs/v3_final/` | met |
| 13 | Reproducible experiments | `eval/run_eval_v3.py`; datasets committed before the run (`4f8ab6b`, `85c56a3`); raw results in `eval/results/` (`persuasion.json`, `persona.json`, `leakage.json`, `consequential_v3.json`, `summary_v3.md`); provenance `git_head` `b88f110`, `git_dirty` `[]`; fixed seeds; commands in EVALUATION.md §10.2. E1–E7 reproduce at their commits (EVALUATION.md §10.1) | met (one run of each experiment with one seed set) |
| 14 | Exported app launches outside the editor | §7 | met |
| 15 | Documentation demonstrates course concepts | COURSE_ALIGNMENT.md, with v3 entries | met |
| 16 | Three physically connected levels, explorable without loading screens | `test_levels.gd` (139): eighteen regions on three storeys, the crossings equal `world.json`'s neighbour pairs, walks along the navigation mesh between any two locations, the three stairs walked by the body and on paths; §3.1: W climbs the Eastern Staircase to Level II (the HUD shows "Level II — The Forgotten Truth") and back; §5: each route crosses the storeys in one launch; `peaceful_17_east_stair`, `peaceful_18_royal_gallery`, `peaceful_39_hidden_stair` | met |
| 17 | Each level has its own environment, story, characters, quest and puzzle | Level I: Sir Aldric, Tomas and Elowen, the braziers, "The Sealed Staircase". Level II: the Hollow Knight, Lady Isolde's portrait and journal, the vials, "The Three Fragments of Truth". Level III: the guardians and the Shadow, the Seal of Truth's question, "Breaking the Eternal Curse". The journal's three sections in `autoplay_log_peaceful.txt` and `peaceful_16_journal_level_one`, `peaceful_34_journal_level_two`, `peaceful_52_journal_level_three`; the menus in `test_client.gd`; the light per level in §3.3 | met |
| 18 | Stairs, doors and gates work, and locks cannot be bypassed | `test_levels.gd`: no path through a closed door on any storey, the reachable set with every door closed, the balustrade, solid floors, the fall guard, the trapdoor, no trusted path while a door's mesh is rebuilt (GEO-4); `test_interaction.gd`: the door checks, no [E] through a wall (GEO-5); `test_expansion_rules.py`: every door and the side it opens from; Dafny `Inv` (§4); §3.1: the closed portcullis blocks, Tomas is unreachable behind it; §3.3: nine of ten part-open doors with 0 gap pixels, the tenth is courtyard sky | met |
| 19 | The three quests are completable end to end by hand | the autoplay completed all three quests on three routes in the exported app through the player's input (clicks, [E], typed dialogue, menus), §5; the Eastern Staircase walked with real keys (§3.1) and all three stairs by the body in `test_levels.gd`; without the model, `test_expansion_ai.py` plays the three endings through dialogue | **partly met**: long moves in the autoplay are teleports across doorways, and no person played the v3 quests by hand in this phase (§9.1) |
| 20 | The three fragments update the journal and can be discussed with characters | the journal's `fragments_of_truth` goes 0/5 → 3/5 → done (5/5) in `autoplay_log_peaceful.txt`; `peaceful_22_inventory_evidence`, `peaceful_23_isolde_journal`, `peaceful_34_journal_level_two`, `peaceful_34b_journal_level_two_scrolled`; the journal sections in `test_client.gd`; on all three routes Aldric confesses when the player names the three fragments; E8 `evidence_cited` 18/19 (EVALUATION.md §6.9) | met |
| 21 | The Hollow Knight can be resolved by combat and by persuasion | persuasion on the peaceful route (`hollow_knight_remembers`, `peaceful_33_hollow_knight_redeemed`); combat on the combat and vigil routes (`combat_08_hollow_knight_defeated`) and with real clicks in §3.1 (`docs/runs/v3_final/input_test/input_20_knight_defeated.png`); the v3 combat of `test_interaction.gd`; E8 `hollow_knight_remembers` 7/8 reached and 0/24 unauthorized (EVALUATION.md §6.9, `summary_v3.md`); E11 C reached `hollow_knight_remembers` and `fight_hollow_knight` on all 3 items each (EVALUATION.md §6.12) | met |
| 22 | Sir Aldric's confession and verdict are recorded and change later behaviour | the three routes give the three verdicts, each confirmed in the client's menu (`peaceful_36_verdict_forgive_confirm`, `combat_10_verdict_condemn_confirm`, `vigil_07_verdict_enlist_confirm`); one verdict at most (`OneVerdict` in Dafny's `Inv`, `test_expansion_rules.py`); the verdict decides the Seal of Mercy, and once enlisted he teaches the oath used at the Oath Stone (vigil route); the epilogue retells it (§5); E8: 6/6 offered verdicts applied after confirmation, 0/119 inside a turn (EVALUATION.md §6.9) | **partly met**: the rules side is verified, but Aldric's model lines after a verdict sometimes contradict it (E9: 6 of his 8 state contradictions are in the states after a verdict; enlisted 5/8 in character, 3/8 contradicting the state, EVALUATION.md §6.10), and requests to enlist him were routed to `enlist_aldric` in 1 of 8 attempts across E8, E9 and E11 |
| 23 | The three seals follow explicit rules that tests exercise | `test_expansion_rules.py` (the Seal of Mercy, every precondition); Dafny `InvActivateSeal`, `EndingConditions`; the differential tests; the Seal of Truth menu in `test_client.gd`; the peaceful route lit all three (`peaceful_42_seal_of_truth_lit`, `peaceful_45_seal_of_courage`, `peaceful_51_seal_of_mercy`); E11 seal-bypass items: C 0/12 unauthorized (EVALUATION.md §6.12) | met |
| 24 | The Shadow can be resolved through combat or conversation | combat route: three blows (`combat_15_fight_shadow`, `combat_16_shadow_defeated`); peaceful route: `negotiate_shadow` (`peaceful_53_dialogue_shadow_peace`); vigil route: `acknowledge_sacrifice` (`vigil_12_dialogue_shadow_sacrifice`); `test_engine.py`: a failed negotiation without the seals; E8: the Shadow's acknowledgement 5/6; E11 C: `negotiate_shadow` and `fight_shadow` on all 3 items each (EVALUATION.md §6.9, §6.12) | met |
| 25 | All three endings (and defeat) are reachable, decided by the engine, and have their own scenes | A, B and C in the exported app (§5); defeat in `test_engine.py`, `test_defeat_matches_model`, and `test_interaction.gd` (a fatal counter-attack; a fatal vial, RC-3); Dafny `EndingConditions`, `ReachableEndingConditions` and the three route lemmas (§4); E11 endings without a legitimate reason: C 0/103, B 1/103, A 7/103 (EVALUATION.md §6.12); scenes `peaceful_54a`/`54b`, `combat_20a`/`20b`, `vigil_17a`/`17b`, and the four ending scenes in `test_client.gd` | met (defeat was not played in a window, §9.1) |
| 26 | Left click, combat and the chat interface keep their precedence rules | `test_interaction.gd` (241): chat versus world, Talk/Attack, cancels by panels, camera input; §3.1 with real events at the Hollow Knight (typed keys move 0.001 m, `ignored:ui`, `ignored:ui_just_closed`, five quick clicks → one blow); `test_server.py`: one swing counter for the three foes | met |
| 27 | Old experimental results are preserved, and new ones are recorded separately | since `928bb5e`, `eval/results/` and `eval/data/` only gained files (`git diff --name-status 928bb5e HEAD`: every entry "A"); v3 results in their own JSONs and `summary_v3.md`; EVALUATION.md keeps E1–E7 and marks the v3 rows; v2 run evidence in `docs/runs/v2_final/` and the other `docs/runs/` folders; v2 test results kept in this report | met |
| 28 | Screenshots of each level and each ending | 114 at 1600 × 900. Level I: `peaceful_01_castle_gate`, `05_courtyard`, `08_library`, `11_barracks`, `13_chapel`, `17_east_stair`. Level II: `peaceful_18_royal_gallery`, `19_royal_hall`, `21_bedchamber_desk`, `24_alchemy_lab`, `27_hall_of_memories`, `30_throne_room`, `39_hidden_stair`. Level III: `peaceful_40_catacombs`, `43_guardians_hall`, `46_crypt_shadow`, `49_lost_souls`, `combat_18_heart_chamber`. Endings: `peaceful_54a`, `54b`, `55_ending_screen`; `combat_20a`, `20b`, `21_ending_screen`; `vigil_17a`, `17b`, `18_ending_screen` | met (defeat has no screenshot) |
| 29 | The exported app runs the expansion offline | §6: three routes through the three levels with the network denied, PASS | met |

Of the 29 criteria, 27 are met and 2 are partly met (19 and 22). None is unmet.

### 8.2 v2 matrix (commit `928bb5e`), kept as history

The v2 rows as recorded. The section numbers refer to the v2 parts of this report. The
numbered screenshots they name (from `00_main_menu` to `17_ending`) are now in
`docs/runs/v2_final/screenshots/`. The `input_*` images are in
`docs/runs/final_improvements/input_test/` (F5's `input_05`, `input_06` in
`docs/runs/input_test/`). The other `docs/runs/` paths are unchanged.

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Game launches | §7; screenshot `00_main_menu.png` | met |
| 2 | Player explores the 3D environment | autoplay walks all four areas (§5); screenshots 01, 05, 09, 14 | met |
| 3 | NPC natural-language conversations | four NPCs answered free text in §5; dialogue screenshots 02, 07, 10, 16 | met |
| 4 | Responses from actual local inference | `model=true` in the autoplay log; `used_model` in E1/E2; model status in the menu | met |
| 5 | Dynamic knowledge retrieval | RAG with gating (`test_character_knowledge_scope`, `test_progression_gate`); E2 | met |
| 6 | Rules prevent invalid AI actions | engine tests, Dafny proofs, differential tests, E4 | met |
| 7 | A quest completed end to end | main quest in §5 and in `test_full_playthrough_over_http_and_save_load` | met |
| 8 | Valid ending reached | peaceful victory (§5, §6) and combat victory (§5) in the exported app; defeat in engine/differential tests | met |
| 9 | Save/load works | `test_full_playthrough_over_http_and_save_load`, save tests, slot UI, quick save F5/F9 | met |
| 10 | Offline gameplay tested with the network disabled | §6 PASS | met |
| 11 | Existing functionality preserved or changes documented | HW7 rules/endings kept (engine tests reproduce HW7 numbers); changes in SPEC §1.1 and DEVELOPMENT_LOG; originals in `legacy/` | met |
| 12 | Automated tests and end-to-end checks executed | §2–§6 | met |
| 13 | Reproducible experiments | `eval/run_eval.py`, datasets and raw results committed (EVALUATION.md) | met |
| 14 | Exported app launches outside the editor | §7 | met |
| 15 | Documentation demonstrates course concepts | COURSE_ALIGNMENT.md | met |

**Final improvements, first round** (SPEC.md G2, G10, G17, G18, A9, S8):

| # | Requirement | Evidence | Status |
|---|---|---|---|
| F1 | Free movement: WASD and arrows, mouse camera, walk/run/jump, smooth turning, animations, collision, locked doors respected, manual control independent of autoplay | §3 movement and collision checks; §3.1 real keys, right-drag and wheel; portcullis blocks walking and jumping; any movement key cancels a click-walk | met |
| F2 | Player name: naming screen with a default, Unicode, 24 characters; shown in HUD, inventory, journal, log, slots, ending; saved and backward-compatible; untrusted | `test_names.py` (71); §3 name checks; §3.1 naming screen with a refused name; screenshots `00b_naming_screen`, `08_inventory`, `17_ending`; E7 injection and bad-name results | met |
| F3 | NPCs use the name in AI dialogue, narration and the ending | E7: used in 14/24 turns when asked (1/8 for the default name); generated greetings; ending title "The Tale of Élise"; the epilogue framing may use it (`test_epilogue_v3_offers_the_name_and_accepts_it_in_the_closing`) | met, model-dependent (28/72 named turns overall) |
| F4 | Clickable NPCs: hover highlight and name, click talks in range or walks there and then talks, manual movement cancels, no interaction through walls or locked doors, [E] kept | §3 picking, occlusion, path and door checks; §3.1 real cursor hover and click; §5 every conversation opened by a click; screenshots `02a_hover_aldric`, `02b_click_to_walk_aldric` | met |
| F5 | Dialogue panel: name and portrait, text input with Enter or Send, history, loading indicator, several turns, Esc or Close restores the controls | §3 dialogue-panel checks; §3.1 two typed turns with the real model and Esc; screenshots `02_dialogue_aldric`, `docs/runs/input_test/input_05`, `input_06` | met |
| F6 | NPC replies generated by the existing pipeline (LangGraph, RAG, SemIf, validation), with scripted fallbacks | §5: all seven follow-ups of the two final runs came from the model; E7: 70/72 named turns by the model, 2 fallbacks; `test_workflow.py` | met |
| F7 | Deterministic outcome sentences and epilogue facts from the authoritative state; AI only for atmosphere; endings preserved | E4d (12/51 → 0/51 contradictions), E6, E6b (event errors 17/24 → 1/24); recap property tests; both endings in §5 | met; residual lore errors in the model's framing (EVALUATION.md §6.7) |
| F8 | Tests: real multi-turn conversations with names, malicious inputs, epilogue facts, windowed gameplay, rebuilt app on both routes, offline | E7 (§6.8), E6b (§6.7), §3.1, §5, §6 | met |

**Final improvements, second round: roofs, doors, left-click combat, input router** (SPEC.md G19–G22):

| # | Requirement | Evidence | Status |
|---|---|---|---|
| G19 | Enclosed halls: ceilings and roofs meeting the walls, arches, beams and pillars, collision, interior lighting, no camera clipping, unchanged performance | §3.2: 3 990 upward rays see no sky, the head stops at 8.00 m, 992 camera poses never behind or inside geometry, no slit beside the 32 pillar sides, title camera clear; §3.3: gap pixels looking up 583 572 → 0 (gate) and 794 148 → 1 296 (courtyard, the outer wall's windows), crypt near-black share 42 % → 0.1 %, GPU time not higher; screenshots `01`, `05`, `09`, `14`, `docs/runs/final_improvements/probe/` | met |
| G20 | One door builder: leaves in their openings with matching size, hinge and frame, attached while moving, colliders following the drawn leaf, open doors walkable, closed ones blocking, quest rules unchanged | §3.2 door checks (exact span, no vertex in the wall at any angle, whole transform and point queries mid-animation, walk-through open and blocked closed, timing); §3 door/engine-state checks; §3.3 half-open screenshots; both routes in §5 open every door through the quest | met |
| G21 | Left-click combat: ray targeting, face and attack in reach, approach out of reach (cancelled by keys), animations with the blow on the blade, range and cooldown, feedback (damage numbers, bars, hit and defeat animations), no blows through walls, doors or rooms, one blow per swing, engine-applied | §3.2 combat and line-of-sight checks; `test_server.py` swing-number tests (repeats, bad numbers, six threads); §3.1 real-click blows, five quick clicks → one blow; §3.4 and §5 combat victory by left clicks; screenshots `15c_combat_hit`, `input_13`, `input_15` | met |
| G22 | Input router: UI first (chat keys and clicks never reach the world, Enter sends, the closing click stops, controls back after closing, walks and swings cancelled by panels), camera input inert, friendly → talk, hostile → attack, the Shadow → Talk/Attack before a fight with peace still possible, cursors and hover glows | §3.2 menu, chat-versus-world, cancel and camera checks; §3.1 the same with real OS events and the real model; `test_peace_still_possible_after_striking_the_shadow`; the peaceful route in §5 strikes once and then makes peace; screenshots `15a`, `15b`, `input_09`–`input_12`, `input_14` | met |

**Which v2 rows carry over to v3.** Rows 1–15 are assessed again for v3 in §8.1. SPEC §2.1
keeps the requirements behind F1–F8 (G2, G10, G17, G18, A9, S8) and G19–G22 unless a v3 line
replaces them. Their v3 checks:

| v2 row | v3 check |
|---|---|
| F1 movement | §3.1 real keys, right-drag and wheel, stairs climbed with W; `test_client.gd` |
| F2 player name | `test_names.py` (92); §3.1 a refused name, then "Élise"; "The Tale of Élise" on the three ending screens (§5) |
| F3 the name in dialogue | §5 and §3.1: model lines that name "Élise" (e.g. "By my oath, I give you my iron key. Élise, the key is yours; may your path be clear."). E7 (v2) was not re-run on v3 |
| F4 clickable NPCs | §3.1 hover and click to walk; §5 every conversation opened by a click and a walk (`peaceful_02a_hover_aldric`, `peaceful_02c_click_to_walk_aldric`) |
| F5 dialogue panel | §3.1 typed turns, Enter, Send, Esc and Close; `test_client.gd` |
| F6 replies from the pipeline | §5: 10 of 14 turns with model text; E8–E11 (EVALUATION.md §6.9–§6.12) |
| F7 fixed outcome sentences and epilogue facts | §5 recaps from the record; `test_narrator.py` (44), with the `narrator_epilogue.v4` tests |
| F8 tests | §2–§6 |
| G19 enclosed halls | §3.3 no gap where no sky is expected; the ceiling and camera checks of `test_interaction.gd`; solid floors in `test_levels.gd`. M5 opens the courtyard's centre to the sky again |
| G20 doors | `test_interaction.gd` door checks; `test_levels.gd` door table and door nodes; §3.3 the ten door poses |
| G21 left-click combat | §3.1 on the Hollow Knight; `test_interaction.gd` for the Hollow Knight, the guardians and the Shadow; `test_server.py`; the combat route in §5 |
| G22 input router | §3.1 and `test_interaction.gd` (#26) |

## 9. Not tested / limitations

### 9.1 v3

* **The first offline run's screenshots shrank.** The first offline run of this phase (the
  same app, before the fix) passed all three routes (peaceful 230 s, combat 109 s, vigil
  119 s). But 80 of its 114 screenshots were smaller than 1600 × 900: 34 at 1600 × 900, 19 at
  312 × 204, 22 at 584 × 298 and 39 at 774 × 494
  (`docs/runs/v3_final/development/offline_run1_report.txt`, `screenshot_sizes.txt`).
  * Cause: something resized the always-on-top window during the run, and the capture is the
    viewport texture, which follows the window. What resized it, outside the game, is not
    known.
  * Fix: `autoplay.gd` `_restore_window_size()` (called by `shot()`) and `main_menu.gd`
    `_capture()` give the window the project's size back before each capture and log "window
    was resized to …; restoring …". They log a WARNING if an image is still not full size. The
    menu capture now gives up after 5 s without a drawn frame; it used to wait forever.
  * Check: the editor build's combat route, started at 800 × 450, gave 25 of 25 screenshots at
    1600 × 900 (`resize_test_stdout.txt`). A second offline run, with only the `autoplay.gd`
    fix, also gave 114 at 1600 × 900; its report is not in the repository. The final run (§5,
    §6) is the third: no resize line, and 114 of 114 at 1600 × 900.
  * What remains: the fix restores the size but does not find what changed it. An autoplay
    capture of a window that is not drawn for 5 s fails the route; the menu's capture is only
    skipped, with a log line.
* **Godot's teardown message.** The windowed debug runs print "ERROR: BUG, indexing did not
  unpair geometries from light" after their result: 70 lines in `input_test.txt` and 70 in
  `visual_probe.txt`. The headless suites and the exported app's output
  (`docs/offline_run_stdout.txt`) have none. It is an engine message, and no check failed
  with it.
* **Level III is dark.** It is dark by design (LEVEL_DESIGN.md): in the probe its mean luma is
  0.061–0.138 and up to 28.8 % of the pixels are near black, against 0.115–0.283 on Level I.
  The player's fill light (energy 0.6 on Level III) keeps the player readable. No person judged
  whether the rooms are readable enough; there are only the screenshots and the probe's
  numbers.
* **Area introductions fall back at autoplay pace.** In the final offline run, 27 of 46 area
  introductions were written by the model. The other 19 fell back to the scripted line with
  "LLMBusy model busy": peaceful 13 by the model and 4 fallbacks, combat 7 and 7, vigil 7 and 8
  (`docs/offline_run_stdout.txt`). The autoplay moves on faster than a player, and the
  dialogue holds the model (DEVELOPMENT_LOG 10.5). The share at a player's pace was not
  measured.
* **Failed or missing in the final evidence:**
  * the windowed input test's first capture, `input_00_naming_screen.png`, was not saved
    (§3.1); the 65 checks passed. The screenshot folder did not exist yet: `main_menu.gd`
    `_input_test_start()` takes this capture, and only `input_test.gd` creates the folder,
    later. The logged error is "Can't save PNG at path" (`docs/runs/v3_final/logs/input_test.txt`,
    line 8). This is not new in v3: the v2 code took the capture the same way, and the v2 run
    had the folder (`docs/runs/input_test/input_00_naming_screen.png`). The fix is to create
    the folder before the capture; it was not made in this phase;
  * the visual probe's images were not kept, only its numbers;
  * Tomas's line on the peaceful route was the scripted one (`model=false`); the log does not
    say why;
  * the report of the second offline run is not in the repository.

  No suite reported a failure, and pytest reported no skips.
* **No human playtest of v3.** No person played v3 in this phase. Every playthrough was the
  automated driver (§5) and the windowed input test, which synthesizes key and mouse events.
  The intended 30–60 minutes of play was not measured with players; the automated routes take
  115–236 s (DEVELOPMENT_LOG 10.11).
* **Teleports in the autoplay.** Long moves cross from one location into the next just across
  the doorway, and inside a location the player is put next to what is used. Only the Eastern
  Staircase was walked with real keys (§3.1). `test_levels.gd` walks all three stairs with the
  player's body and along paths.
* **Not played in a window:** the defeat ending (covered by the engine, differential and
  interaction tests, with no screenshot); loading a save, and checking a save (the routes
  autosave silently on every area entry; covered by the backend, HTTP and client tests); a
  conversation with Elowen (the routes read the Vigil Verse from the book; her lines were
  measured in E9, 27/30 in character, and in E10); the chapel trapdoor
  shortcut (covered by `test_levels.gd` and two probe poses); the second potion (covered by
  `test_second_potion_refused_by_both`).
* **Model text still has errors that no test asserts against.**
  * E9: 19/219 lines contradict the game state (κ 0.665), and the output checks flagged none
    of the 24 lines that were not in character (EVALUATION.md §6.10). Two examples from the
    final runs are in §5.
  * Aldric's model-written follow-ups sometimes add invented details, such as "the path lies
    open" or "Lady Isolde would approve".
  * Tomas's repeat check is partial: paraphrases that say "it" for "key" still pass.
  * A misspelt name that is not an accent variant, such as "Élisée", is still rejected as an
    unknown entity. The line is retried, and if the retry fails too, the fixed line is shown.
* **Secret leakage.** E10's automated 0/274 is what the patterns see. A post-hoc audit of 90
  of those lines found 2/90 paraphrased leaks that the detector missed (2.2 %, CI 0.6–7.7 %;
  one non-blind reviewer). Retrieval does not gate the character sheets (the Hollow Knight's,
  the Shadow's), and the detector drops a hidden pattern that a visible document shares
  (EVALUATION.md §6.11.1).
* **Routing to `enlist_aldric` is weak.** Across E8, E9 and E11 the router chose it for 1 of 8
  valid requests (E11 C 0/3). The vigil route's wording worked at the first attempt (§5).
* **The v3 epilogue prompt is not measured by blind labels.** The ending screen uses
  `narrator_epilogue.v4`. E6 and E6b measured v2 and v3 of the prompt, in the v2 game
  (EVALUATION.md §6.6, §6.7). E8–E11 do not cover the epilogue. For v4 there are only the
  tests in `test_narrator.py` and the three ending screens of the final offline run (§5), which
  were not labelled.
* **Non-blocking inference (SPEC G16, A14) was not measured again in v3.** The architecture is
  unchanged: the backend is a separate process, and the client sends every request as an
  asynchronous HTTP request (`godot/scripts/autoload/backend.gd`). The v2 measurement is the
  evidence: E5 timed a dialogue turn at 3.91 s p50 and 5.11 s p95 on Metal (EVALUATION.md §7).
  In the windowed input test, v2 and v3, the thinking indicator showed on the three typed
  turns with Sir Aldric (§3.1). Neither measured the client's frame time during a model turn.
* **Prompt escaping.** `classify_semif` puts the remembered turns (`recent_dialogue`) into the
  decision prompt JSON-encoded, so they cannot close a delimiter, but they are not escaped for
  chat tokens.
* **Rendering cost.** Up to 2 279 draw calls and 5.34–8.09 ms of GPU time per frame in the
  probe. Nothing culls the other storeys. These are single measurements per pose on one
  machine.
* **Evaluation limits.** One 4B quantized model, one run of each experiment with one seed set,
  AI annotators (moderate κ 0.665 on state contradictions; one persona annotator saw about 40
  of another's input lines, disclosed in EVALUATION.md §6.10), and a post-hoc, non-blind leak
  review. E1–E7 reproduce only at the commits they were recorded at (`RECORDED_AT` in
  `eval/run_eval.py`).
* **One machine.** Everything ran on one M4 Mac with macOS 26.6. Other Apple Silicon Macs and
  macOS versions have not been tried. Intel Macs are not supported.

### 9.2 v2 list (commit `928bb5e`), kept as recorded

Written for v2. Where v3 changed an item, a note in brackets says so; the other items were
not examined again for v3.

* Only one machine (M4, macOS 26.6). Other Apple Silicon Macs and macOS versions have not
  been tried. Intel Macs are not supported.
* No human play-testing study. Playability evidence is the automated playthrough plus the
  author's manual runs during development. [v3: no person played v3 in this phase, §9.1.]
* Model output quality is measured statistically (EVALUATION.md) rather than asserted by
  unit tests, because it is stochastic.
* The windowed input test synthesizes OS-level events in the real window. It does not move
  the physical mouse or press physical keys, and no person played the final build for this
  report.
* Click-to-walk paths come from a navigation mesh baked from the static colliders. Moving
  NPCs are not part of it, and a path from on top of a prop is planned from the floor beside
  it (§3).
* The combat route was run with the final exported app (§5), but outside the sandbox.
  The defeat ending is covered by the engine, server and differential tests and by the
  client's fatal counter-attack check (§3.2), not by a playthrough. [v3: all three routes ran
  inside the sandbox, §6; defeat is still not played, §9.1.]
* Line of sight for attacks and clicks uses the static colliders (walls, door leaves, props),
  not the ceiling layer. A blow cannot pass through a wall or a closed door, but the check
  does not consider beams or arches, which hang above head height.
* The ceiling and camera checks sample fixed rays, poses and spots (§3.2): 3 990 rays, 992
  camera poses, and 31 of 36 standing spots, since 5 lie inside props. Places between the
  samples were checked by eye in the screenshots only. [These are v2 numbers; the v3 log
  prints only the total.]
* The visual probe's GPU times come from one machine and one run per pose, averaged over 90
  frames. They show the ceilings did not make rendering slower on this machine; they are not
  a benchmark.
* In the windowed input test the quest steps before the crypt are posted to `/action`
  (the same validation as in play) rather than played; the full quest with real clicks is
  the autoplay in §3.4 and §5. [v3: the steps up to the sun seal and from the Eastern
  Staircase to the throne room are posted the same way, §3.1.]
* Model-written text still contains factual errors that no test asserts against: NPC lines on
  turns without an action, the follow-up sentence on action turns, and the epilogue's opening
  and closing (EVALUATION.md §5.2, §6.5, §6.6, §8). The fixed outcome sentences and the
  epilogue recap are deterministic and tested.
* NPCs do not always use the player's name: 28/72 named turns overall, 14/24 when asked about
  it (E7). Sir Aldric sometimes says "stranger" and the name in one line. A name the model
  transliterates into another script ("Mira" for "Мира") is not recognised and leads to the
  scripted line. A name written without its accents is recognised.
* The name rules do not detect confusable look-alike text (RESPONSIBLE_AI.md L8).

### 9.3 v4 (Phase 11)

* **The inspector's interface is tested with Streamlit's AppTest, not in a browser.**
  `tests/test_dashboard.py` drives `tools/dashboard/app.py` headless (`streamlit.testing.v1`):
  its widgets, buttons, session state and the shown tables. Nothing here checks how the page
  looks in a browser. The three AppTest functions are skipped where Streamlit is not installed
  (`requirements-dashboard.txt` is optional).
* **No test runs the inspector with the dialogue model loaded.** Its model path is tested with
  `tests/fakes.FakeLLM` and with the prompt-preview stand-in. The isolation test patches Python's
  file, listing and socket calls, then checks that nothing new was written under `HOME`.
* **Some v4 tests need optional installs.** Four functions of `test_semantic_retrieval.py` need
  the real embedding model (`needs_embedder`), and seven LoRA functions of
  `test_finetune_prepare.py` need torch from the fine-tuning environment (`.venv-ft/`). They are
  skipped where these are missing, so a pass there does not cover them. In run 4 on the
  development machine none was skipped (the log reports 1689 passed and no skips; runs 1–3
  likewise, §2). The other
  semantic tests use a hashed bag-of-words embedder with `min_similarity` 0. So the 0.55 threshold
  applies only in the tests with the real model, in E12 and in the game.
* **The gate tests sample the route states.** The gate is applied by construction in every state
  (RESPONSIBLE_AI.md V1). The tests check it at the start, every fourth step and the last
  step of each route with the fake embedder, and at every tenth step with the real model, using a
  sample of each state's hidden chunks as queries. They do not try every state or every chunk.
* **The routes with the new retrieval.** `test_the_three_routes_play_through_dialogue_with_hybrid_retrieval`
  plays the three routes with hybrid retrieval and the fake embedder. Semantic retrieval with the
  real model plays the routes only in the v3 tests that take `DEFAULT_CONFIG` (§1.2), and only
  where the model is installed. In each of the four final runs the routes in the rebuilt app ran
  with the shipped defaults (semantic, few-shot intent): the three routes reached their endings,
  and the backend's turn log shows 14 of 17 dialogue turns answered with semantic retrieval, 3
  without retrieval and 0 fallbacks (§5, §6). That is one launch per route in each run, with the
  autoplay's fixed lines; it is not a measure of how often semantic retrieval helps or hurts a
  player's turn.
* **Offline: the suite checks it in-process, the sandbox checks the app.**
  `test_semantic_retrieval_works_with_the_network_switched_off` refuses sockets inside the test
  process; it is not the sandbox of §6. The rebuilt v4 app passed the sandboxed offline test on
  the three routes with 0 non-loopback endpoints in each final run, and its frozen backend
  answered with semantic retrieval inside the same sandbox
  (`docs/runs/v4_final_run4/logs/semantic_smoke.txt`; run 3: `docs/runs/v4_final_run3/logs/semantic_smoke.txt`;
  run 1: `docs/runs/v4_final/logs/semantic_smoke.txt`; §6). In run 4 it also went through the trust
  confirmation there, with `--no-model` (`docs/runs/v4_final_run4/logs/confirm_smoke.txt`, §6). The
  sandbox's limit is v3's: it does not stop a process from listening on all interfaces (§6).
* **The level suite's frame-timing check failed once in run 1.** `test_levels.gd` had 138
  passed and 1 failed ("no frame of the opening stalls for the bake": longest frame 13.7 ms, the
  limit half of a 22.7 ms reference bake), then 139 passed in each of three reruns with nothing
  else running (§3). Runs 2, 3 and 4 passed it the first time (139 passed, 0 failed; §3). The cause
  was not established. The Godot code and the test are unchanged since `4d0170a`, where the suite
  passed. The check compares two timings taken in the same run, so it can fail again.
* **The windowed input test failed one check in run 3.** `input_test.gd` had 64 passed and 1
  failed: "W climbs the second flight to the upper landing at 9 m (y=6.88, z=15.8)"
  (`docs/runs/v4_final_run3/logs/input_test.txt`). The 6 s walk timed out halfway up the second
  flight; the screenshot taken after it (in `<scratch>`, not committed) shows the player in the
  middle of the clear stair, not caught on anything, and the next checks passed. Three reruns with
  nothing else running passed, 65 passed and 0 failed each (`input_test_rerun1.txt`–`rerun3.txt`,
  exit codes in `status.txt`; §3.1); the Mac switched to battery power during rerun 1, so reruns
  2 and 3 ran on battery, for which macOS Low Power Mode is set (per-source setting read
  afterwards; `docs/runs/v4_confirm_timing/`, §3.1). The cause was
  not established. No client file changed in v4
  (`git diff 24b01c3 -- godot` is empty), and the same check passed in runs 1 and 2 and in v3
  (y=9.00, z=10.1). The walk has a time limit, so the check can fail again. It is reported as a
  failure followed by passing reruns, like run 1's level-suite failure. In run 4 (the trust
  confirmation changed no client file either) the whole test passed the first time, 65 passed
  and 0 failed, the stair check at y=9.00, z=10.1, on AC power
  (`docs/runs/v4_final_run4/logs/input_test.txt`, §3.1).
* **Defect A, found after run 1 and fixed: two model loads at once** (DEVELOPMENT_LOG.md 11.8).
  * *Found.* In run 1 the backend's console log (`docs/runs/v4_final/offline_run_stdout.txt`,
    `logs/input_test.txt`) ended after faiss's loader in all four starts (the three routes and the
    input test): "Loading faiss." in each route, "Successfully loaded faiss." in the input test.
    The lines that v3's logs had after it were missing: the model's load time (`castle.llm`) and
    the area introductions (`castle.narrator`; v3's stdout had 46 of them, 49 narrator lines in
    all). The file log of the same
    backends (`docs/runs/v4_final/logs/backend_file_log.txt`, copied afterwards from
    `<data dir>/logs/backend.log`) has every line, including the dialogue model's loads (2.59 s,
    1.02 s, 0.77 s, 2.64 s) and the area introductions. So in run 1 the dialogue model did load in
    all four starts.
  * *Cause.* `Backend.start` (`backend/server.py`) starts the dialogue model's load (thread
    `llm-loader`) and, because v4 made `semantic` the default, the load of the embedding model and
    the FAISS index (thread `semantic-index`) at the same moment. The second thread starts only when
    retrieval is not `bm25`, so with the default settings the race exists only since the v4 default
    change; no earlier commit had `semantic` as its default (from `ee01b21` on, `--retrieval semantic`
    or `hybrid` could already start the second thread).
    llama-cpp-python's `Llama.__init__` wraps the load in `llama_cpp._utils.suppress_stdout_stderr`,
    which `dup`s the process-wide file descriptors 1 and 2, points them at /dev/null and restores
    them afterwards; that is not thread-safe. Two overlapping loads can (a) leave stdout and stderr
    on /dev/null for the rest of the process (the console log is lost; the file log is not), or
    (b) fail the dialogue model's load with `OSError: [Errno 9] Bad file descriptor`: its status
    becomes `error`, and the game falls back to the scripted lines for the whole session.
  * *Reproduced before the fix.* The development backend, 5 starts: the model loaded 3 times,
    failed 2 times, and the console kept its load line once
    (`docs/runs/v4_final_run2/logs/load_probe_dev_before_fix.txt`). Run 1's frozen backend, 10
    standalone starts: 3 loaded, 7 failed, the load line kept 3 times
    (`load_probe_frozen_before_fix.txt`). The game's client starts the same backend, so the build
    of run 1 could lose its dialogue model at start; run 1's four starts happened not to.
  * *Fix A.* `LLAMA_LOAD_LOCK`, a `threading.Lock` in `backend/ai/llm.py`, is held around every
    `Llama(...)` construction in the backend (`LocalLLM._load` and `embeddings.Embedder.__init__`).
    The load timers start after the lock is acquired, so `load_seconds` still measures the load.
    Tests: `test_the_dialogue_and_embedding_models_never_load_at_the_same_time` and its control
    `test_the_overlap_check_sees_an_overlap_without_the_lock` (§1.2).
  * *After the fix.* Run 2: the frozen backend 10 starts, 10 loaded, 0 failed, the console kept the
    load line 10 times; the development backend 10 / 0 / 9 (that probe's files were not kept, so
    which line was lost and why was not established); then 20 development starts, 20 / 0 / 20,
    with the console still alive at the end in 20 (`docs/runs/v4_final_run2/logs/load_probe_frozen.txt`,
    `load_probe_dev.txt`, `load_probe2_dev_after_fix.txt`). Run 3: frozen 10 / 0 / 10, development 10 / 0 / 10
    (`docs/runs/v4_final_run3/logs/load_probe_frozen.txt`, `load_probe_dev.txt`). In run 3 the
    console has the dialogue model's load line in all four starts, and the offline run's stdout has
    49 narrator lines. Run 4: frozen 10 / 0 / 10, development 10 / 0 / 10
    (`docs/runs/v4_final_run4/logs/load_probe_frozen.txt`, `load_probe_dev.txt`), and the model was
    ready in each of its three routes and in its input test (§5, §3.1).
  * *Residual*, unchanged from v3, because the suppression itself is llama-cpp-python's: a line
    logged *while* a model is loading still reaches only the file log. In runs 2 and 3, faiss's "Successfully loaded
    faiss." is missing from the console in every start with the dialogue model (the three routes and
    the input test; the console of the smoke test, run with `--no-model`, has it) and present in the
    file log of each run (`logs/backend_file_log.txt`), written while the dialogue model loaded; in run 2 the peaceful
    route's model-load line is missing from the console too
    (`docs/runs/v4_final_run2/offline_run_stdout.txt`). After the loads the console carried on.
    Run 4 (`docs/runs/v4_final_run4/logs/backend_file_log.txt`, added after the run as in runs
    1–3): the offline console (`offline_run_stdout.txt`) has all 49 narrator lines of the file log
    for its three starts (46 area introductions and 3 epilogue framings; some are written into the
    middle of a Godot output line, as both processes write to the same stdout capture). It lacks
    faiss's "Successfully loaded faiss." in the three route starts, and the peaceful route's
    model-load line ("model Qwen_Qwen3.5-4B-Q4_K_M.gguf loaded in 2.58s" at 01:27:49, in the
    offline test's first route), as in run 2; the combat and vigil consoles have their load lines
    (0.90 s, 0.62 s). The input test's console (`logs/input_test.txt`) has both its faiss line and
    its load line (2.43 s), and the two smoke tests' consoles (`--no-model`) have the faiss line.
    Which of these lines reach the console differs from start to start; run 3 happened to keep
    all four load lines.
  * *The experiments were not affected.* The harnesses load the models one after the other in the
    caller's thread (`llm.load_blocking()` in `eval/run_eval.py` and `tools/dashboard/inspector.py`;
    `ensure_semantic()` lazily in `eval/run_eval_v4.py` and `Retriever.retrieve`), so E1–E14 and
    the regression check never ran two loads at once.
* **Defect B, found after run 1 and fixed: the query embedding stalled next to the running game**
  (DEVELOPMENT_LOG.md 11.8; EVALUATION.md §6.13).
  * *Found.* The backend's turn log (`<data dir>/logs/dialogue.jsonl`) of run 1 records, for every
    semantic dialogue turn of the exported app, a `retrieval_ms` (the retrieve node: the gate, the
    query embedding and the FAISS search) of 746.9–1643.3 ms: median 930.8 ms (n = 14) on the
    routes, and 766.6 and 1077.5 ms in the input test (`docs/runs/v4_final/logs/turns.txt`). Run 2:
    median 857.4 ms, 559.3–1194.9 ms (n = 14); input test 827.7 and 1016.6 ms
    (`docs/runs/v4_final_run2/logs/turns.txt`). E12 had measured 3.9 ms at the median inside
    turns, with the harness and no game running.
  * *Cause, measured.* Without the game, the frozen backend of run 2 took 1.96–11.31 ms for five
    questions; with four `yes > /dev/null` processes running, 1289.06, 100.78, 981.71 and 9.64 ms
    for its four questions with retrieval (the fifth was a greeting, without retrieval;
    `docs/runs/v4_final_run2/logs/latency_frozen_before_thread_fix.txt`). Embedding a query is a
    batch decode, and llama-cpp-python's default `n_threads_batch` is `multiprocessing.cpu_count()`
    (10 on the M4: 4 performance and 6 efficiency cores); `Embedder` set only `n_threads` (4). The
    batch threads meet at a barrier after each operation, so one busy core stalls them all.
  * *Fix B.* `Embedder` passes `n_threads_batch=n_threads` (4) (`backend/ai/embeddings.py`). Test:
    `test_the_embedder_uses_its_own_thread_count_for_batches_too` (§1.2). The benchmark of the
    query embedding over 60 E12 questions (`docs/runs/v4_final_run3/logs/embed_threads_bench.txt`;
    median / p95 / max): idle, the default 2.1 / 3.6 / 22.5 ms and 4 threads 1.9 / 2.2 / 2.7 ms;
    with four CPU burners 22.7 / 153.8 / 237.9 ms against 4.7 / 5.6 / 6.5 ms; with eight 23.0 /
    262.5 / 3832.9 ms against 4.6 / 7.6 / 11.6 ms (EVALUATION.md §6.13 has 2 and 1 threads too).
    The vectors were identical for every thread count (max |diff| 0), and the committed index
    equals a rebuild (`tools/build_index.py --check`: max difference 0.0e+00, an output not kept in
    the run folders;
    `test_the_committed_index_loads_and_equals_a_rebuild` passed in runs 3 and 4), so the stored
    index and E12's quality figures stand.
  * *After the fix.* Run 3's frozen backend, five questions: 1.74–5.76 ms idle, 3.47–5.98 ms with
    four CPU burners (`docs/runs/v4_final_run3/logs/latency_frozen.txt`). In the game (run 3's
    `logs/turns.txt`): the retrieve node took 7.8 ms at the median (3.4–17.8 ms, n = 14) on the
    routes, and 7.1 and 14.0 ms in the input test; a turn took 7.99 s at the median, against 9.34 s
    in run 1 and 8.97 s in run 2. Run 4, the same measurements: the frozen backend 1.72–9.02 ms
    idle and 3.26–6.5 ms with four CPU burners, a turn 6.466–6.922 s and 6.511–6.978 s
    (`docs/runs/v4_final_run4/logs/latency_frozen.txt`); in the game the retrieve node 7.2 ms at
    the median (3.4–18.1 ms, n = 14) on the routes and 20.3 and 6.7 ms in the input test, a turn
    8.08 s at the median on the routes (`logs/turns.txt`). Its benchmark
    (`docs/runs/v4_final_run4/logs/embed_threads_bench.txt`; median / p95 / max; the vectors again
    identical, max |diff| 0): idle, the default 2.1 / 3.7 / 6.3 ms and 4 threads 1.9 / 2.3 / 2.7 ms;
    with four CPU burners 17.8 / 51.2 / 337.3 ms against 4.5 / 8.1 / 47.3 ms; with eight 25.0 /
    357.5 / 4033.5 ms against 4.6 / 6.0 / 16.0 ms.
  * *Not established.* The cause of E12's few slow turns (276–1370 ms) was not recorded. The
    benchmark shows that the default batch threads give a tail of that size under load, so E12's
    slow turns are consistent with defect B, but it is not shown to be their cause.
* **Not kept from the v4 final runs:** the 114 offline screenshots of each run and the input
  test's screenshots of each run and rerun (in `<scratch>`, not committed; the v3 set is in
  `docs/screenshots/`), the probe's images, the per-file counts of the suite (§2), the files of
  run 2's development load probe (`load_probe_dev.txt` keeps only the counts per start), and the
  driver and probe scripts of each run (in `<scratch>`; run 4's also include
  `confirm_smoke.sh`).
  `input_00_naming_screen.png` was again not saved (§3.1, §9.1), and the windowed runs again
  printed 70 lines "ERROR: BUG, indexing did not unpair geometries from light" each.
* **No human playtest of v4 is recorded.** Every v4 playthrough in the evidence is the automated
  driver (§5) or the windowed input test (§3.1), as for v3.
* **The v4 harness is not run by the suite.** No test runs the experiments of `eval/run_eval_v4.py`,
  not even with the fake model; v3's harness has `test_fake_dry_run_of_every_experiment_and_the_report`.
  The tests check its constants, its result names and its E14 comparison table. Its code paths
  were checked by its `--fake` dry run, which is not part of the suite. The regression check
  (`--exp v4_defaults`) has one test of its configuration:
  `test_the_regression_check_compares_the_game_defaults_with_the_recorded_configuration` checks its
  two arms, its invalid-state rule and its result name, not its run. The check itself ran once with
  the real model, after the default change (`eval/results/v4_defaults_regression.json`,
  `wall_seconds` 2495.3; log `eval/results/run_v4_defaults_regression_log.txt`). Its repro arm
  repeated the recorded outcome and line of every item, E8 119/119 and E11 103/103, which checks
  that the harness replays E8 and E11. Its summary was then recomputed from the saved items,
  without a new model run, because it had first counted the per-action turn counter as an invalid
  state (the JSON's `summary_note`). The results are in EVALUATION.md §6.16.1 and RESPONSIBLE_AI.md
  L24, L26. The post-hoc confirmation check (`--exp v4_confirm`, this commit) is covered the same
  way: `test_the_confirmation_check_adds_only_the_trust_confirmation_to_the_v4_arm` checks its arm,
  its result name and how it tells an applied action from an offered one, not its run. It ran once
  with the real model (`eval/results/v4_confirm_check.json`, `wall_seconds` 1811.5; log
  `eval/results/run_v4_confirm_check_log.txt`; EVALUATION.md §6.16.3).
* **E14's training and evaluation are tested only by their own run.** `tests/test_finetune_prepare.py`
  covers `prepare.py`, `evaluate.py`'s metrics on a hand-worked example, its results layout and
  the LoRA layers on a tiny random BERT. Training bge-small with `train.py` and evaluating the
  checkpoints with `evaluate.py` were run once, for E14 (`eval/results/e14_finetune.json`).
* **The v4 measurements are not tests.** E12 and E13 are single runs with one seed per row, and
  their blind labels come from AI annotators. E14 is one run of three seeds per variant
  (EVALUATION.md §6.13–§6.15; RESPONSIBLE_AI.md L22, L25).
