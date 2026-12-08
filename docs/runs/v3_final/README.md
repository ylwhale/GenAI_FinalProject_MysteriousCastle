# v3 final verification logs ("The Curse of Morvane")

These are the logs of the last verification of the three-level expansion. Everything was run on
the working tree that was then committed with this folder (HEAD `b88f110` plus the final
changes: the screenshot fixes in `godot/scripts/autoplay.gd` and `godot/scripts/ui/main_menu.gd`,
the report-only invalid-state correction in `eval/run_eval_v3.py` with its test, and a grep line in
`tools/offline_test.sh`). `$HOME` is written as `~`.

The run order was:
1. `tools/build_app.sh`;
2. `tools/offline_test.sh`, whose results are in `docs/offline_test_report.txt`, `docs/offline_run_stdout.txt` and `docs/screenshots/`;
3. the steps below, one after another.

| File | Command | Result |
|---|---|---|
| `logs/status.txt` | every step's exit code and time, plus the app bundle checks | all steps exit 0 |
| `logs/dafny.txt` | `tools/verify.sh` | 198 verified, 0 errors; the regenerated Python translation is byte-identical |
| `logs/pytest.txt` | `.venv/bin/python -m pytest -q -p no:cacheprovider` | 1550 passed |
| `logs/pytest_after_save_test.txt` | the same command, re-run after `tests/test_expansion_fixes_engine.py`'s history test was made to save and load after every step of the three routes (a test-only change; same number of tests) | 1550 passed |
| `logs/godot_check_scripts.txt` | `godot --headless --path godot -s tests/check_scripts.gd` | 37 scripts, 0 failed |
| `logs/godot_test_client.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_client.gd` | 329 passed, 0 failed |
| `logs/godot_test_interaction.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd` | 241 passed, 0 failed |
| `logs/godot_test_levels.txt` | `godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd` | 139 passed, 0 failed |
| `logs/input_test.txt`, `input_test/` | `godot --path godot -- --input-test --shots=<dir>`: real window, real backend and model | 65 passed, 0 failed |
| `logs/visual_probe.txt` | `godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<dir> --label=final` | 39 poses and 10 door poses (the probe images are not kept) |

`development/` holds the evidence of a defect found and fixed during this final phase:
- `offline_run1_report.txt` is the first offline run of the phase. All three routes passed, but
  80 of its 114 screenshots were smaller than 1600 × 900, because the always-on-top window was
  resized while the run was going (`screenshot_sizes.txt`).
- Since then, both capture paths (`autoplay.gd` `shot()` and `main_menu.gd` `_capture()`) give
  the window the project's size back before each capture, log it, and warn if an image is still
  not full size. The menu capture also no longer waits forever for a frame.
- `resize_test_stdout.txt` is the check: the editor build's combat route, started in an
  800 × 450 window, gave 25 of 25 screenshots at 1600 × 900.
