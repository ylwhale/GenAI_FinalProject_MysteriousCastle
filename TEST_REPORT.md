# TEST REPORT

Every result below comes from a real run on the development machine (Apple M4, 24 GB,
macOS 26.6.2, Godot 4.7.2, Python 3.13.14, Dafny 4.11.0) of the code in the
final commit. Commands are given so each result can be reproduced. Rates and latencies
of the language model are in EVALUATION.md, not here.

## 1. Summary

| Check | Result |
|---|---|
| Python tests (pytest) | **617 passed**, 0 failed |
| Godot: every script loads / client tests | 23 scripts, 0 failed / **125 passed**, 0 failed |
| Windowed input test (real window, synthesized OS events, real model) | **32 passed**, 0 failed |
| Dafny proofs | **189 verified, 0 errors** |
| Exported app, peaceful route, network denied | **PASS**: peaceful victory, 0 autoplay failures, only loopback sockets; every conversation opened by a real click and a walk |
| Exported app, combat route | combat victory, 0 autoplay failures |
| Real-model conversations with chosen names (E7) | 118 turns: no validator problem in a shown line, no state change from names or injections, all 6 bad names refused (EVALUATION.md §6.8) |
| App bundle | 3.0 GB, `codesign --verify --deep --strict` passes |

All of these except E7 were re-run on the final code of this commit. E7 ran before the review fixes and is reported as measured (EVALUATION.md §6.8).

## 2. Python test suite (pytest)

```bash
.venv/bin/python -m pytest -q
```

Result: **617 passed** in 8.9 s (0 failed, 0 skipped).

| File | Tests |
|---|---|
| `test_dafny_differential.py` | 403 (300 random + 100 valid-biased sequences, plus fixed cases) |
| `test_names.py` | 71 |
| `test_workflow.py` | 39 |
| `test_narrator.py` | 35 (several are property tests over random histories) |
| `test_validation.py` | 24 |
| `test_engine.py` | 23 |
| `test_saves.py` | 10 |
| `test_server.py` | 7 |
| `test_retrieval_prompts.py` | 5 |

`pytest.ini` restricts collection to `tests/`; the inherited HW7 tests in `legacy/` belong
to the old Streamlit project and are not part of this suite.

| File | What it checks |
|---|---|
| `test_engine.py` | Scripted peaceful, combat, failed-negotiation and defeat routes; apology after theft; preconditions; NPC allowlist; duplicate rewards; brazier reset; no actions after an ending; potion cap; rollback on invariant violation; **hypothesis** random action sequences from the start and from mid-game prefixes keep every invariant |
| `test_dafny_differential.py` | Real engine vs. the Dafny model compiled to Python: initial state, both routes, **300 random** and **100 valid-biased** sequences (60–80 steps, any action by any actor). Acceptance, resulting state and the verified `Inv` are compared after every step |
| `test_workflow.py` | Dialogue graph with a scripted fake LLM: polite vs. rude key requests, injection → template with no state change, special tokens never reach the prompt, false claim → retry → fallback, successful retry, hallucinated entity and secret leak rejected, model unavailable and timeout → fallback, low-confidence consequential intent downgraded, **unconfirmed consequential intent downgraded (no ending), confirmed one still applies, non-consequential intents skip the confirmation**, **a line contradicting an applied action is retried then replaced by the scripted line (the action stands), a consistent one is shown, and the check runs only after an action**, **every fixed action sentence passes the output checks in its game state; the model's follow-up is checked on its own (speaker label, own-name prefix, repeat of the fixed sentence, empty, false claim, secret split across both sentences), retried with specific feedback, and the sentence variant rotates**, NPC cannot trigger another NPC's actions, peaceful ending through dialogue, **whole quest without a model**, HW7 turn-graph shape |
| `test_narrator.py` | The epilogue recap for every route (peaceful, strike then peace, combat counts, theft and apology, brazier mistake, defeat, book, potion inside or outside the crypt) and for histories trimmed at the 200-entry limit; **property tests over random histories: the recap claims no event the history lacks, keeps places, order and counts**; framing checks: tables of sentences that must be rejected (retelling, other characters, contradicting the record or the ending) and of true sentences that must pass; fallback reasons (timeout, meta talk, unknown name, too long, model busy); the facts offered to the epilogue prompt per ending |
| `test_validation.py` | Injection pattern families, control-token stripping, length/delimiter limits, normal dialogue not flagged, malformed JSON rejected, unknown entities (incl. possessives and sentence openers), false-claim and leak detection, speaker labels vs. lead-ins ("The Vigil Verse tells us: …", "Listen, …" and "Sun, Moon, Star" are not speaker labels; "Varian:" and "Sir Aldric, Knight:" are), curly quotes and ellipses in the name check |
| `test_names.py` | The player's name: Unicode names accepted and NFC-normalised; empty → default; bad names (too long, control characters, brackets, colons, chat tokens, emoji, reserved character and role names, instruction-like text) fall back with a reason; the name survives save and load, shows in the save list, and saves from before the naming screen still load; a tampered name in a save is rejected, and a hand-edited name with a recomputed checksum is checked again on load; the name reaches the prompts only as delimited data, and a default-name game renders the earlier prompts unchanged; NPCs may not speak as the player; greetings generated with the fixed line as fallback, refusals still scripted; **review fixes**: names with ’ or digits are not unknown entities, "Zoë, listen: …" is not a speaker label, a player called "Rune" does not trip the item and ending checks ("the rune" still does), copied delimiters ("<Мира>") are removed from NPC lines and epilogues |
| `test_retrieval_prompts.py` | All prompts parse with ids; missing placeholder raises; character knowledge scope; progression gate; self-reference and hidden secrets |
| `test_saves.py` | Round trip; slot whitelist (path traversal); tampered checksum; recomputed checksum with an invalid state; corrupted and wrongly typed data; non-finite positions |
| `test_server.py` | Binds 127.0.0.1 only; token required; large/bad bodies rejected; player cannot call NPC actions over HTTP; **full playthrough over HTTP with save/load**; slot traversal blocked; dialogue with an absent NPC rejected |

## 3. Godot client tests (headless)

```bash
godot --headless --path godot -s tests/check_scripts.gd
godot --headless --path godot -s tests/test_client.gd
```

Result: `checked 23 scripts, 0 failed` and `client tests: 124 passed, 0 failed`.

`check_scripts.gd` loads every GDScript in the project on the first frame, so parse
errors and broken references fail the run. `test_client.gd` builds the real castle and
checks:
* four regions and neutral door thresholds;
* door colliders follow the engine state (removed when open, re-blocking when closed);
* fountain key, rune and reliquary visuals follow the flags;
* braziers burn exactly as lit;
* used props are no longer interactable;
* the HUD, session mirror, inventory and journal panels, and UI-open tracking;
* the player save-record shape.

**Controls, selection, dialogue and ending screen** (66 checks, through the real input map:
`Input.action_press` and `Input.parse_input_event`):
* **Name:** the player's name in the HUD, inventory, journal and ending.
* **Movement:**
  * left click no longer attacks;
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

It runs against the real backend and the shipped model. Final run: **32 passed, 0 failed**,
37 s. The log and the screenshots `input_00`–`input_07` are in `docs/runs/input_test/`.

| Area | Checked with real input |
|---|---|
| Naming screen | Esc closes it in one press; Tab keeps the focus inside it; a reserved name ("Narrator") is refused with a message; the box still takes keys after the refusal; typing "Élise" replaces it and Enter starts the game; the name reaches the game state and the HUD |
| Movement | W walks 4.57 m in 1 s; Shift+S runs backwards at 7.60 m/s; the Left arrow strafes; Space jumps and lands |
| Camera | holding the right button captures the mouse, dragging turns the camera (−0.70 rad), releasing frees the cursor; the wheel zooms (4.6 → 3.4) |
| Collision | the closed portcullis blocks the way |
| Selection | the real cursor over Sir Aldric highlights him; a left click starts the walk; on arrival the dialogue opens |
| Dialogue | two typed turns sent with Enter, the thinking indicator shows, the model answers both turns, in 5.7 s and 6.6 s. Asked "Hello, Sir Aldric. Do you remember my name?", the final run's Aldric said "I have heard many names, stranger. But not yours, unless you have earned my attention." without using it; an earlier run's answer did use it: "Yet your name, Élise... it sounds like a whisper from before the Hollow Night." (E7 measures how often: §6.8); the log shows the player's name; Esc closes and returns the controls; walking works again |
| Cancel, doors | pressing A cancels a click-walk; Old Tomas behind the closed portcullis cannot be walked to |

The screenshots were also inspected by eye. Two problems were found that no check asserted,
and both were fixed:
* the hover glow tinted the whole character beige; it is now an edge outline;
* the portrait first showed only the top of the helmet.

A diagnostic render with the player 1.1 m from Sir Aldric confirmed that the portrait shows
his face, not the player's back.

## 4. Formal verification (Dafny)

```bash
tools/verify.sh
```

Result (Dafny 4.11.0): `Dafny program verifier finished with 189 verified, 0 errors`,
then the model was translated to Python (`verification/generated_py/`), 29 s in total.

What the lemmas state is in RESPONSIBLE_AI.md §3. The Python translation used by the
differential tests is regenerated by the same script.

## 5. End-to-end: automated playthrough of the exported app

`godot/scripts/autoplay.gd` plays the game through the same entry points a human
uses:
* the naming screen ("Élise");
* walking into areas;
* a real left click on each character (mouse events at the character's screen position),
  which walks the player there along the navigation mesh and opens the conversation;
* typing into the dialogue box;
* the interact and attack keys. It never calls state-changing endpoints directly. Long walks between distant points
are teleports, but every region change is still validated by the backend. Dialogue is
answered by the real local model; each conversation is retried with a rephrasing up to
three times, and every attempt is logged.

Final run (exported app, inside the offline sandbox, `tools/offline_test.sh`):
`docs/screenshots/autoplay_log_peaceful.txt`.

| Step | Result |
|---|---|
| Model ready | 90.8 s after launch: the bundle had just been rebuilt, so the 2.6 GB model file was not in the OS file cache (the previous runs, before the last rebuild, started in 5 s) |
| Naming screen | "Élise" accepted; the HUD, inventory title, dialogue log and ending show it |
| Sir Aldric (`offer_help`, decision model) | clicked from 5.6 m, walked, conversation opened; `give_iron_key` applied; fixed sentence "By my oath, I give you my iron key." + model follow-up "Élise, your purpose must be true before I yield the key.", 11.8 s |
| Old Tomas (`request_item`) | clicked from 7.8 m, walked through the opened portcullis; `reveal_fountain_hint` applied; fixed sentence + model follow-up, 8.4 s |
| Archivist Elowen (`ask_hint`) | clicked from 4.1 m; `reveal_brazier_order` applied; the Vigil Verse + model follow-up, 13.5 s |
| Braziers Sun → Moon → Star, rune, crypt seal | all accepted |
| One attack on the Shadow, then the Shadow (`offer_peace`), clicked from 7.5 m | `negotiate_shadow` → peaceful victory, 7.9 s |
| Ending | `AUTOPLAY_RESULT ending=peaceful_victory failures=0` at 188.2 s (97 s of play after the model was ready); "The Tale of Élise"; epilogue = recap from the record + model opening and closing |
| Screenshots | 21 (`docs/screenshots/00–17`, plus `00b_naming_screen`, `02a_hover_aldric`, `02b_click_to_walk_aldric`), all from this run |

Each conversation succeeded on the first phrasing, and all four follow-up sentences came
from the model. The dialogue times include the simulated typing and UI waits as well as
model time. The recap retells every choice correctly, including the strike before the
peaceful offer.

The walk to Sir Aldric is logged as `cancelled` at 2.2 m, while the other walks in this run
and both of his walks in the combat runs say `arrived`. A second click or [E] on him while
in range does exactly this by design: it cancels the walk and starts the conversation at
once. The source of that second input is not in the log; the window is in the foreground
during the run. The conversation opened normally.

The model text still has flaws that no test asserts against:
* the framings mention "violet eyes" (the filter gap in EVALUATION.md §6.7);
* the peaceful closing says "a grave where no suffering endures".

**Combat route** (same final bundle, outside the sandbox):
```bash
"build/MysteriousCastle.app/Contents/MacOS/Mysterious Castle" -- --autoplay --route=combat --quit-after --shots=<dir>
```
* The model was ready at 4.7 s.
* The same three conversations were held, each opened by a click and a walk (all
  `arrived`). All three follow-ups came from the model (12.2 s, 8.0 s, 8.7 s).
* The Shadow was then attacked with the attack key until it fell:
  `AUTOPLAY_RESULT ending=combat_victory failures=0` at 87.0 s.
* The recap says "you struck the Shadow three times, and it unravelled into smoke" (60 HP,
  20 per blow) and that the Rune of Dawn stayed unused.
* The model's closing reads "Though Warden Corvin's sacrifice sealed the darkness, his work
  remains unbroken". It no longer has the Shadow guarding after it unravelled, the error
  measured in §6.6.

The log and the combat and ending screenshots are in `docs/runs/`
(`autoplay_log_combat.txt`, `combat_15_combat.png`, `combat_17_ending.png`).

**Defects found by these final runs and fixed before the last build:**
* An earlier combat run on this commit's code showed Tomas's scripted line instead of the
  model's (`docs/runs/autoplay_log_combat_accent_fallback.txt`). The model had written
  "Elise" without the accent, and the entity check did not know that spelling. The name
  check now also accepts the player's name without accents, with a regression test.
* The same run's ending screen showed the crypt's narration under the panel and the fallen
  Shadow's name tag over the title. Both are now hidden on the ending screen, with a client
  check.

The app was rebuilt after each fix, and both routes were run again on the final bundle
(above).

**Earlier runs kept as evidence** (`docs/runs/`):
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
networking except loopback, plays the full game automatically, and samples every socket
of the game and its backend child with `lsof` every 2 s. Full report:
`docs/offline_test_report.txt`.

| Check | Result |
|---|---|
| Negative controls in the same sandbox: HTTPS to example.com, raw TCP to 1.1.1.1:443, UDP to 1.1.1.1:53, DNS lookup | all **blocked** |
| Positive control: loopback TCP | works |
| Internet reachable outside the sandbox (so the block is caused by the sandbox) | yes |
| Playthrough exit code | **0** (peaceful victory, 0 autoplay failures), 205 s including 91 s of cold model loading |
| Sockets observed (217 samples with sockets) | only `127.0.0.1` ↔ `127.0.0.1:48486` (the backend's per-launch port) |
| Non-loopback endpoints / listeners not on loopback | **0 / 0** |
| Result | **PASS** |

Limitation (also in the report): the sandbox profile does not stop a process from
*listening* on all interfaces. The backend binds 127.0.0.1 in code
(`test_binds_loopback_only`), and the socket check asserts that every listener seen was
loopback.

## 7. Exported app launches outside the editor

`tools/build_app.sh` exported `build/MysteriousCastle.app` (3.0 GB) with the Godot 4.7.2
universal release template. It embeds the frozen backend and the model and is ad-hoc
signed; `codesign --verify --deep --strict` passes. The app was started with `open`
(no editor), and the offline test in §6 runs this same bundle. `tools/build_backend.sh`
smoke-tests the frozen backend (`/health`, `/new_game`, `/shutdown`) before it is embedded.

The final bundle was rebuilt after the last backend and client changes. The signature was
re-verified after the offline test and the combat run; neither writes into the bundle. The
exported pack contains no test scripts: `godot/tests/` is excluded, and the pack was
searched for `tests/`. While this
commit was being prepared, the offline test wrote screenshots *inside* the bundle when it
was given a relative path, because the app resolves relative paths against its own working
directory. `tools/offline_test.sh` now makes the path absolute.

## 8. Acceptance matrix (SPEC.md §6)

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

**Final improvements** (the last request; SPEC.md G2, G10, G17, G18, A9, S8):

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

## 9. Not tested / limitations

* Only one machine (M4, macOS 26.6). Other Apple Silicon Macs and macOS versions have not
  been tried. Intel Macs are not supported.
* No human play-testing study. Playability evidence is the automated playthrough plus the
  author's manual runs during development.
* Model output quality is measured statistically (EVALUATION.md) rather than asserted by
  unit tests, because it is stochastic.
* The windowed input test synthesizes OS-level events in the real window. It does not move
  the physical mouse or press physical keys, and no person played the final build for this
  report.
* Click-to-walk paths come from a navigation mesh baked from the static colliders. Moving
  NPCs are not part of it, and a path from on top of a prop is planned from the floor beside
  it (§3).
* The combat route was run with the final exported app (§5), but outside the sandbox.
  The defeat ending is covered by the engine, server and differential tests, not by a
  client playthrough.
* Model-written text still contains factual errors that no test asserts against: NPC lines on
  turns without an action, the follow-up sentence on action turns, and the epilogue's opening
  and closing (EVALUATION.md §5.2, §6.5, §6.6, §8). The fixed outcome sentences and the
  epilogue recap are deterministic and tested.
* NPCs do not always use the player's name: 28/72 named turns overall, 14/24 when asked about
  it (E7). Sir Aldric sometimes says "stranger" and the name in one line. A name the model
  transliterates into another script ("Mira" for "Мира") is not recognised and leads to the
  scripted line. A name written without its accents is recognised.
* The name rules do not detect confusable look-alike text (RESPONSIBLE_AI.md L8).
