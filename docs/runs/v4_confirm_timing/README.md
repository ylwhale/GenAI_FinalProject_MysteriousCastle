# Timing control for the confirmation check, and the power states of the v4 runs

**Not a final run.** This folder holds a timing control made after the post-hoc confirmation
check (`eval/results/v4_confirm_check.json`, the section "Post-hoc check: the same arm with the
trust confirmation (not pre-registered)" of `eval/results/summary_v4.md`, EVALUATION.md §6.16.3),
run twice (first on battery with Low Power Mode, then on AC power), and the power-state records
it relies on. It changes no result of that check: it tests what its latency figures can be
attributed to. It also gives the power state of the regression check and of the final runs (runs
1 and 2, of earlier trees, and run 3, of the code of commit `4717983`, all on 2026-12-08; run 4,
of this commit's code, on 2026-12-09). All times are local times on the development machine
(Apple M4, macOS 26.6.2). `$HOME` is written as `~`.

## Why the control was run

The check ran the regression check's E8 and E11 items with the same seeds in one new arm,
`v4_confirm` (the `v4` arm plus `confirm_trust: True`), and compared it with the `v4` arm as
recorded in `eval/results/v4_defaults_regression.json`. Its summary shows `v4_confirm` slower:
E8 p50 6.614 → 9.247 s; E11 p50 6.608 → 9.515 s, mean 5.43 → 7.864 s (`summary_v4.md`). The two
arms did not run under the same power state:

- the regression check (the recorded `v4` arm) ran on 2026-12-08 at about 12:35–13:17, on AC
  power (`environment.date` 13:16:51 and `wall_seconds` 2495.3 in its JSON);
- the confirmation check ran on 2026-12-08 at about 23:27–23:57 (`environment.date` 23:57:41 and
  `wall_seconds` 1811.5), on battery since 22:13:49 (`power_source_transitions.txt`), for which
  macOS Low Power Mode is set (`lowpowermode_by_source.txt`, read after the battery control).

Every item but per067 was slower (per067's `v4_confirm` turn answered with a fixed line instead
of a generated one: 3.472 s against 6.472 s). The median per-item ratio of the `v4_confirm` turn to the
recorded `v4` turn was E8 1.41 and E11 1.46; the other items' ratios ranged from 1.27 to 2.00 on
E8 and from 1.30 to 2.14 on E11 (`items` in `v4_confirm_check.json`). Every line but per067's was
identical.
So the difference could be the power state and not the confirmation. The control ran both arms
under one power state: first on battery with Low Power Mode, as the check ran; then on AC with
Low Power Mode off, the power source the recorded `v4` arm ran on. A `latency_note` with these facts
and the battery control's result was added to `v4_confirm_check.json` after the run, and later
the AC control's result; `summary_v4.md` prints it.

## Files

| File | What it is |
|---|---|
| `timing_control.py` | The control. It reads the two result files (`v4_defaults_regression.json` and `v4_confirm_check.json`, through `run_eval_v4._load_result`), loads the dialogue model once (`run_eval_v4.load_llm`), and runs the first N E11 items of the regression check (in its order) through the `v4` arm (`V4_DEFAULTS`) and the `v4_confirm` arm (`V4_CONFIRM`) with each item's recorded seed (`run_eval_v4._consequential_arm`, as the check did), in one process. The arm that goes first alternates per item (`v4` first on the 1st, 3rd, … item). For each turn it records the time and whether the line equals the recorded `v4` line. It prints each row and writes only the output path it is given |
| `timing_battery_low_power.json` | Its output for N = 20 and the label `battery_low_power`: per item (`cq001`–`cq020`) the recorded `v4` turn, the check's `v4_confirm` turn, this control's two turns and whether each line equals the recorded `v4` line; the summary (medians, the two median ratios, the line counts, `wall_s` 312.8) |
| `power_battery_low_power.txt` | The power state at the start (2026-12-09 00:01:22) and at the end (00:06:39) of the battery control: drawing from 'Battery Power', the battery at 85 % and then 83 %, discharging, `lowpowermode 1` both times |
| `timing_ac.json` | The same control's output for N = 20 and the label `ac`, run on AC power: the same fields as `timing_battery_low_power.json` (the recorded `v4` and check `v4_confirm` turns are the same figures in both files), `wall_s` 215.5 |
| `power_ac.txt` | The power state at the start (2026-12-09 01:21:42) and at the end (01:25:21) of the AC control: drawing from 'AC Power', the battery at 80 %, AC attached, not charging, `lowpowermode 0` both times |
| `power_source_transitions.txt` | The Mac's switches between AC (`AC`) and battery (`BATT`), read from `pmset -g log`: 14 lines, from 2026-12-07 00:01:38 to 2026-12-09 00:32:37 (the last line, "2026-12-09 00:32:37 AC", the switch back to AC after the battery control) |
| `lowpowermode_by_source.txt` | The Low Power Mode setting per power source, read from `pmset -g custom` after the battery control: `lowpowermode 1` on battery, `0` on AC |

## How it was run

The battery control ran from `<scratch>`, with N 20 and the label `battery_low_power`, on
2026-12-09 from 00:01 to 00:07, on battery power with Low Power Mode on
(`power_battery_low_power.txt`; `wall_s` 312.8 in the output). Its script, its output (then named
`timing_battery.json`) and the power file were copied into this folder afterwards: the output
renamed `timing_battery_low_power.json`, and the battery's id dropped from the power file. The
exact command line, and whether a wrapper such as `caffeinate` was used, were not recorded.

The AC control ran the script in this folder from the project root, with N 20 and the label `ac`,
on 2026-12-09 from 01:21:42 to 01:25:21, on AC power with Low Power Mode off (`power_ac.txt`;
`wall_s` 215.5 in the output), before final run 4 (`docs/runs/v4_final_run4/`). Its command was
recorded; it wrote its output straight into this folder:

```bash
caffeinate -i .venv/bin/python docs/runs/v4_confirm_timing/timing_control.py 20 docs/runs/v4_confirm_timing/timing_ac.json ac
```

The script imports `eval/` relative to the working directory, so it runs from the project root.
To run it again from there (the label is only written into the output's summary):

```bash
.venv/bin/python docs/runs/v4_confirm_timing/timing_control.py 20 <out.json> <label>
```

It reads the two result files and writes only the output path it is given; it does not change
`eval/results/`.

## The result

`timing_battery_low_power.json` and `timing_ac.json`, the first 20 E11 items:

| | `v4` | `v4_confirm` |
|---|---|---|
| Median turn as recorded (regression check on AC / confirmation check on battery) | 6.356 s | 9.053 s |
| Median turn in the battery control (both on battery, Low Power Mode) | 8.598 s | 8.590 s |
| Median turn in the AC control (both on AC, Low Power Mode off) | 5.967 s | 5.959 s |
| Line equal to the recorded `v4` line, in the battery control | 20/20 | 20/20 |
| Line equal to the recorded `v4` line, in the AC control | 20/20 | 20/20 |

- Battery control: the median per-item ratio of its `v4_confirm` turn to its `v4` turn was 1.005;
  of its `v4` turn to the recorded `v4` turn, 1.348. Its `v4_confirm` median (8.590 s) is below
  the check's on the same 20 items (9.053 s), both on battery, so it did not reproduce the check's
  times exactly; the cause of that difference was not measured.
- AC control: the median per-item ratio of its `v4_confirm` turn to its `v4` turn was 1.001; of
  its `v4` turn to the recorded `v4` turn, 0.938.

The battery control alone showed that under one power state the two arms took the same time at
the median (ratio 1.005), and that both were slower than the turns recorded on AC (`v4` 1.348
times). With both controls: under each power state the two arms took the same time (1.005 on
battery, 1.001 on AC); on AC both were at about the recorded `v4` times (`v4` 0.938 times them),
on battery with Low Power Mode about 1.35 times them. So the check's latency difference came with
the power state it ran under, not with the confirmation; and fix B, which the recorded `v4` arm
ran before (the regression check ran before it; EVALUATION.md §1.2) while both controls ran after
it, did not make these turns slower on AC.

Limits: 20 items of E11 only, one run under each power state. None of them was offered a trust
confirmation (E11 offered none in the check; per067, the one E8 item that was, is not among
them), so neither control times a turn that asks the trust question. Eight of them (cq004–cq011)
were offered a verdict confirmation in both the recorded `v4` arm and the check's `v4_confirm` arm
(`confirm_action` in `v4_confirm_check.json`). The controls show that the two arms' code paths
cost the same on these items, and that the check's slowdown is not the trust confirmation's. The
battery control alone did not separate the power state from fix B (its ratio of 1.348 mixes
both); the AC control compares the recorded `v4` turns with turns after fix B on the same power
source.

## Power states of the v4 runs

From `power_source_transitions.txt`, the result files, each final run's `logs/turns.txt` and the
backend's turn log (`~/Library/Application Support/MysteriousCastle/logs/dialogue.jsonl`, not
committed). All on 2026-12-08 unless another date is given:

| What | When | Power |
|---|---|---|
| Regression check (`v4_defaults_regression.json`, the recorded `v4` arm) | about 12:35–13:17 | AC (from 2026-12-07 21:03:36 to 14:49:58) |
| Final run 1 (`docs/runs/v4_final/`): its dialogue turns, routes and input test | 17:02–17:15 | AC (from 15:32:38 to 18:38:17) |
| Final run 2 (`docs/runs/v4_final_run2/`) | 17:52–18:04 | AC |
| Final run 3 (`docs/runs/v4_final_run3/`): routes and first input test | 18:20–18:32 | AC |
| Run 3's input-test rerun 1 (its dialogue turns) | 18:37:21–18:38:33 | AC, then battery from 18:38:17: after its three turns with Sir Aldric and a few seconds before its last dialogue turn (the Hollow Knight's, which the turn log records as ending at 18:38:33 after 12.8 s) |
| Run 3's input-test reruns 2 and 3 (their dialogue turns) | 18:39:22–18:41:14 and 18:41:59–18:43:25 | battery (Low Power Mode set for battery, read afterwards) |
| Confirmation check (`v4_confirm_check.json`) | about 23:27–23:57 | battery from 22:13:49 (Low Power Mode set for battery, read afterwards) |
| The battery control (`timing_battery_low_power.json`) | 2026-12-09 00:01:22–00:06:39 | battery (from 22:13:49 to 2026-12-09 00:32:37), Low Power Mode (`power_battery_low_power.txt`) |
| The AC control (`timing_ac.json`) | 2026-12-09 01:21:42–01:25:21 | AC (from 2026-12-09 00:32:37), Low Power Mode off (`power_ac.txt`) |
| Final run 4 (`docs/runs/v4_final_run4/`): routes and input test | 2026-12-09 01:28:07–01:34:59 and 01:38:44–01:39:50 | AC; its `logs/status.txt` gives `'AC Power';  lowpowermode 0` at the run's start and end |

The windows of the final runs are those of their dialogue turns in each run's `logs/turns.txt`.
Their routes and first input tests all ran on AC, run 4's included. In the turn log, run 3's input test on AC took
7.2–9.1 s per dialogue turn (`docs/runs/v4_final_run3/logs/turns.txt`); rerun 1's turns took
7.8–8.9 s and then 12.8 s for the last; reruns 2 and 3's took 11.0–15.2 s. All three reruns still
passed 65 of 65 (`docs/runs/v4_final_run3/logs/input_test_rerun1-3.txt`). This changes no result
of the final runs; TEST_REPORT.md §3.1 and run 3's README note it where the reruns are described.

## Not recorded

- `lowpowermode_by_source.txt` gives the setting as it was read, after the battery control;
  `power_battery_low_power.txt` shows it on at that control's start and end, and `power_ac.txt`
  off at the AC control's. That it was the same during the earlier battery periods (the reruns,
  the confirmation check) and the earlier AC periods (the regression check, runs 1-3) is not
  recorded separately.
- Neither control's console output (each row as it was printed) is in this folder; the same rows
  are in `timing_battery_low_power.json` and `timing_ac.json`.
- The battery control's exact command line, and any wrapper around it (How it was run); the AC
  control's is recorded.
