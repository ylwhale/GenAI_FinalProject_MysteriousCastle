# TEST REPORT

This report covers v3, "The Curse of Morvane". Every v3 result below comes from a real run on
the development machine (Apple M4, 24 GB, macOS 26.6.2, Godot 4.7.2, Python 3.13.14, Dafny
4.11.0) on 2026-12-07. The code was commit `b88f110` plus five changed files:
* the screenshot fixes in `godot/scripts/autoplay.gd` and `godot/scripts/ui/main_menu.gd`;
* one grep line in `tools/offline_test.sh`;
* the report-only invalid-state correction in `eval/run_eval_v3.py`, with its test in
  `tests/test_eval_datasets.py`.

These five files were then committed together with the logs (`28d0d52`, `4d0170a`). None of
them is in `backend/` or `content/`. The logs are archived in `docs/runs/v3_final/`; its README
gives the run order and the commands. Commands are given here so each result can be
reproduced. Rates and latencies of the language model are in EVALUATION.md, not here.

The v2 results ("The Shadow Beneath", commit `928bb5e`) are kept as history. Each section marks
them "v2" and says where their files are now:
* `docs/runs/v2_final/`: the v2 screenshots, offline report and stdout, moved there from
  `docs/screenshots/` and `docs/` when the v3 runs took over those paths;
* `docs/runs/final_improvements/`, `docs/runs/input_test/` and the `autoplay_log_*` files in
  `docs/runs/`.

## 1. Summary

v3 (logs in `docs/runs/v3_final/logs/` unless another file is named):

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

## 2. Python test suite (pytest)

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
```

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
that the table above names as replaced. Some were adapted to the v3 world, such as the HTTP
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

| Suite | v3 result (`docs/runs/v3_final/logs/`) | Time (`status.txt`) | v2 result (`928bb5e`) |
|---|---|---|---|
| `check_scripts.gd` | `checked 37 scripts, 0 failed` | 0 s | 32 scripts, 0 failed |
| `test_client.gd` | `client tests: 329 passed, 0 failed` | 9 s | 125 passed, 0 failed |
| `test_interaction.gd` | `interaction tests: 241 passed, 0 failed` | 8 s | 143 passed, 0 failed |
| `test_levels.gd` | `level tests: 139 passed, 0 failed` | 6 s | new in v3 |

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

Measurements printed by `test_levels.gd` (one headless run, `godot_test_levels.txt`):

| Measure | Value |
|---|---|
| Full navigation rebake on one thread | 47.2 ms |
| Longest frame while the portcullis opens | 15.0 ms |
| Main-thread part of the game's bake | 13.064 ms |
| Navigation bake | 25.8 ms |
| Title-screen build (Level I) | 10.8 ms |
| Lights | Level I 38, Level II 20, Level III 24; Eastern Staircase 3, Hidden Staircase 4, chapel stair 2; the moon 1, the player 1; 3 of them cast shadows |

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

Final run: the rebuilt app inside the offline sandbox (`tools/offline_test.sh`, one launch of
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
Full report: `docs/offline_test_report.txt`.

| Check | Result (v3) |
|---|---|
| Negative controls in the same sandbox: HTTPS to example.com, raw TCP to 1.1.1.1:443, UDP to 1.1.1.1:53, DNS lookup | all **blocked** |
| Positive control: loopback TCP | works |
| Internet reachable outside the sandbox (so the block is caused by the sandbox) | yes |
| peaceful | exit code **0**, `peaceful_victory`, 236 s; 254 samples with sockets, only `127.0.0.1` ↔ `127.0.0.1:47508` |
| combat | exit code **0**, `combat_victory`, 115 s; 130 samples, only `127.0.0.1` ↔ `127.0.0.1:48621` |
| vigil | exit code **0**, `eternal_guardian`, 123 s; 139 samples, only `127.0.0.1` ↔ `127.0.0.1:48398` |
| Non-loopback endpoints / listeners not on loopback | **0 / 0** on each route |
| A resized window or a screenshot below full size | no such line in the report or the stdout; 114 of 114 screenshots at 1600 × 900 |
| Result | **PASS** |

Each port is the backend's port for that launch.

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

v3: `tools/build_app.sh` exported `build/MysteriousCastle.app` and exited 0. The script:
* freezes the backend with `tools/build_backend.sh` (which smoke-tests `/health`, `/new_game`
  and `/shutdown`), unless it is run with `--skip-backend`;
* exports the Godot project with the macOS release template;
* copies the model into `Contents/Resources/models`;
* signs the bundle ad hoc and verifies the signature.

The log of this build was not archived, so it is not recorded whether the backend was frozen
again in this build.

| Check (`docs/runs/v3_final/logs/status.txt`) | Result |
|---|---|
| Bundle size | 3.0 GB |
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
