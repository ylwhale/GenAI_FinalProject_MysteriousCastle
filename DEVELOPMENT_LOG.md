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
phase are in TEST_REPORT.md §3.2, §3.3, §3.4 and §5, and in `docs/runs/final_improvements/`.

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

## Problems encountered and how they were solved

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

## Deviations from the original plan (documented, not hidden)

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
