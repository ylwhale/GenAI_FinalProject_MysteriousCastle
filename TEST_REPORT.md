# TEST REPORT

Every result below comes from a real run on the development machine (Apple M4, 24 GB,
macOS 26.6.2, Godot 4.7.2, Python 3.13.14, Dafny 4.11.0) of the code in the
final commit. Commands are given so each result can be reproduced. Rates and latencies
of the language model are in EVALUATION.md, not here.

## 1. Summary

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

All of these except E7 were re-run on the final code of this commit and the rebuilt app. E7 ran in the previous phase, before that phase's review fixes, and is reported as measured (EVALUATION.md §6.8). It was not re-run: this phase did not change the dialogue pipeline.

## 2. Python test suite (pytest)

```bash
.venv/bin/python -m pytest -q
```

Result: **622 passed** in 11.1 s (0 failed, 0 skipped).

| File | Tests |
|---|---|
| `test_dafny_differential.py` | 403 (300 random + 100 valid-biased sequences, plus fixed cases) |
| `test_names.py` | 71 |
| `test_workflow.py` | 39 |
| `test_narrator.py` | 35 (several are property tests over random histories) |
| `test_validation.py` | 24 |
| `test_engine.py` | 24 |
| `test_saves.py` | 10 |
| `test_server.py` | 11 |
| `test_retrieval_prompts.py` | 5 |

`pytest.ini` restricts collection to `tests/`; the inherited HW7 tests in `legacy/` belong
to the old Streamlit project and are not part of this suite.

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
```

Result on the final code: `checked 32 scripts, 0 failed`, `client tests: 125 passed, 0 failed`
and `interaction tests: 143 passed, 0 failed` (§3.2). The outputs are in
`docs/runs/final_improvements/headless/`. `--fixed-fps 60` only makes the runs faster, and the
suites pass without it as well. Both test suites print one `ERROR: Error parsing URL: '/narrate'`
line. It is expected: the tests reach the ending screen with no backend running, so the
epilogue request has no address.

`check_scripts.gd` loads every GDScript in the project and in `tests/` on the first frame, so
parse errors and broken references fail the run. It covers the test scripts since a parse
error in the windowed input test went unnoticed (DEVELOPMENT_LOG Phase 9). `test_client.gd` builds the real castle and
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

It runs against the real backend and the shipped model. Final run: **55 passed, 0 failed**,
71.4 s. The log and the screenshots `input_00`–`input_15` are in
`docs/runs/final_improvements/input_test/`. The run before the left-click combat work
(32 checks, `input_00`–`input_07`) is kept in `docs/runs/input_test/`.

| Area | Checked with real input |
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

The screenshots were also inspected by eye. Problems found that no check asserted were
fixed:
* the hover glow tinted the whole character beige; it is now an edge outline;
* the portrait first showed only the top of the helmet;
* in the first run with combat, each hit spark was drawn as a 1 m opaque square in front of
  the Shadow (`input_13`). The sparks now keep the particle scale (5–12 cm) and fade;
  `input_13_attack_hit.jpg` shows the fixed version.

A diagnostic render with the player 1.1 m from Sir Aldric confirmed that the portrait shows
his face, not the player's back.

Two earlier windowed runs of this phase failed for reasons in the test, not the game:
* a parse error in the test script left the game at the naming screen until the time-out;
* a 0.25 m slide was counted as movement from typed keys. The conversation had opened on
  arrival while the walk was still easing to a stop, so the check now waits until the
  player is at rest.

### 3.2 Input router, combat, doors, ceilings and camera (headless)

`godot/tests/test_interaction.gd` (not exported) builds the real castle and drives it the way
§3 does: real input events through `Input.parse_input_event`, so the GUI gets each event
before the world. A stand-in replaces the backend's `fight_shadow` with the engine's numbers
(20 damage, 15 back, 60 HP) and records every swing number it receives. Final run:
**143 passed, 0 failed**. The list of checks is in
`docs/runs/final_improvements/headless/test_interaction_verbose.txt`.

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

With the 11 review fixes reverted (DEVELOPMENT_LOG Phase 9), 19 of these checks fail
(`docs/runs/final_improvements/headless/test_interaction_with_fixes_reverted.txt`).

### 3.3 Visual probe: ceilings, gaps, lighting and frame time (real window, GPU)

```bash
godot --path godot --rendering-driver vulkan --disable-vsync -s tests/visual_probe.gd -- --out=<dir> --label=<name>
```

`godot/tests/visual_probe.gd` (not exported) builds the world without a backend and puts the
camera at 14 fixed poses, four of them looking up. It renders each pose at 1600 × 900 and
records:
* **gap pixels:** the same view drawn again on a pure magenta background with fog off,
  counting magenta pixels, i.e. places where the view leaves the castle;
* **mean brightness** (Rec. 709 luma) and the share of near-black pixels;
* **GPU render time and draw calls,** averaged over 90 frames with V-Sync off.

It was run on the code before this phase (`before`) and on the final code (`final`), on the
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

* **Gaps.** No sky shows through any ceiling. The 688–1 296 pixels left in three courtyard
  views are the windows of the outer north wall, which open to the outside by design
  (`final_courtyard_up_gaps.jpg`, `final_courtyard_door_open_gaps.jpg`).
* **Lighting.** The crypt and the library are brighter, and the near-black share in the crypt
  fell from 42 % to 0.1 % looking up. The gate hall is a little darker at the spawn point (the
  moon light is gone). It is lit by the chandeliers and torches.
* **GPU time.** 5.39–6.33 ms per frame before, 4.85–5.77 ms after; the highest draw-call
  count went from 672 to 803. The ceilings did not slow rendering down on this machine.

Five more poses stop a door half-way through its animation:
* the library door at 25 %, 50 % and fully open, seen from inside and from the courtyard;
* the portcullis half raised;
* the crypt seal half sunk.

Their screenshots (`final_door_*.jpg`) show each leaf attached to its frame. Four of the
poses have 0 gap pixels. The fifth, the library door at 50 % seen from the courtyard, has the
same 688 window pixels as `courtyard_door_open`, which uses the same camera.

### 3.4 Both routes in a real window (from the editor build)

```bash
godot --path godot -- --autoplay --route=peaceful --quit-after --shots=<dir>
godot --path godot -- --autoplay --route=combat --quit-after --shots=<dir>
```

The autoplay (§5) now reaches the Shadow the way a player does:
* the cursor hovers the Shadow;
* a left click opens the Talk/Attack menu;
* a click on Attack makes the approach and lands the first blow.

The combat route then keeps clicking the Shadow until it falls. The peaceful route presses
[E] after the blow and talks the Shadow into peace.

Results on the final code:
* peaceful: `AUTOPLAY_RESULT ending=peaceful_victory failures=0` (90.6 s);
* combat: `AUTOPLAY_RESULT ending=combat_victory failures=0` (93.0 s). The approach started
  6.9 m from the Shadow, and the three blows took it 60 → 40 → 20 → 0 while the player went
  100 → 85 → 70. The recap says "you struck the Shadow three times".

Logs and the combat screenshots are in `docs/runs/final_improvements/autoplay_editor/`. The
exported app was run on both routes as well (§5, §6).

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
* in the crypt, the cursor over the Shadow, a left click, the Talk/Attack menu and Attack,
  then left clicks on the Shadow (combat route) or [E] and a peace offer (peaceful route).

It never calls state-changing endpoints directly. Long walks between distant points
are teleports, but every region change is still validated by the backend. Dialogue is
answered by the real local model; each conversation is retried with a rephrasing up to
three times, and every attempt is logged.

Final run (the rebuilt app, inside the offline sandbox, `tools/offline_test.sh`):
`docs/screenshots/autoplay_log_peaceful.txt`.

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
| Screenshots | 23 (`docs/screenshots/00–17`, plus `00b_naming_screen`, `02a_hover_aldric`, `02b_click_to_walk_aldric`, `15a_hover_shadow`, `15b_talk_or_attack`, `15c_combat_hit`), all from this run |

Each conversation succeeded on the first phrasing, and all four follow-up sentences came
from the model. The dialogue times include the simulated typing and UI waits as well as
model time.

**Combat route** (same final bundle, outside the sandbox):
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

The model text still has flaws that no test asserts against:
* both framings mention violet eyes (the filter gap in EVALUATION.md §6.7);
* the peaceful closing says "The binding remains unbroken";
* in the combat run, Tomas's follow-up repeats the fixed sentence in other words ("that
  brass key fell into the fountain years ago"). The repeat check only catches the same
  sentence.

**Defects found by the final runs of the previous phase** (fixed then, still covered by tests):
* A combat run of that phase showed Tomas's scripted line instead of the
  model's (`docs/runs/autoplay_log_combat_accent_fallback.txt`). The model had written
  "Elise" without the accent, and the entity check did not know that spelling. The name
  check now also accepts the player's name without accents, with a regression test.
* The same run's ending screen showed the crypt's narration under the panel and the fallen
  Shadow's name tag over the title. Both are now hidden on the ending screen, with a client
  check.

The app was rebuilt after those fixes; the runs above are on this phase's final bundle.

**Earlier runs kept as evidence** (`docs/runs/`):
* `autoplay_log_combat.txt`, `combat_15_combat.png`, `combat_17_ending.png`: the previous
  phase's combat run on the exported app, before left-click combat (the attack key only).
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
| Playthrough exit code | **0** (peaceful victory, 0 autoplay failures), 128 s; the model was ready 5.1 s after launch |
| Sockets observed (137 samples with sockets) | only `127.0.0.1` ↔ `127.0.0.1:49220` (the backend's per-launch port) |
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

The final bundle was rebuilt after the last backend and client changes of this phase
(39 s). The signature was re-verified after the offline test and the combat run; neither
writes into the bundle. The exported pack contains no test scripts: `godot/tests/` is
excluded, and the pack was searched for `res://tests/`, `test_interaction`, `visual_probe` and
`input_test` (0 matches each). It does contain the new client scripts (`world_input.gd`,
`door.gd`, `choice_menu.gd`, `cursors.gd`). In an earlier phase, the offline test wrote screenshots *inside* the bundle when it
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
  The defeat ending is covered by the engine, server and differential tests and by the
  client's fatal counter-attack check (§3.2), not by a playthrough.
* Line of sight for attacks and clicks uses the static colliders (walls, door leaves, props),
  not the ceiling layer. A blow cannot pass through a wall or a closed door, but the check
  does not consider beams or arches, which hang above head height.
* The ceiling and camera checks sample fixed rays, poses and spots (§3.2): 3 990 rays, 992
  camera poses, and 31 of 36 standing spots, since 5 lie inside props. Places between the
  samples were checked by eye in the screenshots only.
* The visual probe's GPU times come from one machine and one run per pose, averaged over 90
  frames. They show the ceilings did not make rendering slower on this machine; they are not
  a benchmark.
* In the windowed input test the quest steps before the crypt are posted to `/action`
  (the same validation as in play) rather than played; the full quest with real clicks is
  the autoplay in §3.4 and §5.
* Model-written text still contains factual errors that no test asserts against: NPC lines on
  turns without an action, the follow-up sentence on action turns, and the epilogue's opening
  and closing (EVALUATION.md §5.2, §6.5, §6.6, §8). The fixed outcome sentences and the
  epilogue recap are deterministic and tested.
* NPCs do not always use the player's name: 28/72 named turns overall, 14/24 when asked about
  it (E7). Sir Aldric sometimes says "stranger" and the name in one line. A name the model
  transliterates into another script ("Mira" for "Мира") is not recognised and leads to the
  scripted line. A name written without its accents is recognised.
* The name rules do not detect confusable look-alike text (RESPONSIBLE_AI.md L8).
