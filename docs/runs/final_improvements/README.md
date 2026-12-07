# Evidence for the roofs, doors, left-click combat and input-router work

Raw outputs of the runs reported in TEST_REPORT.md §1, §3.1–§3.4 and §5 for this phase.
Earlier runs in `docs/runs/` are kept unchanged. Screenshots were converted from PNG to
JPEG to keep the repository small. Home-directory paths in the logs are written as `~`.

| Folder | What it holds | TEST_REPORT |
|---|---|---|
| `headless/` | Final outputs of pytest (622 passed), Dafny (189 verified), `check_scripts.gd` (32), `test_client.gd` (125/0) and `test_interaction.gd` (143/0), plus the verbose list of all 143 interaction checks and the run with the 11 review fixes reverted (19 failed) | §2, §3, §3.2, §4 |
| `input_test/` | Windowed input test with synthesized OS events and the real model: log (55 passed, 0 failed) and screenshots `input_00`–`input_15` | §3.1 |
| `probe/` | Visual probe on the code before this phase (`before_probe.json`, `before_*.jpg`) and on the final code (`final_probe.json`, `final_*.jpg`); `*_gaps.jpg` are the magenta-background passes, where magenta marks a view out of the castle; `final_door_*` stop the doors half-way | §3.3 |
| `autoplay_editor/` | Peaceful and combat autoplay in a real window from the editor build: logs and the combat route's crypt and ending screenshots | §3.4 |
| `exported_combat/` | Combat route of the rebuilt app: log and the crypt and ending screenshots | §5 |
| `title_camera/` | Four frames of the title screen's camera path after it was moved clear of the new gate-hall pillars and arches | §3.2 |

The offline-sandbox run of the rebuilt app (peaceful route) wrote `docs/screenshots/`,
`docs/offline_test_report.txt` and `docs/offline_run_stdout.txt`.
