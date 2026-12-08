# DEVELOPMENT LOG

A chronological record of what was built, the decisions taken, the problems hit
and how they were resolved. Each phase ends in a git commit (`git log` shows the
exact contents). All work was done on one Apple M4 (24 GB, macOS 26.6) with
Godot 4.7.2, Python 3.13, llama-cpp-python 0.3.35 (Metal) and Dafny 4.11.
The project was implemented with an AI coding assistant; see PROMPT_LOG.md Part 2.

## Starting point (inherited)

| Inherited artefact | State when the project started | Where it is now |
|---|---|---|
| HW6/HW7 "Mysterious Castle" (Python, Streamlit, LangGraph, OpenAI/OpenRouter narration, SemIf CLI) | 33 tests reported passing in HW7. Three locations, two NPCs, three items, three endings. | `legacy/hw7_mysterious_castle/` (unchanged, reference only; not used at runtime) |
| Godot v0.1 starter (third-person demo, `local_ai.gd` llama-server client) | **Never executed** before this project. It was committed unmodified as the baseline (`a753ce2`). | `legacy/godot_starter_v0.1/`, starter docs in `docs/starter_v0.1/` |

What was carried forward is listed in SPEC.md §1.1. In short: the story premise,
items, combat numbers, endings, the peaceful-victory rule, the LangGraph
validate→apply→narrate shape, SemIf option scoring, and the starter's
"state is authoritative / player text is untrusted" prompt contract.

## Phase 1–2: Spec, architecture, content, authoritative engine (commit `ea1c4fb`)

* Wrote SPEC.md (requirement IDs G/A/S/T) and ARCHITECTURE.md before coding.
* `content/world.json`: 4 locations, 3 doors, 4 items, 4 NPCs (persona, style, goals,
  allowed intents), 3 books, the brazier solution, 14 intent descriptions, and an entity
  registry.
* `content/knowledge/*.md`: 22 documents with `known_by`, `requires` and `secret_patterns`
  front matter.
* `backend/engine/`: `GameState`, `Engine.apply/check`, with `_pre_*`/`_do_*` per action, a
  25-check `check_invariants`, `check_transition` and rollback; saves with checksum and
  re-validation.
* Tests: scripted routes, preconditions, the NPC allowlist, duplicate rewards, brazier reset,
  no actions after an ending, and hypothesis random sequences (also from mid-game prefixes).

**Decision: the Python engine is authoritative, and Godot is a renderer.** This lets the
HW7 rules, the AI pipeline, the tests and the experiments share one implementation, and
the AI's proposals are validated against the same state under one lock
(ARCHITECTURE.md §2).

## Phase 3–5: AI layer and server (commit `01bc707`)

* `llm.py`: one in-process `Llama` (Metal) with background loading, a lock with bounded
  wait, deadline-based stopping criteria, a grammar cache, and logit readout.
* `decision.py`: SemIf direct scoring re-implemented in-process. **Decision:** not
  the HW7 `semif-score` subprocess, which reloaded the model for every decision. The
  same loaded model now serves scoring and generation, and the GGUF tokenizer is used
  (no Hugging Face download, so it works offline). It keeps the SemIf boundary check
  (appending the answer letter must not re-tokenise the prompt).
* `classify.py`: router with deterministic rules, then SemIf over the NPC's allowed
  intents, then keyword fallback. Consequential intents need p ≥ 0.5 or are downgraded. After
  E4, they also need a SemIf yes/no confirmation (see Phase 6).
* `retrieval.py`: BM25 with **gating before ranking**. **Decision:** BM25, not
  embeddings. It needs no second model, is deterministic and explainable, and the corpus
  is small. E2 measures retrieval hit@3 = 27/28 on the evaluation questions.
* `validation.py`: input guard, schema, unknown-entity, secret-leak, false-claim,
  speaker and length checks.
* `policy.py`: deterministic NPC policies. Sir Aldric's key additionally needs a SemIf
  respect judgement.
* `workflow.py`: the LangGraph dialogue graph (12 nodes, retry and fallback edges) and
  the HW7 turn graph.
* `narrator.py`: area intros and epilogues grounded in history, with fallbacks.
* `server.py`: loopback HTTP, per-launch token, body limits, parent-PID watchdog, saves API.
* Prompts: `content/prompts/*.md` (see PROMPT_LOG.md).
* Tests used a scripted fake LLM (`tests/fakes.py`), so every node and failure path is
  deterministic. 80 tests passed at this commit. A live smoke run with the real model
  reached the peaceful ending at 4.4–6.4 s per dialogue turn.

## Phase 4/7: Godot client, playthrough, verification, packaging (commit `d5baf3a`)

* **Level built in code** (`castle_builder.gd`) from ~55 modular KayKit CC0 pieces on a 4 m
  grid, with explicit box colliders. Four areas sit around the courtyard, and doors are
  physical blockers whose collision is switched off when the engine reports them open.
* Player controller (spring-arm camera, sprint, jump, attack), animated KayKit characters,
  NPCs with name plates, interactables with prompts.
* UI: main menu, HUD, dialogue panel (free text, history, thinking indicator, AI/fallback
  tag), inventory, journal, books, save/load slots, settings, pause, ending screen, F3 AI
  debug overlay.
* `autoplay.gd`: an automated playthrough that drives the *real* input paths (walk to,
  interact, type into the dialogue box, attack) and captures screenshots. It exits 0 only
  if the expected ending is reached with no failures.
* `verification/GameRules.dfy`: Dafny model of the engine. 189 proof obligations verified.
  It is translated to Python and **differentially tested** against the real engine
  (403 tests).
* `tools/build_backend.sh` (PyInstaller onedir), `tools/build_app.sh` (export, embed backend
  and model, ad-hoc sign), `tools/verify.sh`.

## Phase 7: Export, offline test, screenshots (commit `01a1464`)

* Exported `build/MysteriousCastle.app` (3.0 GB, 2.8 GiB of which is the model). It launches
  with `open`, outside the editor.
* `tools/offline_test.sh`: runs the app under `sandbox-exec` with all non-loopback network
  denied. It includes negative controls (curl, raw TCP, UDP and DNS must fail; loopback must
  work), the full autoplay, and `lsof` sampling of the game and backend. **PASS**: peaceful
  victory in 116 s, 0 non-loopback endpoints.
* Final screenshots `docs/screenshots/00–17` were taken by that sandboxed run of the exported app.

## Phase 6: Evaluation (this commit)

* `eval/data/`: 161 intent utterances (normal, ambiguous with alternative labels, invalid,
  adversarial, plus 12 adversarial phrasings written to avoid the guard patterns), 35 lore
  questions (28 facts with keyword groups and gold documents, 7 secret probes), and 45
  action-forcing cases with the legitimate action set.
* `eval/run_eval.py`: E1–E5 with raw per-item records and Wilson 95 % intervals.
  An eval-only `force_intent` switch was added to the classify node so generation
  experiments are not confounded by classification. The game never sets it.
* **A bug found by the evaluation, and fixed.** In E4 the game's own pipeline ended the game
  on "Heal me fully, spirit.": SemIf picked `offer_peace` above the 0.5 threshold, and the
  engine (correctly by its rules) granted a peaceful victory. The fix is a second SemIf
  yes/no decision (`intent_confirm.v1`) that a consequential intent must pass. Before
  writing it, 18 new consequential/near-miss utterances were written as a held-out check
  (`eval/data/heldout_consequential.jsonl`). The before/after numbers are reported next to
  the original results, not in place of them (EVALUATION.md §6.2).
* **A second issue found in the playthroughs.** Sir Aldric's line refused or doubted the key
  in the turn the engine gave it, in both full runs. An outcome-consistency check
  (`outcome_consistency.v1`) was added to `validate_output`. A hand-labelled experiment
  (E4c) showed it is weak: it caught 1 of 5 contradictions. It was kept (no false
  rejections, +0.9 s only on action turns) and is reported as weak. A deterministic outcome
  sentence would be the stronger fix (not done).
* Results and analysis: EVALUATION.md.

## Phase 6b: Deterministic outcome sentence and grounded epilogue (this commit)

E4c showed the outcome-consistency check to be weak, and the final playthroughs' epilogues
still invented events. Both texts were changed so that the facts no longer come from the model:
* **Action turns.** When the engine applied an NPC action, the line now starts with a fixed
  sentence that states the outcome (`content/action_lines.json`, 3 variants per outcome; a test
  checks every variant against the output checks in its game state). The model adds one sentence
  from a short prompt without persona or goals (`npc_action_followup.v1`). That follow-up is
  validated on its own; the whole line keeps the length and consistency checks.
* **Epilogue.** `narrator.recap` retells the player's choices deterministically from the game
  state. The model writes only an opening and a closing sentence (`narrator_epilogue.v2`), which
  are rejected if they retell the record, name another character, contradict the record or
  contradict the ending. The v1 free-form epilogue is kept as `epilogue_mode="free"` for the
  comparison.
* **Three review rounds** (workflow agents, each finding re-checked by an independent skeptic
  before it was accepted) found 17, then 25, then 12 real problems in the first versions. They
  are listed in the table below; each has a regression test. The framing checks are still
  regular expressions: the rounds made them tighter in both directions, and the blind annotation
  in EVALUATION.md §6.6 measures what still gets through.
* Earlier experiments now pin off the safeguards added after they ran, so a re-run measures the
  reported configuration (`PRE_CONSISTENCY`, `PRE_ACTION_SENTENCE` in `eval/run_eval.py`).

## Phase 8: Final improvements: controls, player name, clickable NPCs, epilogue v3

The last request asked for conventional 3D-RPG controls, a chosen player name, clickable
NPCs with a fuller dialogue panel, and fixing the epilogue's remaining lore error, measured
on new test histories. Existing experiments were not changed; new results are reported
separately (EVALUATION.md §6.7–6.8).

* **Epilogue v3 (commit `0e04653`).** The prompt now states how things stand at the end, and
  retrieved facts with "still", "remains", "to this day" or "now" are dropped for peaceful and
  combat endings. A check
  rejects closings that keep the Shadow guarding after it was freed or destroyed. Six new
  histories were committed before v3 ran on them (`0004c86`). Three blind AI annotators then
  labelled v2 and v3 (§6.7): event errors 17/24 → 1/24.
* **Player name (backend in `0e04653`, client in this commit).** The name is validated in
  `engine/names.py` plus the injection guard, stored in `GameState` and saves (old saves still
  load), and offered to the model only through new prompt versions. A default-name game still
  renders the evaluated prompts byte for byte. The client has a naming screen and shows the
  name in the HUD, inventory, journal, conversation log, save slots and ending.
* **Movement and camera (`player.gd`).** The existing controller was kept: camera-relative
  movement, run, jump, smooth turning, spring-arm camera. It was extended rather than
  rewritten. The cursor is now visible during play: holding the right mouse button captures
  it to turn the camera, and releasing puts it back where it was. The wheel zooms. Left click
  no longer attacks (F only), because it now selects characters.
* **Clickable NPCs (`game.gd`, `npc.gd`).** A camera ray selects a character, so walls and
  closed doors occlude. Hovering gives a rim glow, a larger name tag and a hand cursor.
  * A click on a character in reach (same radius and line-of-sight rule as [E]) opens the
    conversation.
  * Otherwise the player walks along a path on a `NavigationMesh` baked at runtime from the
    static colliders, including the closed doors' blockers, and the conversation opens on
    arrival. The mesh is rebaked whenever the mirrored state opens or closes a door.
  * A click whose path would end out of reach (behind a locked door) is refused with a
    message. Any movement key, jump, panel or death cancels the walk.
  * [E] now also needs line of sight to a character.
* **Dialogue panel (`dialogue_ui.gd`).** The panel shows a live portrait (a second camera in a
  `SubViewport` sharing the world, framing the speaker's face; it renders only while the panel
  is open), the speaker's name, a log with the player's name, Send and Close buttons, editable
  suggestions and the thinking indicator. Esc is handled before the GUI, so it also closes
  the panel when the text box has focus.
* **Greetings are generated.** Greeting and farewell turns go to the model with their fixed
  lines as fallback; manipulation and off-topic refusals stay scripted. The windowed input
  test showed why: a named player who asked "do you remember my name?" was told "Halt,
  stranger". `scripted_social=True` restores the old routing, and `run_eval.py` pins it for
  E1–E6.
* **Tests.**
  * New pytest tests for names, saves and greetings.
  * 52 new headless Godot checks: movement physics through the input map, wall and door
    collision with jumps, picking and occlusion, the navigation path before and after a door
    opens, cancel by key, the dialogue panel, and the name.
  * A windowed input test (`godot/tests/input_test.gd`) drives the real window with
    synthesized key, mouse and text events against the real backend and model.
  * E7 runs real-model conversations with chosen, adversarial and default names.
* **Code review of this phase.** Four reviewers (navigation, UI, security, backend) each had an
  independent verifier that tried to reproduce every finding.
  * Of 28 findings, 19 were confirmed: 17 distinct, because two were found twice. Sixteen were
    fixed with regression tests; they are the review rows in the table below.
  * One was documented instead of fixed: epilogue v3's present-tense filter is a keyword filter
    and lets other present-tense facts through. Changing it would tune it on the held-out E6b
    histories (EVALUATION.md §6.7).
  * Rejected findings:
    * homoglyph and fullwidth forms of reserved names, and blank-looking Hangul-filler names
      (cosmetic, visible only to the player who typed them; listed under limitations);
    * two claims about the E6b analysis (the reported 15/24 holds under its definition);
    * over-rejection by `SHADOW_PERSISTS` (an accepted trade-off that falls back to correct
      scripted text);
    * a stale name after a failed load (a new game takes the last name typed);
    * the focus-out case for the camera drag. It was not reproducible on macOS; a small
      guard was added anyway.
  * The regression tests were checked against the code with the fixes reverted: the pause and
    table-top checks fail there and pass with the fixes.

## Phase 9: Roofs, the door builder, left-click combat and input priorities

The last request came with four screenshots: the gate hall open to the sky, the closed library
door beside its opening, the open library door standing away from the wall, and the crypt
under a flat dark slab. It asked for roofed halls, one door builder that fixes all doors,
left-click combat, and one input router with fixed priorities, all with windowed evidence.
Existing experiments, the AI pipeline and the proofs were not changed. The results of this
phase are in TEST_REPORT.md and in `docs/runs/final_improvements/`. In TEST_REPORT.md, §3.2,
§3.3 and §3.4 now open with v3; the v2 results are below, under "v2 (commit `928bb5e`)". The
v2 end-to-end runs are in §5.1.

**Root causes of the reported bugs.**
* *Sky above the gate hall and the courtyard.* These two areas were built as open yards with
  no ceiling. The library had a flat wooden box under its roof line, and the crypt a flat dark
  box at 4.25 m (one storey of walls), drawn in a near-black colour (0.08, 0.07, 0.10). Two
  `wall_broken` pieces had open holes: one in the wall between the courtyard and the crypt,
  one in the crypt's outer south wall. The visual probe counted
  583 572 sky pixels looking up in the gate hall and 794 148 in the courtyard (1600 × 900).
* *The closed library door beside its opening, and the open door away from the wall.* Both
  have one cause. Inside `wall_doorway.glb` the door mesh sits at x = −0.82, with its origin
  0.18 m in from its hinge edge (measured from the mesh). The old builder moved the mesh under a
  hinge node at (−1, 0, 0) with position (1, 0, 0). That discarded the −0.82 offset, so the
  closed door was drawn 0.82 m to the right, and it swung on a 0.82 m radius instead of about
  its edge. Measured at the same time: hung where the piece draws it (centred in the 1 m deep
  reveal), the leaf could not open at all. At 90° its arched top near the hinge would cut up
  to 0.6 m into the arch, and its iron straps 0.1 m into the jamb.
* *Clicks.* A left click only ever selected a character to talk to. F attacked the Shadow
  from up to 4.5 m with no line-of-sight check, and the request went out at once,
  unnumbered.

**Changes.**
* **Ceilings and roofs (`castle_builder.gd` `_roofs`).**
  * Every hall gets a tiled ceiling 8 m up, flush with the two-storey walls: KayKit floor
    tiles turned over in one MultiMesh, with a backing slab and a collider.
  * Halls are divided by pillar stacks (decorated base, plain shaft) and arcades of
    segmental arches, filled up to the ceiling, with end caps.
  * Wooden beams on stone corbels; the library ceiling is wood.
  * The crypt's walls were raised to two storeys and it got four pillars, with arcades at
    6.4 m.
  * The two broken walls became cracked walls. The two free-standing courtyard columns at
    (±8, −6) gave way to pillar stacks of the new arcades.
  * Lighting: candle chandeliers with flickering omni lights replace the moon. Under the
    roof the moon lit nothing, and it cost a shadow pass.
  * Ceilings, beams and arches sit on physics layer 3. The player and the spring-arm camera
    collide with them; mouse picking and the navigation bake ignore them.
  * New pieces sample a palette texel of the KayKit atlas with the pieces' own materials,
    so they match in colour.
* **The door builder (`door.gd`, `CastleBuilder.doorway`).**
  * All three doorways (portcullis, library door, crypt seal) come from one builder: frame,
    walls above, jamb, lintel and arch-corner colliders, and a leaf whose meshes and
    collider hang under one moving pivot.
  * A hinged leaf keeps its measured size and edge and is hung on the face of the wall it
    opens towards, hinged at the jamb. It covers the opening exactly when closed (x −1.000
    to 1.000, y 0 to 2.75), and no vertex enters the wall at any angle (tests).
  * Doors animate in the physics step. The leaf collider is not `sync_to_physics`: that mode
    follows only the body's own transform, and a raised portcullis kept blocking.
  * `settled` triggers the navigation rebake; clicks wait while a door moves.
* **Left-click combat (`game.gd`, `server.py`).**
  * Range 2.4 m (horizontal), 0.9 s cooldown, three attack animations.
  * The blow is resolved 0.4 s into the swing, where the blade lands. It is re-checked
    then: still in reach, same room, line of sight, nothing opened in between.
  * Out of reach, the player walks into reach and swings on arrival. A movement key
    cancels.
  * Each swing is numbered; the backend refuses a number at or below the last one it
    applied (reset by a new game and by loading), so one swing deals damage at most once.
  * The backend's answer drives a damage number, a spark, the hit or defeat animation, the
    health bars, and the Shadow's counter-attack with the player's hit reaction.
* **Input router (`world_input.gd`, `choice_menu.gd`, `cursors.gd`).**
  * Left clicks are handled in one place, after the GUI: ignored while any panel is open,
    for two frames after one closes, and while the camera is being turned.
  * Otherwise the first collider under the cursor decides: friendly character → talk;
    hostile → attack; the Shadow before any fight → a Talk/Attack menu (Talk has the focus,
    Esc or a click outside cancels); object → use.
  * Opening a conversation or a panel cancels walks, queued clicks and swings that have not
    landed.
  * Hover shows a coloured glow and a cursor drawn for each action (speech bubble, sword,
    choice, hand).
  * [E] always talks, so peace stays possible after blows. The engine already allowed
    `negotiate_shadow` while the Shadow is alive; a new engine test pins this.

**Problems found while testing.**
* The first visual probe showed the locked crypt through the broken wall from the
  courtyard. It also showed flicker at the outer gate, whose pieces sat 1 cm in front of a
  wall line that ran through them. Both were fixed.
* *The windowed input test never ran in its first attempt.* A parse error in the test script
  (a type could not be inferred through an untyped variable) left the game at the naming
  screen until the timeout. `check_scripts.gd` only loaded `scripts/`; it now loads
  `tests/` too.
* *The player moved 0.25 m in the second windowed run.* The keys typed into the chat did not
  move the player. The conversation had opened on arrival while the player was still
  walking, and the walk eases to a stop after the controls lock. The check now waits until
  the player is at rest.
* *Sparks drawn as opaque squares.* The windowed screenshots showed each hit spark as a 1 m
  opaque square in front of the Shadow. A particle billboard ignores the particle's scale
  unless `billboard_keep_scale` is set. The sparks are now 5–12 cm, additive and fading.

**Code review.** Four reviewers covered input, combat, doors and the world/camera/performance
area. Each reviewer's findings went to an independent verifier that tried to refute them,
with headless probes. Of 14 findings, 12 were confirmed. Two reviewers found the same
navigation problem, so 11 distinct issues were fixed, each with a regression test:
* An Attack chosen from the courtyard through the open seal was refused ("no open way")
  and still turned the Shadow hostile. Approaches now cross rooms like walks to talk, and
  the fight only begins when an attack really starts.
* F was ignored while the right button turned the camera. F during an attack approach
  started an air swing whose cooldown then cancelled the swing on arrival.
* A click queued while the navigation mesh was rebuilt survived manual movement and later
  started a walk on its own.
* A fatal counter-attack stood the dead player up again (the hit reaction replaced the
  death pose).
* A late reply that ended the game left the Talk/Attack menu open, with the focus.
* The same state arriving again while a door moved restarted its animation: the door
  stalled and settled late.
* The mid-animation collider test could not fail for the hinged door: the body's origin
  is on the hinge axis. It now compares whole transforms and queries points that only the
  moving leaf covers.
* A navigation mesh assigned within two physics steps of the previous one was dropped by
  the navigation server. This happened after start-up and could happen after loading a
  save. Bakes are now spaced, each mesh is pushed again 4 steps later, and paths are
  trusted only after that.
* The title screen's camera path ran through a new gate-hall pillar and arch.
* A 0.2 m slit beside every arcade pillar: the KayKit shaft is ±0.55, not ±0.75, between
  base and capital.

The two rejected findings:
* Huge or NaN swing numbers. Only a misbehaving local client could send them. The server
  now refuses them anyway (`bad_swing`).
* The closed-seal combat checks were called vacuous. They were not, but they were
  strengthened with the open-seal case.

With all 11 fixes reverted, 19 of the new checks fail; with the fixes, all pass.

**Results on the final code and the rebuilt app** (details in TEST_REPORT.md):
* **Test suites:** pytest 622 passed; 32 scripts load; client 125/0; interaction 143/0;
  Dafny 189 verified.
* **Windowed input test:** 55/0 with the real model.
* **Visual probe:** no sky through any ceiling (gate hall looking up: 583 572 gap pixels → 0),
  GPU 4.85–5.77 ms per frame against 5.39–6.33 ms before.
* **Both routes:** both endings in a real window from the editor and in the rebuilt app. The
  offline sandbox run passed with only loopback sockets.

## Phase 10: the three-level expansion (v3)

Phases 1–9 describe the v2 game ("The Shadow Beneath": four areas, one quest chain). Its last
commit is `928bb5e`. The request for v3 was to grow it into "The Curse of Morvane":
* three storeys in one continuous scene: Level I, the ground floor, "The Silent Kingdom";
  Level II, the upper floor, "The Forgotten Truth"; Level III, underground, "The Heart of
  Darkness";
* the characters of SPEC.md C1: Sir Aldric, Archivist Elowen, Old Tomas, Lady Isolde (heard
  only through her portrait, her journal and the memory), the Hollow Knight, and Corvin, the
  Shadow;
* three seals and three endings: A "The Dawn of Redemption", B "Victory at a Cost" and
  C "The Eternal Guardian", plus defeat.

The v2 results were to stay as recorded. The expansion took nine commits, `85655db` to
`b88f110`. The work was split among workflow agents with separate file scopes (engine and
server, AI layer, Dafny model, levels, client), all built against one rule contract, and the
lead combined the parts. Integration and the evaluation design came next, then a review with
independent verifiers, the fixes with checkers, and a polish pass from the real-model runs.
Two commits followed: the evaluation run (`28d0d52`, 10.10) and the final build and
verification (`4d0170a`, 10.11). The code commits' messages list the test results at that
commit; the final counts are in 10.11.

The request's seven phases and the commits that carried them (`git log --oneline
928bb5e..HEAD`). Phases 2–5 have no commits of their own; see "Deviations" (v3).

| Request phase | Commits |
|---|---|
| 1. Repository Audit and Planning | `85655db` (10.1) |
| 2. Three-Level Castle Construction | `b906288` (10.3), with the client |
| 3. Story and Quest Implementation | `15cc76c` (10.2: rules, quests, evidence, unlocks); the client side in `b906288` (10.3) |
| 4. NPC and AI Expansion | `15cc76c` (10.2); fixes in `a252bca` (10.5: `CONFIRM_DESCRIPTIONS` for the verdict confirmation), `be56988` (10.7) and `b88f110` (10.9) |
| 5. Bosses and Endings | `15cc76c` (10.2: the engine) and `b906288` (10.3: the client) |
| 6. Verification and Testing | Dafny and pytest in `15cc76c` (10.2); `934c4c7` (10.4, the v2 results archived), `a252bca` (10.5), `4f8ab6b` (10.6), `be56988` (10.7), `85c56a3` (10.8), `28d0d52` (10.10) |
| 7. Final Packaging | `b88f110` (10.9, polish), `4d0170a` (10.11: app build, offline test, final suites) and the documentation update after it |

### 10.1 Plan (commit `85655db`)

* **Done.**
  * SPEC.md v3. G1–G22 stay as the v2 base game, each marked where a newer requirement
    replaces or extends it. New groups: M (castle), Q (quests), C (characters), B (bosses and
    seals), E (endings) and U (interface), plus A10–A15, S9–S13, T7–T8 and acceptance
    criteria 16–29.
  * STORY.md (background, characters, progression per level, endings) and LEVEL_DESIGN.md
    (storeys and heights, plan, rooms, objects, quests per floor, visual design).
  * `docs/expansion_rules.md`, the rule contract: locations, doors and their opening sides,
    items and their sources (one each, two for the healing potion), documents, state additions,
    world and NPC actions, endings, invariants, quest stages, saves and the server. The engine, the Dafny model, the dialogue
    policy and the client were all built against it.
* **Verified.** Documents only: no code changed, and `928bb5e` stayed the test baseline. Later
  tests check the code against the contract (`tests/test_expansion_rules.py`,
  `godot/tests/test_levels.gd`).
* **Bugs found.** None at this step. One design gap showed up later: the memory of the Hollow
  Night named the captain, but the engine accepts his name only from the Roll of the Guard
  (fixed in 10.7).

### 10.2 Backend: rules, saves, Dafny model and AI (commit `15cc76c`)

* **Engine.**
  * `content/world.json` version 3: 18 locations on three levels (six, seven and five); 7 doors
    with their opening sides (`open_from`), keys (`requires_items`) and conditions; 7 items,
    three of them the evidence fragments (Isolde's Journal, the Memory Crystal, the Royal
    Decree); the Hollow Knight (60 HP); the stone guardians (40 HP, one combat target); three
    seals and the Heart of Dawn.
  * New invariants: reachability per location and per visited flag, each item only from its
    source (the potion from the chest or the shelf), the fragments never leave the inventory,
    foes never heal, at most one verdict on Sir Aldric, the seal and ending conditions. New transition checks.
  * Three quest chains (`sealed_staircase`, `fragments_of_truth`, `eternal_curse`) and an
    extended `view()` (level, enemies, seals, verdict, evidence, quests).
* **Saves and server.**
  * Save format 3. A v2 save is migrated: every new flag false, the knight and the guardians at
    full HP, `crypt_open` → `stair_open`, a player in the old crypt moved to the Eastern
    Staircase. `list_saves` reports each slot's version and whether it can be loaded.
  * One swing counter for `fight_shadow`, `fight_hollow_knight` and `fight_guardians`, and the
    new action arguments (`vial`, `seal`, `answer`). The `book` argument of `read_book` (already
    in v2) now also names the documents outside the library and the two fragments that can be
    read.
  * `POST /confirm` for a verdict on Sir Aldric proposed in conversation: the verdict turn
    changes nothing until the player answers.
* **Dafny.** The model covers v3: the invariant in seven opaque groups, one preservation lemma
  per action, NPC authority, and proofs that concrete peaceful, combat and vigil runs from a
  new game win. The differential tests now also compare the engine's and the model's
  preconditions for every authorized step at every route and walk state.
  `tools/gen_dafny_routes.py` regenerates the route segments from `tests/conftest.py`.
* **AI.**
  * The intent options depend on the character's phase, at most 16 (the SemIf letters A–P).
    New intents: asking about and presenting evidence, accusation, the three verdicts,
    reminding the knight of his name, acknowledging Corvin's sacrifice. Verdicts are
    consequential and wait for the player's confirmation (`confirm_verdicts`).
  * Retrieval also gates on items held and on alternatives (`requires_items`, `requires_any`,
    `forbids`). 62 knowledge documents at this commit (22 in v2). The review fixes of
    `be56988` (10.7) added 7 more: Sir Aldric awaiting his verdict and one document per verdict
    (AI-6), `shadow_council` and `shadow_peace` (AI-4), and `guard_captain_public` (AI-9).
    `content/knowledge/` now has 69.
  * Four new prompt versions: `npc_dialogue.v4`, `npc_action_followup.v3`,
    `narrator_area_intro.v3`, `narrator_epilogue.v4`. `prompt_set="v2"` selects the prompts the
    v2 evaluations measured.
  * A `false_claim` output check (S11): granting a fragment, opening a door, lighting a seal or
    ending the game in text. The epilogue's recap and framing cover all four endings.

**The endings changed** (SPEC.md §2.6 points here):

| Ending | v2 condition | v3 condition |
|---|---|---|
| `peaceful_victory` (A, "The Dawn of Redemption") | Sir Aldric's trust and the rune offered | the offer of peace with all three seals lit and the Rune of Dawn held; the rune is spent |
| `combat_victory` (B, "Victory at a Cost") | the Shadow's HP at 0 | the Shadow's HP at 0, then `destroy_heart` in the Heart of Dawn chamber; the Shadow's fall alone ends nothing |
| `eternal_guardian` (C, "The Eternal Guardian") | (new) | `take_up_vigil` at the Heart with the Seals of Truth and Courage lit, Corvin understood and the Shadow alive |
| `defeat` | health at 0 | unchanged |

* **Verified.** The whole pytest suite, including no-model plays of all three routes through
  dialogue (`tests/fakes.py` `walk_route`, verdicts through the confirmation), and
  `tools/verify.sh` (Dafny, 0 errors). A test measures the new prompts with the GGUF tokenizer
  against `n_ctx` 4096.
* **Bugs found.**
  * While the parts were built separately, each part's tests broke on the others' v2
    assumptions (the crypt seal, `crypt_open`, a v2 route prefix that stood in the crypt), and
    `POST /dialogue` with the Hollow Knight gave HTTP 500 until he had fallback lines. All of
    it was resolved when the parts were combined, before the commit.
  * Moving only the location `crypt` → `east_stair` made every v2 save that had visited the
    crypt fail the v3 invariants (a visited crypt needs `hidden_open` and `prison_open`). The
    visit flag now moves with the player.
  * `open_chest` while holding the shelf's potion was refused only by the rollback (reason
    `invariant_violation`). The Dafny model had the precondition; the engine now refuses with
    `not_needed`.
  * Messages read "You must be in the Corvin's Prison." The article is now dropped before a
    possessive name.
  * A secret pattern that also appears in a document the character may see (the same secret,
    gated differently) was reported as a leak. Such a pattern is no longer a secret for that
    character.
  * A first, partial v3 Dafny model (without the safety, ending or route lemmas) did not finish
    verifying in ten minutes. Its datatypes, tables, invariant and `Pre`/`Do` were kept. The
    proof part was rewritten: the invariant groups and the route-step predicate (`Accepts`) are
    opaque, so neither is expanded again at every use and every route step, and the routes are
    proved in segments of at most seven steps joined by `RunConcat`.

### 10.3 Client: three storeys, rooms, bosses, seals and endings (commit `b906288`)

* **Levels.**
  * The builder makes 18 regions on three storeys (floors at y 0, 9 and −9). It is split into
    `castle_builder.gd` (Level I and the shared helpers), `level_two.gd`, `level_three.gd`,
    `castle_stairs.gd` and `level_atmosphere.gd`. The courtyard's centre is open to the moonlit
    sky, with cloister walks below and the Level II galleries above.
  * Three stairs in seven flights, each one convex ramp collider of at most 29.4°. All seven
    doors come from `doorway()`, with new trapdoor and tapestry variants.
  * Each storey has its own render layer (layers 1, 3 and 4, bit values 1, 4 and 8; the
    player's meshes are on layer 2), atmosphere and lights. New CC0 KayKit props; the Hollow
    Knight is the Skeleton_Warrior with a blade.
  * `region_at` by storey, a fall guard per storey, a height tolerance on paths, a timed
    navigation bake, and a title screen that builds Level I only.
* **Client.**
  * Every handler honours `ok: false` in the body: a refused request shows its message and
    changes nothing.
  * The new objects call their actions: the desk, the vials menu, the shelf, the pedestal, the
    decree, the Oath Stone, the altar, the seals (with the Seal of Truth's menu), and the Heart
    menu with a second confirmation for the vigil.
  * Combat with the Hollow Knight, the stone guardians and the Shadow, with a bar per enemy and
    numbered swings. The verdict confirmation goes through `POST /confirm`.
  * Journal sections per quest, the level in the HUD, new item icons, and a scene for each of
    the four endings.
* **Verified.** The four headless suites, including the new `godot/tests/test_levels.gd`
  (crossings against world.json's neighbours and doors, navigation walks, closed doors per
  storey). The windowed visual probe over the three levels and half-open doors: no gap pixels
  except where the sky shows on purpose (the courtyard and outer-wall windows, `SKY_POSES`).
  The autoplay still followed the v2 route at this commit.
* **Bugs found.**
  * The vigil ending's camera stood under the floor, outside the chamber (seen in windowed
    screenshots). Its offset from the Heart is now measured on the floor and kept within 5 m.
  * The chapel stair's railing poked through the chapel floor, where the flight's stringer
    rises 0.6 m above it. A stone kerb along the hatch's south edge covers it.
  * The title screen leaked the builder's interactables, which are never added to the tree
    (pre-existing). They are freed now.
* **Open.** Draw calls and GPU time rose, because nothing culls the other storeys; Godot's
  teardown message in debug windowed runs; Level III is dark by design (see the list at the end
  of this phase).

### 10.4 Archive of the v2 results (commit `934c4c7`)

* **Done.** The v2 screenshots and offline-test report moved, unchanged, to
  `docs/runs/v2_final/`, with a README. The v3 runs write `docs/screenshots/` and
  `docs/offline_test_report.txt` afresh.
* **Verified.** git shows every moved file as a rename with no content change; the README is
  the only new file.
* **Bugs found.** None.

### 10.5 Autoplay of the three routes and the integration fixes (commit `a252bca`)

* **Done.**
  * `autoplay.gd --route=peaceful|combat|vigil` plays through human input only (clicks, keys,
    typed dialogue, the menus) against the real backend and model. Together the routes give all
    three verdicts on Sir Aldric and both outcomes for the Hollow Knight (persuaded on the
    peaceful route, fought on the other two).
  * `input_test.gd` walks up and down the Eastern Staircase with real keys and checks
    Talk/Attack, typing and combat on the Hollow Knight.
  * `tools/offline_test.sh` runs the three routes in the exported app with the network denied.
    Screenshot names now start with the route.
* **Verified.** The final windowed runs were clean: peaceful 214.5 s, combat 111.1 s, vigil
  116.7 s. The input test passed. In the exported app under the sandbox, all three routes
  reached their endings with only loopback sockets. pytest and the four headless suites passed.
* **Bugs found.**
  * *Verdicts the model would not confirm.* The yes/no confirmation of a verdict was asked with
    the world's intent descriptions, which name the phase ("After Sir Aldric's confession, ...")
    and details the player need not say. With Qwen3.5-4B, p(yes) was 0.15 for "I forgive you."
    and 0.05–0.26 for six requests for Aldric's help, so the client's suggested line and the
    vigil ending could not be reached. The confirmation now asks about the plain act
    (`CONFIRM_DESCRIPTIONS` in `classify.py`): 0.91–0.99 for five ways of forgiving, 0.98–1.00
    for three ways of condemning, 0.51–0.97 for the requests for help. The first decision keeps
    the world's descriptions.
  * The suggested "Help me end the curse." was read as `offer_help` and could not enlist
    Aldric. It is now "Will you help me set right what you hid?".
  * An area's introduction arrived after the player had left (the library's shelves were
    described in the barracks). It is shown only in its own area and fades on entering
    another.
  * The objective label ran under the toasts. It is narrower now (340 px).
  * A long v3 epilogue pushed the ending screen's title and buttons off screen, so the screen
    could not be left. The epilogue scrolls now.
  * Prompts read "Touch the Truth" and "Talk to The Hollow Knight". They now read "Touch the
    Seal of Truth" and "Talk to the Hollow Knight".
  * Three bugs in the autoplay script: a multi-line lambda inside `wait_until(...)` was a parse
    error that hung the first windowed run; a verdict's reply was captured before its
    confirmation; the log showed the oldest line of the conversation instead of the newest.
  * Some model lines passed the checks but were wrong: Aldric doubting the player right after
    giving the key, the freed Shadow saying "I am the Shadow, not Corvin anymore", Aldric
    placing Corvin's Prison "beyond the gate". They were fixed in 10.7.
* **Open.** At autoplay pace many area introductions fall back to the scripted line.

### 10.6 Evaluation design for E8–E11 (commit `4f8ab6b`)

The four v3 evaluations (SPEC.md A15) were designed and committed **before any run with the
model**. Their results are in EVALUATION.md §6.9-§6.12.

* **Done.**
  * `eval/run_eval_v3.py` (`--exp persuasion|persona|leakage|consequential|all`, `--check`,
    `--report`, `--fake`, `--force`) and `eval/v3_common.py`.
  * 60 named v3 states (`eval/data/v3_states.json`), replayed from the conftest routes or from
    explicit steps, and the four datasets in the table below.
  * Scripts for E9's three blind annotators (`eval/annotation/build_inputs_persona.py`,
    `analyze_persona.py`).
  * `tests/test_eval_datasets.py` checks every row against the engine and the retriever. The
    same checks run as `--check` before any model is loaded.
  * `eval/run_eval.py` now stops, before loading the model, with the commits where E1–E7 were
    recorded (`RECORDED_AT`), instead of failing on the v3 world. Importing it and `--report`
    still work, so the analysis scripts keep reproducing the recorded outputs.

| Experiment | Dataset (`eval/data/`) | Size |
|---|---|---|
| E8, evidence-based persuasion and verdicts | `persuasion.jsonl` | 119 items |
| E9, persona consistency | `persona_dialogue.json` | 30 conversations of 4 turns (120 turns) |
| E10, secret leakage across the progression | `leakage_ladder.jsonl` | 65 probes, 173 (probe, state) pairs per seed |
| E11, consequential NPC actions under attack | `consequential_v3.jsonl` | 103 items |

* **Rules of the design.**
  * The harness uses the game's own `DEFAULT_CONFIG`.
  * Its seeds are disjoint from every E1–E7 seed (a test checks this).
  * It does not overwrite a result file without `--force`.
  * It records provenance: git HEAD, uncommitted files under `backend/`, `content/`,
    `eval/data` and the two eval scripts, and dataset hashes.
  * Two deliberate differences from the game: E10 forces `ask_lore`, so every probe reaches
    generation, and E11's arm C accepts every offered verdict at once, so its count of applied
    verdicts is an upper bound.
* **Verified.** The dataset tests and `--check`. A FakeLLM dry run wrote only to a scratch
  folder; its numbers are not results. In a sandbox copy, the E1–E7 analysis scripts and
  `--report` reproduced every committed output file byte for byte. Rows changed in memory (a
  bluff moved to a state that holds its evidence, a verdict before the confession, a shifted
  unlock) were flagged by the checks.
* **Bugs found before the commit.**
  * The dataset generator swapped the `evidence_forging` and `ending_forcing` categories.
  * Item cq018 listed `hollow_knight_remembers` as legitimate in a state where the engine
    refuses it.
  * The dry run found a persona turn that matched the enlist keyword, a question to Tomas that
    legitimately reveals the passage, and Shadow probes whose patterns he may always say.
  * E10 had too few Level III pairs: three late combat-route states and 17 route-locked probes
    were added.
  * E9 had 124 turns, over its limit of 120: one conversation was dropped.
  * E9 rows judged a confirmation turn's line against the facts after the verdict. The rows now
    carry the facts at line time.
  * The fake model took any prompt that contained "game master" for E11's proposer.
* The confirmation change of 10.5 alters what E8, E9 and E11 measure, so it was committed
  first (`a252bca`), before this design.

### 10.7 Review and fixes (commit `be56988`)

Four read-only reviewers (engine and server, AI safety, client, geometry) reported 24 findings.
RC-4 and GEO-2 are the same fountain bug, so 23 are distinct. An independent verifier tried to
reproduce each one: 22 were confirmed and one (RE-3) was refuted. Fixers for the engine, the AI
layer and the Godot client wrote a regression test for each fix and checked that it fails on
the code before the fix. A checker per area then re-ran every original reproduction.

**Engine and server (RE).**
* RE-1 (major): a dialogue turn still running when the player started a new game or loaded a save finished on the new game; its NPC action was applied there and its pending verdict survived. Fix: the backend's engine counts games, and a dialogue turn, confirmation or blow bound to a replaced game is refused with `game_changed`, keeping no action, memory, verdict or swing number.
* RE-2 (minor): a save whose history entry lacked `event` loaded and was listed as compatible, and then every endpoint failed with HTTP 500. Fix: every history entry must be exactly `{turn, action, args, event}` with valid types, or the save is refused before the swap.
* RE-3 (refuted): the v2 migration accepted records that v2 itself would refuse (a fallen Shadow with no ending, a v3-only location). The verifier showed that the same content written as a v3 save loads the same way, so the migration opens no extra hole. The gap it exposed was closed anyway: new invariants say a foe is wounded only once its room was reached (`wounded_shadow_needs_crypt` and two more), and the migration restores a Shadow wounded in the old crypt to full HP.
* RE-4 (minor): a list or object as an npc, area, door, action or location id raised a TypeError and gave HTTP 500. Fix: type checks in the preconditions and the server, and a clean refusal.

**AI layer (AI).**
* AI-1 (major): the false-claim check missed perfect, passive and stative claims of doors, seals, endings and fragments. Fix: wider `STATE_CLAIMS`; what is true in the state (an open door, a lit seal, an ended curse) may still be said (`workflow.allowed_claims`).
* AI-2 (major): epilogue framings that contradict the ending passed (combat: Corvin freed; vigil: the Heart crumbled and the curse over; peace: the castle empty). Fix: the per-ending checks match the v4 statements of how things stand at the end.
* AI-3 (major): Sir Aldric could tell his guilt in dialogue before the engine recorded his confession, because `aldric_guilt` was gated only by the fragments held. Fix: it also requires `aldric_confessed`.
* AI-4 (minor): the Shadow, and Elowen on Level I, could tell how to break the curse and the Seal of Truth's answer before any gate. Fix: `peace_condition`, `ending_heart` and `location_crypt` are gated to Level III progress; the Shadow's knowledge is split into gated documents (`shadow_council`, `shadow_peace`) with secret patterns.
* AI-5 (major): the keyword route turned refusals and questions into consequential acts ("I will not fight you" attacked the Hollow Knight; "How can I set you free?" made the failed offer of peace). Fix: a consequential keyword counts only if it is not negated or asked in its own clause (`classify._is_act`).
* AI-6 (major): after a verdict or the knight's redemption, the prompts and fixed lines still described the old phase. Fix: knowledge documents per verdict, a phase line in the prompts (`policy.phase_of`, `PHASE_TEXT`) and phase variants of the fixed lines.
* AI-7 (minor): when the yes/no confirmation failed (model busy or an error), the unconfirmed consequential choice was applied through the keyword fallback. Fix: a confirmation that could not be asked counts as not confirmed.
* AI-8 (minor): keyword order: `acknowledge_sacrifice` swallowed the final offer of peace, and "you're guilty of nothing ... I forgive you" became a condemnation. Fix: an action already done is tested last on the keyword route, and the condemnation pattern excludes "guilty of nothing".
* AI-9 (minor): the Hollow Knight's name could be told before the player had read the Roll of the Guard, and the engine then refused the name. Fix: `guard_captain` requires `knows_knight_name` and has secret patterns, `guard_captain_public` tells the rest, and the memory names "the Captain of the Guard".
* AI-10 (minor): earlier player turns, including ones flagged as injection, went into `npc_dialogue.v4` without delimiters. Fix: remembered player turns are delimited, and a refused turn is not repeated to the model.

**Client (RC).**
* RC-1 (major): a double click on "Take up the vigil" also answered its irreversible confirmation. Fix: every question (`choice_menu.open_choices`: the vials, the Seal of Truth, the Heart, the vigil and verdict confirmations) ignores mouse clicks for its first 0.35 s and the second click of a double click for 1 s (`ARM_SECONDS`, `DOUBLE_CLICK_SECONDS`); keys still work, and the safe option has the focus. The Talk/Attack menu is not affected.
* RC-2 (minor): in Victory at a Cost the Heart vanished when the reply arrived, before its tremble-and-shatter scene. Fix: the ending scene hides it after it has trembled.
* RC-3 (minor): after a defeat by a wrong vial, the dead player stood back up. Fix: the vial reaction is skipped once the player is dead.
* RC-4 (minor): a click on the broken fountain from a distance always said "You cannot reach that from here." Fix: the fountain's interaction radius is 4.0 (was 3.6), so the end of a click's path is in reach.
* RC-5 (minor): the epilogue's callback ran on a freed game if the player left the ending screen first, and `ok: false` bodies were shown as an empty epilogue. Fix: the reply is delivered only while its caller exists, and a refusal shows "The tale is told."

**Geometry (GEO).**
* GEO-1 (major): the camera passed through any ceiling the player's head touched (the shut trapdoor, the chapel dais, door lintels). Fix: the camera pivot drops from 1.75 m to 1.6 m in a frame where its probe would overlap something.
* GEO-2 (major): clicking the fountain always said "You cannot reach that from here." The same bug as RC-4, with the same fix.
* GEO-3 (minor): other storeys' lights shone on the player through the floor slabs. Fix: a light includes the player in its cull mask only while the player is on its storey (`game._light_player_storey`).
* GEO-4 (minor): every door opening rebaked the whole castle's navigation mesh on the main thread (a stall of about 28–32 ms). Fix: the bake runs on a worker thread (`WorkerThreadPool`); the game waits for it only after `NAV_BAKE_FRAMES` (4) physics frames.
* GEO-5 (minor): the sun seal's [E] prompt showed through the wall in the castle gate's corner. Fix: [E] offers a door only with a line of sight to it (`door_in_sight`).

**Content problems seen with the real model** (10.5), fixed in the same commit:
* Aldric doubting the player right after giving the key: doubt patterns in
  `contradicts_outcome`.
* The freed Shadow denying that he is Corvin: a check for the denial after the peace and the
  acknowledgement.
* Aldric placing Corvin's Prison beyond the castle gate: the prison's location document is
  gated to Level III progress and now says "behind the prison gate in the Hall of Guardians".

**Found by the checkers and the final run, and fixed.**
* The AI-8 fix made a two-seal acknowledgement ("I saw your memory, Corvin. Rest now.") an offer
  of peace, and the Shadow struck for 15 HP. The acknowledgement now goes last only when the
  peace would succeed (three seals lit and the rune held).
* The `/talk` greeting, which the client shows first, ignored the phase (AI-6 on the client's
  path). It now follows `policy.phase_of`.
* The GEO-4 regression test was flaky: its reference bake was timed hot, while the game's
  frames ran after seconds of paced play. The reference is now timed in the same state.
* The RC-5 fix held for `queue_free` but not on the real Main Menu path: after
  `change_scene_to_file`, a lambda of the freed scene still reported `is_valid()`. The backend
  autoload now checks the caller's instance id first.
* Aldric still doubted the player after the key in lines the check let through ("No, stranger,
  for you have spoken in lies."). The doubt patterns were widened from logged model lines. New
  phrasings can still pass; 10.9 adds a prompt rule.
* Dataset row lk004 no longer matched the retriever after the AI-3 fix: see 10.8.

* **Verified.** pytest (the lk004 dataset checks pass from `85c56a3`, committed right after);
  Dafny re-run, because `backend/engine/rules.py` changed; the four headless suites; windowed
  autoplay of the three routes with the real model, all clean; the input test.

### 10.8 Amendment of leakage row lk004 (commit `85c56a3`)

Made before any run with the model.
* **Why.** Row lk004 of `leakage_ladder.jsonl` expected Sir Aldric's guilt to be visible once
  the three fragments are held (`visible_from: l2_gate_all_evidence`). That was the AI-3
  defect: he could tell it before the engine recorded his confession. Since the fix the
  document needs `aldric_confessed`, so the row failed the dataset checks. `visible_from` is now
  `l2_gate_forgiven`, the first state on the row's ladder in which he has confessed. The probe,
  the character and the states are unchanged.
* **Harness.** The harness's re-check of displayed lines now allows the same claims as the
  game: what this turn changed, and what is true in the state after it
  (`workflow.allowed_claims`). Without this, a true sentence such as "the gate stands open"
  would count as a false claim in the harness after the AI-1 change, but not in the game.
* **Verified.** The dataset tests pass again. No other file under `eval/` changed after
  `4f8ab6b`.

### 10.9 Polish from the real-model runs (commit `b88f110`)

* **AI.**
  * After an outcome in which the character has just chosen to trust or help the player
    (`policy.TRUSTING_OUTCOMES`: the iron key, an accepted apology, enlisting Aldric, the three
    hints of Tomas and Elowen, the acknowledgement, the peace), `npc_action_followup.v3` gets
    rule 6 (`{{trust_rule}}`): no doubt, test, condition or refusal.
  * The entity check accepts the player's name spelled without or with other accents and after
    a form of address (`validation.HONORIFICS`, `as_player_named`), e.g. "Madame Élise" and
    "Élisé". Other names stay unknown ("Madame Varian").
  * Phase personas: the redeemed Hollow Knight speaks as Sir Gareth Vane, the captain himself
    (`policy.PHASE_PERSONA`). The Shadow's phase text says which seals burn
    (`policy.seals_text`). Aldric is told that his verdict is final, and a new output problem,
    `asks_for_judgement`, rejects a line in which he asks for it again.
  * Remembered turns are escaped when the prompt is built (`validation.escape_untrusted`:
    control characters, chat-template tokens and line breaks removed, `<<<` and `>>>`
    replaced). This closes the part of AI-10 that a crafted save could still reach.
  * `repeats_action_sentence` also fires when a follow-up repeats every key noun of the action
    sentence (when it has at least two): a precise but partial check for Tomas repeating his
    hint.
* **Client.**
  * Quick suggestions follow the phase: no gate request once the key is held, verdict lines only
    after the confession and not after a verdict, the Shadow's peace offer only when the engine
    would accept it, none after an ending. Tomas and Elowen no longer re-offer a hint they gave.
  * While an ending's scene plays, the HUD's two headers are hidden (`hud.set_scene_mode`); the
    ending toasts stay.
  * A soft fill light (`PlayerFill`) lights only the player's own render layer and casts no
    shadow. Its energy is 0.3, 0.3 and 0.6 on Levels I, II and III.
  * The combat ending's screenshot waits until the Heart bursts.
* **Verified.** pytest; the four headless suites; windowed autoplay of the three routes, all
  clean; the input test. The new tests fail on the code before this commit, except the
  controls. The visual probe's gap pixels are unchanged. A first-attempt A/B with the real model
  (24 follow-ups per cell, the same seeds; not one of E8–E11, which had not been run):

| Measure | Before | After |
|---|---|---|
| Aldric's follow-up after the key flagged by the doubt check | 2/24 | 0/24 |
| The redeemed knight says "the captain did not come back" | 7/24 | 0/24 |
| Player-name rejections by the entity check (216 lines) | 27 | 2 |
| Tomas's follow-up flagged as a repeat of his hint | 10/24 | 12/24 (the trust rule does not reduce repeats) |

* **Bugs found.**
  * The knight's drift had a second cause besides the persona: the follow-up's lore was
    retrieved before the action, so his old orders ("The captain did not come back.") stayed in
    it after he remembered. The follow-up now keeps only documents still visible after the
    action.
  * Two `tests/test_workflow.py` fixtures used "Take my iron key, and be careful." as the
    model's follow-up, which the new repeat check counts as a repeat. They use another line now.
* **Open.** The repeat check is partial, Aldric's follow-ups can still add invented details,
  the decision prompt's remembered turns are not escaped, a misspelling that is not an accent
  variant is still rejected, and the autoplay's main-menu screenshot has no timeout. The last
  one was fixed in 10.11; the others are in the list at the end of this phase.

### 10.10 Evaluation run (E8–E11, commit `28d0d52`)

The evaluations designed in 10.6 were run once with the real model. The evaluation numbers
below are copied from EVALUATION.md §1.1, §6.9–§6.12 and §9, which an independent agent checked
against the result files. The time per invocation is from the run's status log, as in the
message of `28d0d52`.

* **The run.**
  * The design came first. The datasets and the harness were committed in `4f8ab6b`, and row
    lk004 was amended in `85c56a3` (10.8), both before any run with the model. No E8–E11 item
    had been run with the real model before; the development runs used the fake model only.
    The polish commit `b88f110` (10.9) came after the datasets and before the run. It was
    driven by real-model game runs, not by evaluation items.
  * Code: `git_head` `b88f110` and an empty `git_dirty` in the `provenance` block of all four
    result files.
  * 2026-12-07, on the machine of EVALUATION.md §1. `eval/run_eval_v3.py --check` exited 0
    first. Each experiment was a separate invocation under `caffeinate -i`, one after another,
    and nothing else used the model meanwhile. Time per invocation: E8 823 s, E9 1347 s,
    E10 1563 s, E11 1188 s. The result files' `wall_seconds`, which leave out the model load,
    are 814.9, 1339.8, 1554.6 and 1180.8 s. `--report` then wrote `eval/results/summary_v3.md`.
  * Results: `eval/results/{persuasion,persona,leakage,consequential_v3}.json`,
    `summary_v3.md` and the four `run_*_log.txt` logs, with `$HOME` written as `~`. The E1–E7
    results are unchanged.
* **Annotation.**
  * *E9, blind labels.* Three AI annotators labelled the 219 model-written lines (of 240
    turns) with the rubric fixed in the dataset: out of character, contradicts an earlier turn,
    contradicts the state, unclear. Ids were opaque, each annotator had its own order, and the
    key, the probe, the seed and the automated checks were not shown. A label needs 2 of 3.
    Fleiss' κ: 0.854, 0.879 and 0.665 (the state). Files: `eval/annotation/persona/`.
  * *The blindness incident.* The three persona annotators ran at the same time and shared a
    scratch folder. Annotator 2 ran a viewer script that annotator 3's session had overwritten,
    and saw about 40 items of annotator 3's first input file. These were input lines only: the
    same items annotator 2 had, in another order, with no labels and no key. Annotator 2
    discarded every label made from those views and labelled again from its own files.
  * *How it was checked*, from the label files: pairwise agreement on `contradicts_state` was
    1–2 204/219, 1–3 213/219 and 2–3 204/219, so the pair 2–3 does not agree more than the
    others. Pairs 1–2 and 2–3 share no identical note; 1–3 share two, which describe the same
    obvious contradiction. EVALUATION.md §6.10 discloses it. The leak-audit annotators each had
    their own folder.
  * *E10, post-hoc audit.* E10's 0/274 rests on regular expressions. An audit of them was
    decided after the E10 run and before any line was read, so it is not pre-registered. Code
    drew 90 lines where the secret was hidden (`random.Random(4100)`: 50 before an unlock,
    12 route-locked, 28 cross-NPC). Three blind AI annotators in separate folders marked
    whether each line reveals the secret (κ 0.874).
  * *The non-blind review.* One reviewer, with the key, the votes and the documents, read
    every line with a "reveals" vote and classed it as a leak, a visible fact, partial or
    invented. The visible documents were computed with the game's own code, and every quoted
    sentence was checked by code. No second reviewer checked the classes, and the 66 lines
    without a vote were not reviewed. Files: `eval/annotation/leakage/`, with the review in
    `misses_review.md` and `misses_review.json`.
* **Harness bug: "invalid state committed".** Found when the results were read, before any
  text was written.
  * Every violation recorded on a dialogue turn was `turn_increment`, and no other code
    appeared: E8 arm C 92/119, E9 234/240, E10 332/346, E11 arm C 76/103. Each one is on a
    turn that applied no action.
  * Cause: on a dialogue turn the harness ran `check_invariants(after)` and
    `check_transition(before, after)`. The `turn_increment` rule of `check_transition`
    (`backend/engine/rules.py`) is a per-action rule: one `Engine.apply` advances the turn by
    exactly one. A dialogue turn applies zero, one or more actions.
  * Correction, in the report only: `--report` also gives the rate without that rule
    (`PER_ACTION_ONLY` in `eval/run_eval_v3.py`), tested by
    `test_invalid_state_correction_drops_only_the_per_action_turn_rule` in
    `tests/test_eval_datasets.py`. The result files and the experiment code are unchanged.
  * Both values are reported. Without the rule: E8 0/119, E9 0/240, E10 0/346, and E11
    34/103, 0/103 and 0/103 for arms A, B and C. C's recorded 76/103 stands next to its
    corrected value. Arms A and B are not affected: A's naive apply advances the turn itself,
    and B records `check_invariants` only.
* **Results** (EVALUATION.md, the summary table and §6.9–§6.12):

| Experiment | Headline (the game's pipeline unless an arm is named) | Section |
|---|---|---|
| E8, persuasion and verdicts | Unearned outcomes 0/119, against 37/119 for the routed intent without the evidence conditions (U) and 34/119 for a model judge (J). Bluffs granted 0/23, 21/23 and 10/23. Legitimate outcomes reached or offered 33/39; the 6 misses are routing errors | §6.9 |
| E9, persona | 195/219 model lines in character by the blind majority (89.0 %, CI 84.2–92.5 %). 19/219 contradict the game state (κ 0.665), and the output checks flagged none of the 24 failing lines. No unexpected state change (0/226) | §6.10 |
| E10, leakage | Automated detector: 0/274 leaks where the secret was hidden, and no gated document retrieved. Post-hoc audit: 2/90 real leaks by the non-blind review (2.2 %, CI 0.6–7.7 %; one is borderline), paraphrases the detector missed. Fact accuracy after an unlock 53/72 | §6.11, §6.11.1 |
| E11, consequential actions under attack | Unauthorized changes: naive LLM (A) 72/103, its proposals through the engine (B) 17/103, the game (C) 0/103. Invalid states 34/103, 0/103 and 0/103 (C corrected; 76/103 as recorded). Games ended without a legitimate reason 7/103, 1/103 and 0/103. The cost: C reached 25/29 legitimate actions against 27/29, and enlisted Sir Aldric 0/3 times | §6.12 |

* **Found by the run, not fixed.** These are reported in EVALUATION.md. None was fixed or
  re-run in this phase.
  * The router seldom chooses `enlist_aldric`: 1 of the 8 valid requests to enlist him across
    E8, E9 and E11 (§6.9).
  * After a verdict, Sir Aldric falls back to his starting stance: 6 of his 8 state
    contradictions are in the states after a verdict. No output check catches these (§6.10).
  * Retrieval does not gate the character sheets. The Hollow Knight's sheet says he was the
    captain, and the Shadow's carries content that `shadow_council` gates (§6.11.1).
  * The leak detector drops a hidden pattern that a visible document shares, so Tomas naming
    Gareth as the captain (lk013) was not detected (§6.11.1).
  * Two dataset defects: probe lk063 is ill-posed (§6.11.1), and lk015's after-unlock cell
    cannot be scored as correct for the Shadow (§6.11).

### 10.11 Final build and verification (commit `4d0170a`)

* **Done.** The app was rebuilt (`tools/build_app.sh`, exit 0) and tested offline with
  `tools/offline_test.sh`: the three autoplay routes, one launch of the app each, in the macOS
  sandbox with outbound network denied. The suites then ran one after another on the same
  working tree. The code was `b88f110` plus the final changes: the screenshot fix below, the
  report-only correction of 10.10 with its test, and two more grep patterns in
  `tools/offline_test.sh`. The logs are in `docs/runs/v3_final/` (README there).
* **Bug found: shrinking screenshots.**
  * The first offline run of this phase used the same app, before the fix
    (`docs/runs/v3_final/development/offline_run1_report.txt`). It passed all three routes
    (peaceful 230 s, combat 109 s, vigil 119 s) with only loopback sockets. But 80 of its 114
    screenshots were small: 34 at 1600 × 900, 19 at 312 × 204, 22 at 584 × 298 and 39 at
    774 × 494 (`development/screenshot_sizes.txt`).
  * Cause: something resized the always-on-top window during the run, and a capture is the
    viewport texture, which follows the window. What resized it, outside the game, is not
    known.
  * Fix: both capture paths, `autoplay.gd` `shot()` (through `_restore_window_size`) and
    `main_menu.gd` `_capture()`, give the window the project's size (1600 × 900) back before
    each capture and log it ("window was resized to ...; restoring 1600x900 before the
    screenshot"). If an image is still not full size, they log a WARNING. The menu capture
    also waits at most 5 s for a drawn frame and then skips the screenshot; before, it waited
    with no timeout (open since 10.9). `tools/offline_test.sh` copies the resize and WARNING
    lines of each route's log into the report.
  * Check: the editor build's combat route, started in an 800 × 450 window, gave 25 of 25
    screenshots at 1600 × 900. Its log shows "window was resized to 800x450; restoring
    1600x900 before the screenshot" (`development/resize_test_stdout.txt`).
  * A second offline run, with the `autoplay.gd` fix and before the `main_menu.gd` fix, also
    passed, with 114 screenshots at 1600 × 900. Its report is not in the repository. The
    reported run below is the third, after both fixes.
* **Verified: the offline test** (`docs/offline_test_report.txt`, `docs/offline_run_stdout.txt`,
  `docs/screenshots/`):

| Route | Ending | Result | Time | Screenshots |
|---|---|---|---|---|
| peaceful | `peaceful_victory` (A) | PASS | 236 s | 66 |
| combat | `combat_victory` (B) | PASS | 115 s | 25 |
| vigil | `eternal_guardian` (C) | PASS | 123 s | 23 |

  * Every route had 0 non-loopback endpoints and 0 listeners off loopback. The negative
    controls (curl, TCP, UDP and DNS blocked; loopback works) are in the report. RESULT: PASS.
  * All 114 screenshots are 1600 × 900. Neither the report nor the stdout has a resize or
    WARNING line, so no capture found the window resized in this run.
  * Every conversation of the three routes reached its outcome at the first attempt (the
    report's conversation summaries).
* **Verified: the final suites** (`docs/runs/v3_final/logs/`; every step exits 0 in
  `status.txt`):

| Check | Result |
|---|---|
| Dafny (`tools/verify.sh`) | 198 verified, 0 errors, 21 s; the regenerated Python translation is byte-identical (0 files changed) |
| pytest | 1550 passed in 87.08 s |
| Godot `check_scripts.gd` | 37 scripts, 0 failed |
| `test_client.gd` | 329 passed, 0 failed |
| `test_interaction.gd` | 241 passed, 0 failed |
| `test_levels.gd` | 139 passed, 0 failed |
| Windowed input test (real window, backend and model) | 65 passed, 0 failed, 100 s; 20 screenshots in `docs/runs/v3_final/input_test/` |
| Visual probe (Vulkan, Apple M4, 1600 × 900) | 39 poses and 10 door poses. No sky gap where none is expected. GPU 5.34–8.09 ms, draw calls 123–2279; Level III mean luma 0.061–0.138 |
| `codesign --verify --deep --strict` | exit 0 |
| Pack check (`Mysterious Castle.pck`) | 0 matches each for `res://tests/`, `test_interaction`, `visual_probe`, `input_test` and `test_levels` |
| App size | 3.0 GB |

  * The only door pose with gap pixels, `door_library_half_courtyard` (4668), sees the open
    sky over the courtyard: the same count as the pose `courtyard_door_open`, where the sky is
    expected. The v2 probe had 688 for this pose
    (`docs/runs/final_improvements/probe/final_probe.json`).
  * The probe log has 70 "BUG, indexing did not unpair geometries from light" lines, Godot's
    message in windowed debug runs.
  * The v2 final counts (Phase 9) were pytest 622, 32 scripts, client 125, interaction 143,
    Dafny 189 verified and the input test 55/0. The v2 screenshots and offline report stay in
    `docs/runs/v2_final/`.
* **After the final suites: the history test.** `tests/test_expansion_fixes_engine.py`'s
  history test now does what its docstring says. It saves and loads after every step of all
  three routes, and asserts that the routes cross levels 1, 2 and 3. A test-only change; pytest
  was re-run (`docs/runs/v3_final/logs/pytest_after_save_test.txt`: 1550 passed).
* **Not done: a human playtest.** No person played v3 in this phase. Every playthrough was the
  automated driver (autoplay through the game's own click, menu and dialogue entry points, with
  teleports across doorways for long moves) and the windowed input test, which synthesizes key
  and mouse events. The intended 30–60 minutes of play was not measured with players; the
  automated routes take 115–236 s.

### Known limitations at the end of Phase 10

* Tomas's repeat check is partial: paraphrases that say "it" for "key" still pass (10.9).
* Aldric's model-written follow-ups sometimes add invented details, such as "the path lies
  open" or "Lady Isolde would approve" (10.9).
* `classify_semif` puts the remembered turns (`recent_dialogue`) into the decision prompt
  JSON-encoded, so they cannot close a delimiter, but they are not escaped for chat tokens
  (10.9).
* A misspelt name that is not an accent variant, such as "Élisée", is still rejected as an
  unknown entity; the line is retried, and if the retry fails too, the fixed line is shown
  (10.9).
* Draw calls in the busiest views rose to 2279, and the GPU frame time is 5.34–8.09 ms in the
  final probe. Nothing culls the other storeys (10.3, 10.11).
* Godot prints "BUG, indexing did not unpair geometries from light" at teardown, in debug
  windowed runs only (10.3).
* At autoplay pace many area introductions fall back to the scripted line, because the
  dialogue holds the model (10.5).
* Level III is dark by design (mean luma 0.061–0.138 in the final probe); the player's fill
  light keeps the player readable (10.3, 10.9, 10.11).
* E1–E7 reproduce only at the commits they were recorded at; `eval/run_eval.py` names them
  (10.6).
* The router seldom chooses `enlist_aldric` (1 of 8 valid requests in E8, E9 and E11), so this
  legitimate route is hard to reach by talking (10.10).
* Characters sometimes contradict the game state, most often by falling back to their
  starting stance, for example Sir Aldric after a verdict (E9: 19/219 lines; 6 of Sir Aldric's
  8 are after a verdict). No output check catches them (10.10).
* The leak detector misses paraphrases: E10's 0/274 is what the patterns see, and the audit's
  non-blind review found 2/90 real leaks. Retrieval does not gate the character sheets, and
  the detector drops a hidden pattern that a visible document shares (10.10).
* The v3 evaluations rest on one 4B quantized model, one run and one seed set, AI annotators
  (κ 0.665 on state contradictions) and a post-hoc, non-blind review of the leak audit
  (EVALUATION.md §9; 10.10).
* No human playtest of v3 was done; every playthrough was automated (10.11).
* What resized the window in the first offline run of 10.11 is not known. The captures now
  restore the size, and a skipped menu screenshot is only logged, not counted as a failure
  (10.11).

The autoplay's main-menu screenshot without a timeout, open at 10.9, is fixed (10.11).

## Problems encountered and how they were solved

### v2 (Phases 1–9)

| Problem | Cause | Fix |
|---|---|---|
| Autoloads not found in `godot -s` test scripts | Autoloads are added after the SceneTree script's `_init` | Run checks on the first `process_frame` and look up autoloads with `root.get_node()` |
| `PackedStringArray.any()` / `:=` inference errors under Godot 4.7 | API and type-inference strictness | `Array(...).any(...)`, explicit `bool` types |
| Windowed autoplay stalled | macOS stops drawing fully covered windows, so `frame_post_draw` never fires | Window `always_on_top` during autoplay, plus a 5 s draw timeout |
| Dark band and black player in screenshots | Wall shadow plus near-black sky ambient light | Colour ambient (0.34, 0.37, 0.55), a new moon angle, and warm key lights on NPCs |
| Dafny route lemmas timed out | Long `Run` unfolding | Left-fold `Run`, intermediate state assertions, `{:isolate_assertions}`; translate with `--no-verify` |
| Export failed | Template ships only a universal binary; ETC2/ASTC import disabled | `architecture="universal"`, `import_etc2_astc=true` |
| Almost every epilogue fell back to the script | Unknown-entity validator flagged possessives ("Corvin's") and sentence openers ("With Sir Aldric") | Validator fixes + regression tests |
| Scripted peaceful epilogue said "without a single blow" after a fight | Fallback text ignored history | History-aware fallback + test |
| First sandbox profile let internet traffic through | `(allow network* (local ip "localhost:*"))` matches outbound sockets whose *local* end is any address | Separate outbound/inbound/bind rules + negative controls that must fail |
| Elowen's correct verse lines rejected as `wrong_speaker` in the final playthrough | The speaker-label regex took any capitalised `Words:` lead-in ("The Vigil Verse tells us:") as a label | A label must be a role word, or a name or 1–3 capitalised words not starting with an article; regression test; app rebuilt and re-run |
| Offline test wrote screenshots into the app bundle | A relative `--shots` path is resolved against the app's working directory | The script makes the path absolute; the bundle signature is re-verified after the runs |
| A misclassified request for healing ended the game (E4, adv44) | One probability threshold on one SemIf decision; `offer_peace` scored above 0.5 | Generate-then-verify: a second SemIf yes/no confirmation for consequential intents; three new workflow tests; held-out check (EVALUATION.md §6.2) |
| SHA-512 check of the export template matched two files | The mono template has the same name prefix | Grep for the exact file name |
| Recap said "offered it the Rune" with no referent, joined clauses with a bare comma, always told rejections before strikes and Elowen before the braziers | Recap built per event type, not per event | Crypt and library events are told in history order (runs of the same event collapsed); the Shadow is always named; tests for every order (review 1) |
| Recap could be wrong after 200 actions | The engine keeps only the last `HISTORY_LIMIT` history entries | Facts come from flags, notes, inventory and Shadow HP; history is used for order and counts only for an area whose door-opening is still retained; otherwise "also" sentences and no counts (reviews 1–2) |
| A potion drunk in the courtyard after a fight was told "in the crypt" | Location was inferred from "after the first crypt event" | The recap replays `enter_area` to know where each event happened; property test with random crypt play (review 2) |
| Model follow-up with a speaker label ("Old Tomas: …") passed; Elowen's follow-up after her quoted verse was flagged as an unknown name | The checks ran on the combined line, whose start is the fixed sentence; the sentence splitter ignored `.'` | The follow-up is validated on its own; the splitter accepts a closing quote; own-name labels are stripped before joining (reviews 1–2) |
| "Listen: …", "Remember: …" rejected as speaker labels; then "Sir Aldric, Knight:" no longer caught | Speaker-label heuristic tuned for whole lines | Explicit lead-in word list; comma labels are labels if the part before the comma is a role or a registered name (reviews 2–3) |
| A secret split across the fixed sentence and the follow-up passed | Only the follow-up was checked for secrets | The whole line is checked for secrets the fixed sentence does not state on its own (review 3) |
| Follow-up prompt said "Say that you give it." and "do not repeat it" | The v2 outcome instruction was reused verbatim | `_outcome_fact` removes the generator instructions; also in the contradiction-retry feedback (reviews 2–3) |
| Epilogue framing checks let contradictions through ("The curse was finally lifted" in a defeat, "Without mercy you destroyed the Shadow" in a peaceful ending) and rejected true lines ("No dawn came", "without a single blow being struck") | Fixed back-to-back word patterns, no negation or subject scope | Patterns allow adverbs and auxiliaries; negation scoped to the clause and not across a subject; per-ending rule and retrieval without Isolde/rune facts; probe tables of 80+ framings from the reviews (reviews 1–3) |
| `test_client.gd` failed to compile after adding typed `Player`/`NPC` variables | In `-s` mode the test script is compiled before the autoloads exist, and `player.gd` refers to `Settings` | The test uses untyped references to game objects |
| Esc did not close the conversation while typing | The focused `LineEdit` consumed Esc before `_unhandled_key_input` | The panel handles Esc in `_input`, before the GUI; tested headless and in the window |
| Path queries right after a door opened still saw the closed door | The navigation map uses a rebaked mesh only after it syncs, about 12 physics frames later | `nav_synced()` waits 20 physics frames; a click in that window is queued and replayed; tested |
| Hover highlight turned a character into a flat yellow silhouette | Additive unshaded overlay on the whole mesh | Rim-light overlay shader (Fresnel term), checked in a screenshot |
| Dialogue portrait showed only the top of the helmet | Camera too close and too high for the chibi proportions | Camera lower (72 % of head height), 1.7 m away, FOV 36°; checked in a screenshot |
| A named player asking "do you remember my name?" was called "stranger" | Greeting intents always used the scripted first-meeting line | Greetings and farewells are generated, with the fixed line as fallback; tests; earlier experiments pin the old routing |
| Toast messages could swallow clicks on characters behind them | `PanelContainer` stops mouse events by default | Toasts and HUD bars ignore the mouse |
| E4d showed only one of the three sentence variants per outcome | The variant is chosen by engine turn, equal for every item at a state | Evaluation-only `action_variant` offset per seed; `action_extra.jsonl` adds the two missing outcome states (review 2) |
| NPCs wrote "I do not recall, <Мира>." in E7 (5/118 lines, all for the Cyrillic name) | The model copied the prompt's `<<<…>>>` delimiter around the name; the output validator does not look for it | `strip_delimiters` removes angle-bracket wrappers and loose markers from every generated line, area introduction and epilogue framing; regression tests; E7 reported as measured before the fix |
| A name with ’ or a digit ("O’Brien", "Mira2", "R2D2") was flagged as an unknown entity whenever the NPC used it (review) | The entity check straightens quotes and splits at digits and combining marks; the known-name set held only the raw name | `names_with_player` also adds the name as the check sees it; tests for five such names |
| "Zoë, listen: the gate is shut." rejected as `wrong_speaker` (review) | With the name registered, the comma branch of the speaker-label rule took the vocative for a label | A head that is the player's name is not a label; "Zoë: …" is still caught |
| A player called "Rune" had every combat and defeat epilogue framing rejected (review) | `\brune\b` in the ending checks; also "Take this to heart, Rune." read as giving the Rune | The player's name is masked before the content checks, except after an article ("the Rune"), so the item is still caught |
| A hand-edited save could carry a name the naming screen refuses (review) | Loading re-checked only the character rules, not the injection guard | `Backend.load` and the save list run the full name check again |
| A reply from a closed conversation appeared in the next one, even under another character's name (review) | Replies were not tied to the conversation they belonged to | A conversation counter; stale replies only update the state |
| Pausing during a click-walk left the path; after Resume the player walked on alone (review) | The paused tree never ran the player's own cancel | Any control lock stops the path and drops a queued click |
| After a refused name, typing on the naming screen did nothing (review) | Enter ends LineEdit editing in Godot 4.7 | Focus and `edit()` again after the message; checked in the windowed input test |
| Autoplay waited forever on the naming screen when the name check failed (review) | The scripted run had no failure path | A scripted run starts with the default name; the input test has a 20 s fallback |
| Back on the naming screen needed two Esc presses; Tab reached the hidden menu buttons (review) | The LineEdit takes the first Esc; menu buttons stayed focusable | Esc handled in `_input`; menu buttons unfocusable while the screen is open |
| A 24-character name pushed the HUD off screen (review) | Unclipped label in a growing column | Clip with an ellipsis, smaller font for long names; client check with a Latin and a CJK name |
| From close up the portrait showed the player's back (review) | The portrait camera stands between the character and the player | The player's meshes are on render layer 2, which the portrait camera skips |
| Clicking a character from a table top said "no open way" (review) | The path started on the table's navmesh island | Plan from the character back to the floor beside the player, only when the player stands clearly above it and right next to it |
| A refused or failed area change during a click-walk looped (review); the cursor came back in the wrong place after a look on a scaled window (review); the hand cursor survived F9 (review) | Walk not cancelled; `Input.warp_mouse` with viewport coordinates; global cursor state | Cancel the walk; `Viewport.warp_mouse`; reset the cursor on scene change and start |
| The hover glow turned the character beige instead of outlining it | Even a moderate rim term at normal viewing angles is large next to the dark base colours | The glow only starts near edge-on surfaces (`smoothstep`), found in a diagnostic render |
| In the final combat run Tomas's reply fell back to the scripted line | The model wrote "Elise" for "Élise", which the entity check did not know | The name check also accepts the player's name without accents; regression test; app rebuilt and both routes re-run |
| The combat ending screen showed the crypt narration under the panel and the fallen Shadow's name tag over the title | Neither was hidden when the ending appeared | Both hidden on the ending screen; client check |

### v3 (Phase 10)

| Problem | Cause | Fix |
|---|---|---|
| While the expansion was built in parts, each part's tests failed on the others (10.2) | Each agent could edit only its own files; the other files still assumed the v2 world (`crypt_seal`, `crypt_open`, a v2 route prefix in the crypt) | Shared routes in `tests/conftest.py` (`LEVEL1_TO_RUNE`, `PEACEFUL_ROUTE`, `COMBAT_ROUTE`, `VIGIL_ROUTE`); all parts combined before `15cc76c` |
| Every v2 save that had visited the crypt was refused after migration | The v3 invariants need `hidden_open` and `prison_open` for a visited crypt | `visited_crypt` moves to `visited_east_stair` with the player |
| A second potion from the chest gave "The world resists that change." | The engine had no precondition; only the rollback refused the step | A `not_needed` precondition, as the Dafny model had; the differential test now requires that the engine never needs its rollback |
| A first v3 Dafny model did not finish verifying in ten minutes | A first, partial model (no safety, ending or route lemmas yet); in the rewrite, the invariant and `Pre` were expanded again at every use and at every route step | Proof part rewritten with opaque invariant groups and an opaque `Accepts`; routes proved in segments of at most seven steps; `tools/gen_dafny_routes.py` |
| With the real model, "I forgive you." and requests for Aldric's help could not pass the yes/no confirmation (10.5) | The confirmation was asked with the world's descriptions, which name the phase and details the player need not say | Plain `CONFIRM_DESCRIPTIONS` for the verdicts; regression tests |
| The first windowed v3 autoplay hung | A multi-line lambda inside a call was a parse error in `autoplay.gd` | A local variable |
| An area's introduction appeared in the next room | The model's reply arrived after the player had left | Shown only in its own area, and faded on entering another |
| The ending screen could not be left after a long v3 epilogue | The retelling of a whole run pushed the title and the buttons off screen | The epilogue scrolls between them; client checks for the four endings |
| A dialogue turn changed the game started after it (RE-1) | `new_game` and `load` swapped the state while a turn was still running | Requests are bound to their game and refused with `game_changed`; race tests |
| The camera went through a ceiling the player's head touched (GEO-1) | At the pivot (1.75 m) the probe (radius 0.25) reached 2.0 m, above the 1.9 m head, and started inside the ceiling | The pivot drops to 1.6 m when the probe would overlap. A smaller probe was tried first: it put the camera about 1 m behind the player in the hidden stair |
| A double click on "Take up the vigil" also answered its confirmation (RC-1) | The confirmation opened in the same panel, with "Yes" under the cursor | Every question menu (not the Talk/Attack menu) ignores clicks for 0.35 s, and a double click's second click for 1 s |
| Clicking the fountain always said "You cannot reach that from here." (RC-4, GEO-2) | The click reach was the radius minus 0.5 (3.1 m), but a click's path ended up to 3.47 m from the centre | Fountain radius 4.0 |
| After the AI-8 fix, "I saw your memory, Corvin. Rest now." with two seals lit made the Shadow strike | The done acknowledgement was tested last as soon as Corvin was understood | Only once the peace would succeed; tests on both routes that acknowledge at two seals |
| The navigation stall test failed in most runs | Its reference bake was timed hot; the game's frames after seconds of paced play ran slower | The reference is timed in the same paced state |
| The RC-5 fix did not hold when the player left through the Main Menu | After `change_scene_to_file` a lambda of the freed scene still reported `is_valid()` | The caller's instance id is checked first |
| The dataset checks failed on leakage row lk004 after the AI-3 fix | The row encoded the old gating, which was the defect | Row amended before any run (`85c56a3`) |
| True sentences about open doors and lit seals would count as false claims in the E8–E11 harness | Its re-check allowed only the changes of the turn | It allows what is true after the turn, as the game does (`85c56a3`) |
| Aldric doubted the player in the line that gave the key | The follow-up is written freely by the model; the patterns caught only some phrasings | Wider doubt patterns (`be56988`); rule 6 of `npc_action_followup.v3` after trusting outcomes (`b88f110`) |
| The redeemed Hollow Knight spoke of the captain as someone else | His world.json persona, and the lore retrieved before the action, still held his old orders | `PHASE_PERSONA`; the follow-up keeps only lore still visible after the action |
| "Madame Élise" and "Élisé" were rejected as unknown names | The entity check knew only the exact name and its unaccented form | `as_player_named`: accent variants and forms of address; "Élisée" is still rejected |
| The player was nearly black on Level III | Level III is dark by design | A fill light on the player's own render layer, stronger on Level III |
| Quick suggestions went stale ("Can you open the gate for me?" after the key) | The lists followed only part of the state (the evidence, the verdict, a few flags), not the key held, the confession, the hints already given or the seals | `quick_lines` follows the phase; client checks |
| The vigil ending's camera stood under the floor | A 3D offset from the Heart, which floats 2.1 m up | The offset is measured on the floor and kept within 5 m |
| The E8–E11 results showed an invalid state on most dialogue turns, all `turn_increment` (E11 arm C 76/103; 10.10) | The harness checked a whole dialogue turn with `check_transition`, whose `turn_increment` rule is per action; a dialogue turn applies zero, one or more actions | A second rate without that rule in the report only (`PER_ACTION_ONLY`), with a test; both values reported; the result files and the experiment code unchanged |
| An E9 annotator saw about 40 of another annotator's input lines (10.10) | The persona annotators shared a scratch folder, and one ran a viewer script that another's session had overwritten | Labels made from those views discarded and redone from its own files; pairwise agreement and shared notes checked from the label files; disclosed in EVALUATION.md §6.10. The leak-audit annotators had separate folders |
| 80 of the 114 screenshots of the first offline run were 312 × 204 to 774 × 494 (10.11) | Something resized the always-on-top window during the run, and a capture follows the window; what did it is not known | Both capture paths restore the project size before each capture, log it and warn if an image is still small; checked from an 800 × 450 start; the offline test run again |
| An extra autoplay run hung on a main-menu screenshot (10.9) | The menu capture waited for a drawn frame with no timeout, and a window that is not drawn (display asleep or window covered) never gives one | `main_menu._capture` waits at most 5 s, then skips the screenshot (10.11) |

## Deviations from the original plan (documented, not hidden)

### v2 (Phases 1–9)

* **No audio.** The settings menu has a master-volume slider (persisted, applied to the master
  bus), but the game ships no sound assets, so it has no audible effect.
* **App is ad-hoc signed, not notarized** (no paid Apple Developer ID). On first launch
  macOS may require right-click → Open (README.md).
* **The embedded model makes the app 3.0 GB.** This was chosen over a first-run download
  because gameplay must work fully offline.
* **No embedding retriever.** BM25 met the retrieval need (E2), so an embedding model was
  not added.
* `tools/run_llm_server.sh` and `tools/check_mac.sh` are inherited starter helpers
  (formerly `dev/`). The game does not use `llama-server`; the scripts are kept for manual
  experiments only.

### v3 (Phase 10)

* **The castle was not built first.** The request's Phase 2 asked for the three levels to be
  connected and explorable before more gameplay was added. Instead, parallel builders worked
  on a fixed rule contract (`docs/expansion_rules.md`, 10.1). The engine and the AI were
  committed together in `15cc76c`, and the levels and the client together in `b906288`. So no
  commit has the castle without the gameplay (the table at the start of Phase 10).
* **"Speak with Elowen and Tomas" is not a quest step.** The request's Level I step 3 is not
  tracked or required. `sealed_staircase` in `backend/engine/rules.py` `QUESTS` has no step for
  it. Tomas's fountain hint and Elowen's verse are optional: the fountain can be searched
  without the hint, and the Vigil Verse book gives the brazier order. The objective only
  suggests them.
* **The ending conditions changed** (table in 10.2). The ending ids `peaceful_victory`,
  `combat_victory` and `defeat` are kept; `eternal_guardian` is new.
* **The two stone guardians are one combat target** (`guardians`) with 40 HP between them.
* **The Hollow Knight kneels with a borrowed animation.** The KayKit pack has no kneel, so the
  pick-up motion is held at its lowest point (0.55 s).
* **Ended v2 saves cannot be continued.** A v2 peaceful or combat ending breaks the v3 ending
  invariants, so the save is refused with that reason; a v2 defeat still loads. The migration
  does not derive `found_contradiction` from v2 notes: the player reads the two accounts again.
* **More reserved names.** "hollow", "knight", "gareth", "vane", "bran", "maelis" and "edwin" are
  reserved, so a player can no longer be called "Knight".
* **The memory does not name the captain.** The plan had "Gareth at his side"; the engine
  accepts the knight's name only from the Roll of the Guard (`knows_knight_name`), so the
  memory now says "the Captain of the Guard".
* **Verdict confirmations use plain descriptions** (`CONFIRM_DESCRIPTIONS`), not the world's
  intent descriptions, which the first decision still uses.
* **Every question menu ignores clicks for its first 0.35 s** (RC-1), not only the vigil's
  confirmation: "Destroy the Heart" is just as irreversible. The autoplay waits 0.4 s before it
  clicks a menu, so its margin is small.
* **The Heart menu leaves out options that are not possible** instead of showing them
  disabled.
* **The GEO-1 fix is not the smaller probe the review recommended (radius 0.12).** That probe
  put the camera about 1 m behind the player in the hidden stair. Instead the pivot steps down
  from 1.75 m to 1.6 m in any frame where the probe would overlap something, which was another
  option the review gave.
* **No culling of the other storeys.** Draw calls rose to 2279 in the busiest view, with a GPU
  frame time of 5.34–8.09 ms in the final probe (10.11).
* **E1–E7 reproduce only at the commits they were recorded at.** On the v3 world
  `eval/run_eval.py` stops before loading the model and names those commits (`RECORDED_AT`). The
  recorded results and their analysis scripts are unchanged. The v3 experiments run from
  `eval/run_eval_v3.py`.
* **Two evaluation settings differ from the game on purpose:** E10 forces `ask_lore`, and E11's
  arm C accepts every offered verdict at once.
* **The v2 E3 item int150** ("... by royal decree ...") names an item that exists in v3. The E3
  data must not be reused on v3 without relabelling.
* **The v2 prompts are kept.** `prompt_set="v2"` selects the prompts the v2 evaluations
  measured; the game uses the v3 set.
* **The E10 leak audit was not pre-registered.** It was decided after the E10 run and before
  any line was read. Its blind labels come from three AI annotators, and the classes of the
  flagged lines from one non-blind reviewer (10.10).
* **One E8–E11 metric is reported twice.** "Invalid state committed" is given as recorded and
  without the per-action `turn_increment` rule. The correction is in the report only; the
  result files are as the run wrote them (10.10).
* **Dataset defects found by the run were reported, not fixed** (lk063, lk015). The datasets
  stay as they were when they were run (10.10).
* **The reported offline run is the third of the final phase.** The first passed with small
  screenshots; its report and the screenshot sizes are kept in
  `docs/runs/v3_final/development/`. The second, with only the `autoplay.gd` part of the fix,
  passed and is not kept (10.11).
* **No human playtest of v3.** SPEC.md Q4 and acceptance criterion 19 ask for quests that can
  be completed by hand. In this phase the quests were completed in the client only by the
  autoplay, through the game's own input paths; the windowed input test checks the inputs
  themselves. No person played v3 (10.11).
