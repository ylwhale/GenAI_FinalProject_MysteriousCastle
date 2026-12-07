# v2 results ("The Shadow Beneath", commit 928bb5e)

These files are the screenshots and the offline-test report of the v2 game (four areas,
one quest chain), recorded before the three-level expansion. They are kept unchanged as
historical evidence. They were made by `tools/offline_test.sh` on the exported app at commit
`928bb5e` and lived in `docs/screenshots/`, `docs/offline_test_report.txt` and
`docs/offline_run_stdout.txt` until the expansion; the v3 runs now write to those paths.

| File | What it shows |
|---|---|
| `screenshots/*.png`, `screenshots/autoplay_log_peaceful.txt` | the v2 peaceful autoplay route, run offline in the exported app |
| `offline_test_report.txt` | the v2 offline test: no network access, the app's processes, the ending reached |
| `offline_run_stdout.txt` | the app's standard output in that run |

The other folders in `docs/runs/` are also v2 runs (`final_improvements/`, `input_test/`
and the `autoplay_log_*` files).
