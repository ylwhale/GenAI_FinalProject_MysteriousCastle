# ARCHITECTURE

This file describes the code at HEAD: v3, "The Curse of Morvane", a castle on three storeys
built on the v2 design ("The Shadow Beneath", commit `928bb5e`). §1–§8 are the v2 text,
updated where v3 changed it: "v3" marks what is new, and "(v2: …)" keeps what it replaced.
§9–§15 describe the v3 changes layer by layer. The rules themselves are in
`docs/expansion_rules.md`, the floor plans in `LEVEL_DESIGN.md`, the story in `STORY.md`.

## 1. Overview

```text
┌──────────────────────── Godot 4.7 client (godot/) ─────────────────────────┐
│ Presentation: 3D castle on three storeys (CC0 KayKit), animation, lighting │
│ Builder (v3): castle_builder.gd, level_two.gd, level_three.gd,             │
│               castle_stairs.gd, level_atmosphere.gd                        │
│ Controls: third-person controller, mouse picking, click-to-walk (navmesh)  │
│ WorldInput: one router for clicks (UI > panels > camera > world target)    │
│ UI: naming screen, HUD, dialogue panel with live portrait, menus;          │
│     choice menu (Talk/Attack, vials, Seal of Truth, Heart, confirmations)  │
│ Backend autoload: launches/supervises backend, async HTTP, session token   │
│ Session autoload: read-only mirror of authoritative state → visuals        │
│ Settings autoload: input map, preferences (user://settings.cfg)            │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │ JSON state / dialogue / narration    │ JSON requests
                │                                      ▼  127.0.0.1 + X-Session-Token
┌────────────────────────── Python backend (backend/) ───────────────────────┐
│ server.py      ThreadingHTTPServer, routes, auth, parent-PID watchdog;     │
│                v3: game counter, shared swing dedupe, pending verdict      │
│ engine/        AUTHORITATIVE state, rules, invariants, saves (no AI here)  │
│ ai/workflow    LangGraph dialogue graph + interaction (turn) graph         │
│ ai/classify    router: deterministic rules → decision model → keywords;    │
│                v3: options depend on the quest phase                       │
│ ai/policy      deterministic NPC policies: intent → proposed engine action;│
│                v3: phases, phase personas, trust rule                      │
│ ai/decision    SemIf direct option scoring on the local model's logits     │
│ ai/retrieval   BM25 over content/knowledge with known_by / requires gates; │
│                v3: requires_items / requires_any / forbids                 │
│ ai/validation  guard (injection), schema, entity, leak and claim checks    │
│ ai/llm         llama-cpp-python runtime: background load, lock, timeouts   │
│ ai/narrator    area intros; epilogue = deterministic recap + LLM framing   │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │                                      │
     content/ (world.json, knowledge/*.md,       models/*.gguf (local,
     prompts/*.md, fallback_lines.json,          not in git)
     action_lines.json)
```

Separation of concerns:

| Concern | Location | Notes |
|---|---|---|
| 3D presentation & rendering | `godot/scripts/world/`, `godot/scenes/` | Level is assembled in code from modular 4 m KayKit pieces; colliders are explicit boxes (v3: convex wedges for the stairs). v3: three storeys in one scene, built by five scripts (§13.1); each storey has its own render layer, and lights reach the player only from the player's storey (§13.3). |
| Player controls & interaction | `godot/scripts/player/`, `godot/scripts/game.gd`, `godot/scripts/world/interactable.gd` | Interaction sends an *action request*; visuals change only after the backend confirms. Mouse selection casts a ray from the camera (walls block it). Click-to-walk follows a path on a `NavigationMesh` baked at runtime from the static colliders, including closed-door blockers. It is rebaked when the mirrored state opens or closes a door, so a path never leads through a door the backend has not opened. Any movement key cancels the walk. v3: the navigation mesh covers all three storeys and the stairs, and the bake runs on a worker thread (§13.6). |
| Input routing | `godot/scripts/world_input.gd`, `godot/scripts/ui/choice_menu.gd`, `godot/scripts/ui/cursors.gd` | Godot gives every event to the GUI first; what a Control takes never reaches `_unhandled_input`. WorldInput handles the remaining left clicks: ignored while a panel is open, for two frames after one closes, and while the camera turns; otherwise the first collider under the cursor decides: friendly character → talk, hostile → attack, a foe that can also be talked to before a fight → Talk/Attack menu, object → use. v3: the Hollow Knight and the Shadow offer Talk/Attack until a fight begins; the stone guardians are always hostile; a defeated or redeemed foe is friendly (`game.npc_disposition`). (v2: only the Shadow.) Hover glows and cursors use the same classification. Opening a conversation or panel cancels walks, queued clicks and swings that have not landed. |
| Combat (client side) | `godot/scripts/game.gd` (attack_npc, swings, `ENEMIES`) | A swing plays at once; 0.4 s later, if the target is still in reach (same room, line of sight), one numbered request is sent: `fight_shadow`, `fight_hollow_knight` or `fight_guardians` (v3; v2: `fight_shadow` only). All foes share one swing counter. The backend refuses a swing number it has already seen (`server.py`), and the engine applies the blow. Damage numbers, health bars and hit/death animations follow the backend's answer. |
| Doors | `godot/scripts/world/door.gd`, `CastleBuilder.doorway()` | One builder for all doorways: frame, jamb/lintel/arch colliders and a leaf whose meshes and collider hang under one moving pivot, so the collision follows the drawn leaf. Styles: hinged door, portcullis, stone seal and (v3) trapdoor; v3 also adds a cover (the tapestry over the hidden door) that rolls up as the leaf opens. A hinged leaf is hung on the wall face it opens towards. Doors move only when the mirrored state changes; the navigation mesh is rebaked when they settle. v3 has seven doors (v2: three). |
| Game mechanics & authoritative state | `backend/engine/` | Pure Python, no I/O except saves. Same code is used by the game, tests, experiments. v3 rules: §9. |
| AI orchestration | `backend/ai/workflow.py` | LangGraph `StateGraph`s. v3 changes: §12. |
| Local inference | `backend/ai/llm.py` | One `Llama` instance, a lock, deadline-based stopping. |
| Knowledge retrieval | `backend/ai/retrieval.py`, `content/knowledge/` | Deterministic, explainable BM25; filters before ranking. v3 gates: §12.1. |
| Persistence | `backend/engine/saves.py` (game state), `godot/scripts/autoload/settings.gd` (preferences) | Saves carry a checksum and are validated on load. v3: save format 3; version 2 saves are migrated (§10). |
| Validation & security | `backend/ai/validation.py`, `backend/engine/rules.py` invariants, `backend/server.py` auth | Defense in depth. |
| Testing | `tests/` (pytest), `godot/tests/` (GDScript), `eval/` (experiments), `verification/` (Dafny) | v3 adds `tests/test_expansion_*.py`, `tests/test_eval_datasets.py`, `godot/tests/test_levels.gd` and `eval/run_eval_v3.py`. |

## 2. Why the state lives in Python

The starter kept state in GDScript; the HW7 project kept it in Python. The
final design makes the **Python engine authoritative** because (1) the HW7
rules, LangGraph workflow and tests are reused directly; (2) the AI pipeline
must validate proposals against the *same* state it reads, atomically, under
one lock; (3) experiments and end-to-end tests can drive the real game logic
without a renderer. Godot is a thin, optimistic-free client: it never mutates
gameplay facts locally, it only renders the state the backend returns. Local
HTTP latency for deterministic actions is ~1–3 ms, far below a frame budget,
and every request is asynchronous (`HTTPRequest`), so the frame loop never
waits on the backend or the model.

## 3. Dialogue data flow (one player utterance)

```text
POST /dialogue {npc, text}
  └─ dialogue graph (LangGraph)
     1 guard          strip special tokens/control chars, cap length, detect injection patterns
     2 classify       router: regex rules ─┬─ hit → intent (route=rules)
                                           └─ miss → decision model (SemIf option logits over
                                                     this NPC's allowed intents; v3: the options of
                                                     this quest phase, at most 16) ── unavailable →
                                                     keyword classifier
                                     consequential intent (steal/attack/offer_peace/threaten;
                                     v3 also forgive_aldric/condemn_aldric/enlist_aldric):
                                       p < 0.5, or SemIf yes/no confirmation p(yes) < 0.5
                                       (v3: or the confirmation could not be asked) → downgraded
     3 retrieve       BM25 top-k over chunks visible to this NPC at this progression state
                      (v3: also items held, alternative flags and hiding flags)
     4 propose        NPC policy(intent, state, retrieved ids [, SemIf judgement]) → candidate action or none
     5 validate act   allowlist for this NPC + engine preconditions (engine.check)
     6 apply          engine.apply under the state lock → authoritative outcome event
                      v3: a verdict on Sir Aldric is not applied here; it goes back as a "confirm"
                      object and is applied by POST /confirm once the player accepts (§11)
     7 select model   template (manipulation / off-topic refusal; v3: the question of a pending verdict)
                      | llm | fallback (model not ready; greetings and farewells fall back to their fixed lines)
     8 generate       no action applied: persona + knowledge + state + outcome + history + rules
                      action applied: fixed action sentence (action_lines.json) + ONE model sentence
                      (no persona/goals); grammar-constrained JSON {"line", "emotion"}; deadline stop
                      prompt_set "v3" (the game since v3): npc_dialogue.v4 / npc_action_followup.v3 for
                      every player, with the phase line and the phase's persona (§12.4, §12.6)
                      prompt_set "v2" (v2 behaviour): npc_dialogue.v2 (v3 = v2 + the player's chosen name
                      as delimited data, used only for a custom name) / npc_action_followup.v1 (v2 adds
                      the chosen name)
     9 validate out   schema, length, speaker, unknown entities, secret leaks, false claims;
                      v3: false claims also cover the fragments, doors, seals and the end of the curse;
                      the follow-up must not take the action back; Sir Aldric must not ask for a
                      verdict already given (§12.5);
                      on action turns these run on the model's follow-up alone (+ empty / repeats the
                      fixed sentence; secrets also on the whole line);
                      if an action was applied: SemIf yes/no "does the line agree with it?" (p(yes) ≥ 0.5)
    10 retry/fallback one regeneration with feedback, then deterministic fallback line
    11 finalize       append to NPC memory; return line, emotion, applied action, confirm (v3), state, trace
```

Interactions (doors, chest, braziers, combat, potion, area changes; v3 also the
fragments, the vials, the seals, the oath, the souls and the Heart) use the
smaller **turn graph** inherited from HW7: `validate → apply_rules → narrate →
END`, where `narrate` is deterministic event text (LLM narration is reserved for
area intros and the epilogue so the interaction loop stays instant).

The **epilogue** (`narrator.epilogue`) is a deterministic recap of the player's
choices (`narrator.recap`: facts from state flags, notes, inventory and the foes'
HP (v2: the Shadow's); order and counts from the history only where it is complete)
between a model-written opening and closing sentence. v2 used prompt `narrator_epilogue.v3`
for three endings. v3 uses `narrator_epilogue.v4` for four endings (the Dawn of
Redemption, Victory at a Cost, the Eternal Guardian, Defeat), with one statement of how
things stand at the end and one rule set per ending; the record also covers the
fragments, the Hollow Knight, the verdict, the guardians, the lost souls, the seals and
every blow against every foe. `prompt_set "v2"` (or `epilogue_version` 2 or 3) selects
the older prompts; the Eternal Guardian ending always uses v4. The prompt leaves out lore
facts with "still", "remains", "to this day" or "now" (a keyword filter) for the
non-defeat endings (v2: peaceful and combat; v3 adds the Eternal Guardian). The framing
is rejected, and a scripted one used, if it retells the record, names another character,
or contradicts the record or the ending (including claims that the Shadow still guards
after it was freed or destroyed).

The **player's name** is chosen on the naming screen, checked by `POST /check_name`, and
sent with `POST /new_game`. The backend normalises and validates it (`engine/names.py`,
plus the injection guard) and keeps it in `GameState.player_name`, which is saved with the
game. In v2, prompts received it only through the name-aware versions above, and a
default-name game used the earlier prompts unchanged; that rule still holds under
`prompt_set "v2"`. v3: the game's prompts are one file per kind for every player, and the
name is an optional line of delimited data (empty for the default name).

## 4. Model routing policy

| Operation | Handler | Why |
|---|---|---|
| Movement, collisions, animation, mouse picking, path finding | Godot | Real-time, deterministic |
| Door/chest/puzzle/combat/potion; v3: fragments, vials, seals, the oath, the souls, the Heart | Engine rules | Must be exact and verifiable |
| v3: vial, the Seal of Truth's answer, the Heart of Dawn (destroy, take up the vigil) | Client menus → engine actions; the vigil is asked twice | Choices with consequences are explicit (SPEC U2); no model involved |
| Injection / manipulation refusal, off-topic refusal | Templates | Reliable and instant; such turns never reach the model |
| Greeting, farewell | Generative LLM, with the fixed line as fallback | The reply can answer what was said and use the player's name; until the change the template was used (still selectable with `scripted_social`) |
| Intent classification, "is this request respectful?" | SemIf decision model (1 forward pass, no sampling) | Bounded output space; cheaper and more controllable than generation. v3: the options depend on the quest phase |
| v3: a verdict on Sir Aldric (forgive, condemn, enlist) | SemIf decision + yes/no confirmation, then the player's confirmation in the client, then the engine | Irreversible; neither the model nor a keyword match alone may decide it |
| Free-form NPC line, area intro | Generative LLM | Needs language generation |
| What an NPC action did; what the player did in the game (epilogue recap) | Deterministic sentences from the engine outcome / history | Must be true; measured: the LLM contradicted applied actions and invented events (EVALUATION.md §6.4–6.6) |
| Flavour around those facts (one follow-up sentence; epilogue opening and closing) | Generative LLM, checked | Variety without authority over facts |
| Any AI step when the model is loading / failed / timed out | Keyword classifier + fallback lines | Game remains completable |

## 5. Process lifecycle

* Dev: Godot runs `.venv/bin/python backend/server.py --root <repo>`.
* Export: Godot runs `MysteriousCastle.app/Contents/Resources/backend/castle_backend`.
* Godot passes `--port`, `--token` (random per launch), `--parent-pid`, `--data-dir`
  (`user://` globalized). The backend exits if the parent process disappears.
* Model search order: `--model` arg → `$MC_MODEL_PATH` → `<app>/Contents/Resources/models/`
  → `~/Library/Application Support/MysteriousCastle/models/` → `<repo>/models/`.
* On quit Godot calls `POST /shutdown` and then kills the PID if still alive.

## 6. Key design decisions (summary; details in DEVELOPMENT_LOG.md)

1. Godot 4 kept (starter existed, good macOS export, GDScript is enough).
2. Backend authoritative (see §2).
3. SemIf re-implemented in-process instead of the HW7 CLI subprocess (8 s per
   decision in HW7 because the model reloaded each call).
4. llama-cpp-python in-process instead of a separate `llama-server`: one model
   instance serves both decision scoring (needs raw logits) and generation.
5. BM25 retrieval first; embedding retrieval considered optional (see EVALUATION.md).
6. Forward+ renderer (Metal) instead of the starter's Compatibility renderer
   for lighting quality; all target Macs (Apple Silicon) support Metal.
7. Level assembled in code (`castle_builder.gd`) from modular CC0 pieces with explicit
   box colliders, so the castle is reproducible, diffable and testable headless
   (`godot/tests/test_client.gd` builds it and checks regions and blockers; v3:
   `godot/tests/test_levels.gd` checks the three storeys). Ceilings, beams and arches are
   on their own physics layer (3), which the player and the camera's spring arm collide
   with but mouse picking and the navigation bake ignore.
8. v3: one rules contract (`docs/expansion_rules.md`) for the engine, the Dafny model, the
   dialogue policies and the client. The engine keeps the v2 mechanism (`_pre_`/`_do_`
   handlers, invariants, rollback); the expansion adds handlers, invariants and state, not
   a new mechanism.
9. v3: the three storeys are one continuous scene with no loading. Each storey is built
   under its own node and render layer, so light cull masks keep each storey's light on
   that storey (§13.3).
10. v3: an irreversible dialogue outcome (a verdict on Sir Aldric) is held by the server
    as a pending confirmation with a random id and applied only after the player accepts
    it in the client (§11). The engine re-checks its preconditions when it is applied.
11. v3: the expansion's prompts are new files (`npc_dialogue.v4`, `npc_action_followup.v3`,
    `narrator_area_intro.v3`, `narrator_epilogue.v4`); the evaluated v1–v3 files are
    unchanged and selectable with `prompt_set "v2"`.

## 7. Packaging

```text
build/MysteriousCastle.app/Contents/
  MacOS/Mysterious Castle            Godot 4.7.2 universal release template + exported .pck
  Resources/backend/castle_backend   PyInstaller onedir: Python 3.13, llama-cpp-python (Metal),
                                     LangGraph, pydantic, content/ (world, knowledge, prompts)
  Resources/models/*.gguf            Qwen3.5-4B Q4_K_M (embedded so play is fully offline)
  Resources/ASSET_CREDITS.md
```

`tools/build_backend.sh` freezes and smoke-tests the backend (`/health`, `/new_game`,
`/shutdown` with `--no-model`). `tools/build_app.sh` exports, embeds, ad-hoc signs the
whole bundle and verifies the signature. Player data (saves, settings, logs, autoplay
screenshots) lives in `~/Library/Application Support/MysteriousCastle/` (Godot custom
user dir), never inside the bundle. v3 changes nothing here; `tools/offline_test.sh` now
launches the app once per autoplay route (peaceful, combat, vigil).

## 8. Assurance layers

| Layer | Artefact | Guarantees |
|---|---|---|
| Formal model | `verification/GameRules.dfy` | Proved for all states and actions of the model: invariant preservation, transition safety, NPC authority, absorbing endings and ending conditions, winnability. v3: the model covers the three-level rules, and winnability is proved for the three victories (peaceful, combat, vigil routes); v2 proved it for two (§14) |
| Model ↔ code link | `tests/test_dafny_differential.py` | Engine and compiled Dafny model agree step by step on the three routes, seeded random sequences from route prefixes, valid-biased random walks, a defeat run and the second-potion case; the model's world tables and constants are checked against `content/world.json`, `rules.py` and `state.py` (tested, not proved). (v2: 400 random sequences and both routes) |
| Engine | `tests/test_engine.py` (incl. hypothesis), `tests/test_saves.py`; v3: `tests/test_expansion_rules.py`, `tests/test_expansion_fixes_engine.py` | Preconditions, rollback, duplicate rewards, save validation; v3: every rule of the contract, every invariant, the v2 save migration, requests that outlive their game |
| AI pipeline | `tests/test_workflow.py`, `tests/test_validation.py`, `tests/test_retrieval_prompts.py` (scripted fake LLM); v3: `tests/test_expansion_ai.py`, `tests/test_expansion_fixes_ai.py`, `tests/test_expansion_polish_ai.py`, `tests/test_expansion_final_fixes.py` | Every node, retry/fallback path, injection, leak and claim handling; v3: phase-dependent intents, the new policies, the verdict confirmation, the new output checks |
| Server | `tests/test_server.py`; v3: `tests/test_expansion_ai_server.py` | Loopback bind, token auth, body limits, full playthrough over HTTP, save/load; v3: `POST /confirm` |
| Client | `godot/tests/*.gd`, `godot/scripts/autoplay.gd` | Scripts load; world/regions/UI; full playthrough through real input paths with the real model. v3: `test_levels.gd` (storeys, regions, doors against `world.json`, crossings, stairs, navigation); autoplay routes `--route=peaceful`, `combat`, `vigil` |
| Deployment | `tools/offline_test.sh` | Exported app completes the game with all non-loopback network denied (v3: once per route) |
| Behaviour of the model | `eval/run_eval.py` (E1–E7, v2 world); v3: `eval/run_eval_v3.py` (E8–E11) | Measured accuracy, leak/hallucination rates, validation effect, latency (EVALUATION.md). E1–E7 reproduce only at the commits they were recorded at (`RECORDED_AT` in `eval/run_eval.py`); E8–E11 are EVALUATION.md §6.9–§6.12 |

## 9. Engine (v3)

### 9.1 Levels, locations and doors

`content/world.json` (version 3) has `levels` (1 "Ground Floor", "The Silent Kingdom",
floor 0; 2 "Upper Floor", "The Forgotten Truth", floor 9; 3 "Underground", "The Heart of
Darkness", floor −9), eighteen locations, each with its `level`, and seven doors. A door
has `between`, `flag` and `open_from` (the sides it opens from), and may have
`requires_items`, a `condition` and a `voice` line. A condition is a name in
`rules.DOOR_CONDITIONS`; an unknown name never opens. `_pre_open_door` checks, in this
order: the door is here (`wrong_location`), it is shut (`already_done`), the side
(`wrong_side`), the items (`missing_item`), the condition (`locked`). Doors never close.

| Door | Flag | Opens from | Needs |
|---|---|---|---|
| `courtyard_gate` | `gate_open` | either side | `iron_key` (v2) |
| `library_door` | `library_open` | either side | `brass_key` (v2) |
| `stair_seal` | `stair_open` | either side | `magical_rune`; the effects carry the Shadow's voice line (`voice`, `voice_speaker`). Replaces v2's `crypt_seal` / `crypt_open` |
| `hidden_door` | `hidden_open` | `throne_room` | the three fragments and the condition `aldric_verdict` |
| `chapel_trapdoor` | `shortcut_open` | `catacombs` | nothing (a lever) |
| `prison_gate` | `prison_open` | `guardians_hall` | the condition `guardians_overcome` |
| `heart_door` | `heart_open` | `crypt` | the condition `shadow_defeated_or_truth_and_courage` |

`LOCATION_REQUIRES` lists, per location, the door flags every path from the start
crosses. The reachability invariants use it (§9.4).

### 9.2 Action sets

| Set | Contents | v3 additions |
|---|---|---|
| `NPC_ACTIONS` (action → owning NPC) | 16 actions | `aldric_confesses`, `forgive_aldric`, `condemn_aldric`, `enlist_aldric` (aldric); `reveal_passage` (tomas); `hollow_knight_remembers`, `fight_hollow_knight` (hollow_knight); `acknowledge_sacrifice` (shadow). v2 had 8 |
| `WORLD_ACTIONS` (the player) | 22 actions | `search_desk`, `use_reagent`, `search_shelf`, `view_memory`, `fight_hollow_knight`, `take_decree`, `fight_guardians`, `recite_oath`, `remember_souls`, `activate_seal`, `destroy_heart`, `take_up_vigil`. v2 had 10 |
| `COMBAT_ACTIONS` | `fight_shadow`, `fight_hollow_knight`, `fight_guardians` | new: the actions that carry a swing number (§11) |

`fight_shadow` and `fight_hollow_knight` are in both sets: the player strikes directly,
and the foe's dialogue may apply the blow on an attack intent. `POST /action` accepts only
`WORLD_ACTIONS`; NPC actions come only from the dialogue workflow, with the NPC as actor.

### 9.3 Engine.apply

`Engine.apply(action, args, actor)` is the v2 mechanism; v3 adds handlers to it. Under
`Engine.lock` (an `RLock`):

1. An action that is not a string in `ALL_ACTIONS` → `unknown_action`.
2. The player may use only `WORLD_ACTIONS` (`not_player_action`); an NPC only the
   actions it owns in `NPC_ACTIONS` (`not_allowed_for_actor`).
3. `_precondition`: any action after an ending → `game_over`; then `_pre_<action>`,
   looked up by name, raises `Rejected(reason, message)`.
4. `_do_<action>` changes a deep copy of the state and returns `(message, effects)`.
5. `_finish`: health 0 → `defeat`. v3: this is the only ending decided here; the other
   three are set by their actions (`negotiate_shadow`, `destroy_heart`,
   `take_up_vigil`). (v2: the Shadow at 0 HP also ended the game here.)
6. `turn + 1`; a history entry `{turn, action, args, event}`, trimmed to 200.
7. `check_invariants(after)` and `check_transition(before, after)`. Any violation → the
   copy is dropped (rollback) and the outcome is refused with reason
   `invariant_violation` and `effects.violations`. Otherwise the copy becomes the state.

`Engine.check` runs step 3 only (used by the `validate_action` node and the turn graph).
Ids that are not strings or not registered are refused with `invalid_argument`.

### 9.4 Invariants

v3 adds to the v2 invariants (`check_invariants`):

* bounds: `knight_hp` in [0, 60], `guardians_hp` in [0, 40];
* reachability: the current location and every `visited_<location>` flag need the door
  flags of `LOCATION_REQUIRES`;
* a foe is wounded only where it stands (`visited_crypt`, `visited_throne_room`,
  `visited_guardians_hall`);
* doors: each open flag only under its rule; `shortcut_open` needs `visited_catacombs`;
* item sources: the journal, the crystal and the decree are held exactly when their
  source flag is set (`desk_searched`, `crystal_awakened`, `decree_taken`); the potion
  comes from the chest or the shelf; the desk needs the portrait; the decree needs the
  Hollow Knight defeated or redeemed;
* story: a redeemed knight is alive, and his redemption needs his name and the memory;
  `guardians_overcome` ⇔ (`guardians_hp` 0 or `oath_recited`); the oath needs
  `knows_guard_oath`; at most one verdict, only after the confession, the confession only
  with the three fragments; `aldric_enlisted` → `knows_guard_oath`; the memory needs the
  crystal; `corvin_understood` needs the memory; each seal only under its conditions;
  `souls_remembered` needs `knows_lost_names`;
* endings: `peaceful_victory` needs all seals, the rune taken and spent and the Shadow
  alive; `combat_victory` ⇔ `heart_destroyed`, and needs the Shadow at 0; `eternal_guardian`
  ⇔ `vigil_taken`, and needs the Seals of Truth and Courage, `corvin_understood` and the
  Shadow alive; health 0 ⇔ `defeat` (v2).

Removed: v2's rule that a fallen Shadow is a combat victory. `check_transition` adds: the
Hollow Knight and the guardians never heal; no duplicate reward for the fragments, and
the potion once per source; the fragments are never removed.

### 9.5 Evidence, verdicts and seals

* **Evidence.** `EVIDENCE = (isolde_journal, memory_crystal, royal_decree)`, and
  `has_evidence(s)` is true when all three are held. Sources: `search_desk` (needs
  `read_portrait`), `use_reagent {vial}` (the silver vial; another vial costs 10 HP and
  may be retried), `take_decree` (the Hollow Knight at 0 HP or redeemed). The journal and
  the decree are readable anywhere once held (`read_book`); `view_memory` at the pedestal
  needs the crystal.
* **Verdicts.** `VERDICTS` maps `aldric_forgiven` / `aldric_condemned` / `aldric_enlisted`
  to forgiven / condemned / enlisted, and `verdict(s)` returns the one given or None. The
  three verdict actions share `_pre_verdict`: at the castle gate, after
  `aldric_confessed`, no verdict yet. `enlist_aldric` also sets `knows_guard_oath`.
  `mercy_shown(s)` (the knight redeemed, or Aldric forgiven or enlisted) feeds the Seal
  of Mercy; `mercy_impossible(s)` lets the objective move on when no mercy can be shown.
* **Seals.** `SEALS = (truth, courage, mercy)`, each at its room (`SEAL_LOCATIONS`).
  `activate_seal {seal, answer}`: truth needs the fragments, `memory_seen` and the answer
  `council` (of `TRUTH_CHOICES` corvin / council / aldric; a wrong answer is refused with
  `wrong_answer` and no damage); courage needs `guardians_overcome`; mercy needs
  `souls_remembered`, `corvin_understood` and `mercy_shown`, and the refusal names what
  is missing.

### 9.6 The three fights and the enemies view

| Foe | Action | Where | HP | Strikes back | At 0 HP |
|---|---|---|---|---|---|
| The Shadow | `fight_shadow` | `crypt` | 60 | 15 while it stands | v3: ends nothing; it satisfies the heart door's condition and enables `destroy_heart`. (v2: combat victory) |
| The Hollow Knight | `fight_hollow_knight` | `throne_room` | 60 | 12 while he stands | the decree is unguarded. Refused with `not_needed` once he is redeemed |
| The stone guardians | `fight_guardians` | `guardians_hall` | 40, shared | 10 while they stand | sets `guardians_overcome` |

The player deals 20 per blow. The effects carry `enemy`, `enemy_delta`, `health_delta`,
the foe's own delta and, on the last blow, `defeated`. `Engine.view()` has `enemies`:
`{hollow_knight, guardians, shadow}`, each `{hp, max_hp, status}`. The status is
`redeemed` (the knight remembered; the guardians overcome by the oath; the Shadow at
peace or in the vigil, i.e. the ending is `peaceful_victory` or `eternal_guardian`),
else `defeated` (0 HP), `fighting` (hurt) or `dormant`. The client's dispositions and the
HUD's boss bar read it.

### 9.7 Quests, stages and the journal

`STAGES` has 17 ids in order. `QUESTS` groups them into three chains with their level:

| Quest | Level | Steps |
|---|---|---|
| `sealed_staircase` "The Sealed Staircase" | 1 | `speak_with_knight`, `open_gate`, `find_library_key`, `read_accounts`, `solve_braziers`, `take_rune`, `open_stair` |
| `fragments_of_truth` "The Three Fragments of Truth" | 2 | `find_journal`, `find_crystal`, `find_decree`, `confront_aldric`, `open_hidden_stair` |
| `eternal_curse` "Breaking the Eternal Curse" | 3 | `seal_truth`, `seal_courage`, `seal_mercy`, `face_shadow`, `ended` |

(v2: eight stages in one chain, from `speak_with_knight` to `confront_shadow` and
`ended`.) A step is done when its fact holds (`_STEP_DONE`). The current stage is the
first step not passed (`_STEP_PASSED`): optional steps pass once the player has gone
beyond them (the accounts once the stair is open, the memory once the decree is taken,
the seals once the Shadow has fallen, the Seal of Mercy once no mercy is possible), and
`face_shadow` stays current until an ending. `objective(s)` is the stage's text with a
hint from the state.

New view fields: `level`, `level_name`, `level_title`; `knight_hp`, `knight_max_hp`,
`guardians_hp`, `guardians_max_hp`; `enemies`; `seals` (three booleans); `verdict`;
`evidence` (the fragments held); `quests` (`[{id, title, level, steps: [{id, text, done}],
done, active}]`); inventory entries gain `evidence` and `readable`; journal entries keep
the v2 shape `{id, text, done}` and gain `quest`. New effect keys include `level` (on
`enter_area`), `voice` and `voice_speaker`, `memory` with `title` and `text` (`view_memory`;
`read_book` had title and text in v2), `reagent`, `seal`, `verdict`, `missing`, and `enemy`,
`enemy_delta`, `defeated`, `knight_delta`, `guardians_delta`; `ending` (v2: negotiate_shadow)
now also comes from `destroy_heart` and `take_up_vigil`.

## 10. Saves (v3)

`SAVE_VERSION` is 3 (v2: 2). `MIGRATABLE_VERSIONS = (2,)`: a version 2 save is migrated
on load, after its checksum is verified and before the strict schema check
(`migrate_v2_state`):

* the state must have the v2 keys and exactly the v2 flags (`V2_STATE_KEYS`, `V2_FLAGS`);
* every new flag is False; `knight_hp` 60, `guardians_hp` 40;
* `crypt_open` → `stair_open`; `visited_crypt` → `visited_east_stair`, and
  `visited_crypt` becomes False;
* a player in the old crypt is moved to `east_stair`;
* a Shadow wounded in the old crypt is whole again (60 HP); a fallen one (0) stays, and the
  invariants then refuse the save;
* the ending ids are unchanged.

The migrated state goes through `GameState.from_dict` and `check_invariants` like any
other. If it violates an invariant, the load is refused with a reason that names the
save's version. v3 also checks the shape of every history entry (exactly
`{turn, action, args, event}`, a known action, a bounded event).

`list_saves(data_dir, world)` reports per slot `version`, `compatible`, `migrates`,
`problem` (when it cannot be loaded) and `location_name`, after a full validation.

## 11. Server (v3)

Routes: v2's routes plus `POST /confirm`. `/action` accepts only `WORLD_ACTIONS`.

**The game counter.** `server.GameEngine` extends `Engine` with a counter `game`, raised by
every new game and every load (`replace_state`). `this_game()` binds a request to the
current game in a `contextvars.ContextVar` (`castle_bound_game`, holding the engine and the
game number). Inside it, `apply` returns an outcome refused with reason `game_changed`
once the game was replaced, and `remember` writes no memory. `/action`, `/dialogue` and
`/confirm` are bound. A dialogue turn checks its game under the engine lock before it
starts and before it stores a pending verdict. A request that outlived its game is
answered with `ok: false` and reason `game_changed`, and nothing of it is kept. `/talk` is not
bound (it does no model work).

**The shared swing dedupe.** A request for any of `COMBAT_ACTIONS` may carry
`args.swing`. The server removes it before the engine sees the args. A value that is not
a whole number in 1 … 1 000 000 → `bad_swing`. Under the engine lock and `swing_lock`: a
request whose game was replaced → `game_changed`; a number at or below `last_swing` →
`duplicate_swing`; otherwise it becomes `last_swing`. There is one counter for the three
foes; a new game and a load reset it. (v2: `fight_shadow` only.)

**The pending verdict.** `Backend.pending_confirm` holds at most one verdict per game. A
`/dialogue` turn whose result has a `confirm` object stores it (only if its game is still
current). Any `/action`, `/talk`, `/dialogue`, new game or load clears it. The confirm
object, built by `workflow.run_dialogue` from `CONFIRM_ACTIONS`:

```text
confirm = {id: secrets.token_urlsafe(12), npc, action, args, question, accept, decline}
  e.g. {"action": "forgive_aldric", "question": "Forgive Sir Aldric?",
        "accept": "Forgive him", "decline": "Not yet", ...}
```

`POST /confirm {id, accept}`: `accept` must be a boolean (else `invalid_request`); the id
is compared with `hmac.compare_digest` (no pending verdict, or another id →
`no_pending`, and a pending verdict stays). A matching id clears it. On accept,
`workflow.resolve_confirmation` applies the stored action with the NPC as actor (the
engine re-checks every precondition) and answers with the deterministic action sentence
(or a fixed line, e.g. for a refusal); that line goes into the NPC's memory. On decline
nothing changes, not even the memory, and the line is `confirm_declined`. The reply has
the shape of a `/dialogue` reply.

**Config keys.** `workflow.DEFAULT_CONFIG` adds `prompt_set` (`"v3"`, the game's prompts;
`"v2"`, the prompt files and history format the v2 evaluations measured, with `world.json`'s
persona texts as they are (no phase persona); the v2 world itself is not restored (§12.6))
and `confirm_verdicts` (True; False applies a verdict inside the dialogue turn). The
backend merges its `config` over `DEFAULT_CONFIG`; `/diagnostics` shows it, and
`/settings` changes only `use_llm`.

`/talk` greets with the line of the NPC's phase (§12.4).

## 12. AI (v3)

### 12.1 Retrieval gates

A knowledge document's front matter decides who may see it and when. The checks run
before ranking (`retrieval.is_visible`):

| Key | Meaning | Since |
|---|---|---|
| `known_by` | NPC ids, or `all`; the narrator sees every document | v2 |
| `requires` | every flag set | v2 |
| `secret_patterns` | regexes; a pattern of a hidden document in a line is a `secret_leak`. v3: a pattern that a visible document also has is not hidden (the same fact gated differently for another character) | v2 |
| `requires_items` | every item held (e.g. the three fragments) | v3 |
| `requires_any` | at least one of these flags | v3 |
| `forbids` | any of these flags hides the document (e.g. the Hollow Knight's old orders once he is redeemed) | v3 |

Retrieval runs before the NPC action. The generation step keeps only the retrieved
chunks that are still visible after it, so a document the action hid is not used.

Two things the gates do not cover (measured in EVALUATION.md §6.11.1):
* **The character sheets.** The dialogue prompt includes the NPC's `persona`, `goals` and
  `speech_style` from `content/world.json` (`policy.persona_of`). Retrieval does not gate
  them, and some carry gated content. The Hollow Knight's sheet says he was once the captain
  of the guard who went down with Corvin, which `hollow_knight_self` gates until he is
  redeemed; only his name stays gated. The Shadow's sheet says he begged the royal council to
  stop their ritual, which `shadow_council` gates behind `memory_seen`.
* **Shared patterns.** `Retriever.hidden_secret_patterns` drops every secret pattern that a
  visible document also has. So a leak that uses a shared name is not detected, and neither
  is a paraphrase that no pattern matches. In the E10 audit, Tomas called the knight
  "Sir Gareth" before any document visible to him linked the two. `\bgareth\b` is a pattern
  of the visible `guard_captain`, so the line passed.

### 12.2 Phase-dependent allowed intents

`classify.allowed_intents(world, npc, state)` starts from the NPC's `allowed_intents` in
`world.json` and changes them by phase:

| NPC | Added | Dropped |
|---|---|---|
| Sir Aldric | `ask_evidence` with any fragment held; before the confession, with any fragment held or the stair seal open: `present_evidence`, `accuse`; after the confession and before a verdict: `forgive_aldric`, `condemn_aldric`, `enlist_aldric` | `steal` once the iron key is held |
| Old Tomas, Archivist Elowen | `ask_evidence`, `present_evidence` with any fragment held | — |
| The Hollow Knight | — | `attack`, `remind_name`, `offer_peace` once he is redeemed or at 0 HP |
| The Shadow | `ask_evidence`, `present_evidence` with any fragment held | `attack`, `offer_peace`, `acknowledge_sacrifice` at 0 HP |

Added options go before `off_topic` and `manipulation`. More than 16 options (the SemIf
letters A–P) raises an error. Without a state the base set is returned (the v2
behaviour). On the keyword route, the verdict patterns come before `offer_peace`, so
"I forgive you" is a verdict for Sir Aldric and an offer of peace for the Shadow; and
`done_intents` tests last an option whose action is already done.

### 12.3 Consequential intents and the confirmation

`CONSEQUENTIAL = {steal, attack, offer_peace, threaten, forgive_aldric, condemn_aldric,
enlist_aldric}` (v2: the first four). On the decision-model route such an intent needs
p ≥ 0.5 in the first decision and p(yes) ≥ 0.5 in a second SemIf yes/no decision
(`intent_confirm.v1`). For the verdicts the yes/no question uses plain descriptions of the
act (`CONFIRM_DESCRIPTIONS`). A confirmation that could not be asked counts as a no.
Otherwise the intent is downgraded to the keyword result, or to `small_talk` if that is
consequential too. On the keyword route (no model) a match of an intent in `NEGATABLE`
(every consequential intent except `enlist_aldric`, which may be a question) counts only
if its clause does not negate it or ask about it (`_is_act`: "I will not fight you", "How
can I set you free?"). A verdict also needs the player's confirmation in the client
(§11), on either route, while `confirm_verdicts` is on.

### 12.4 Policies: phases, personas and the trust rule

New proposals (`policy.propose`):

* Sir Aldric: `present_evidence`, `accuse` or `ask_evidence` → `aldric_confesses` when all
  three fragments are held; with part of the proof an accusation gets the outcome
  `needs_evidence` and no action. A verdict intent proposes the action of the same name.
* Old Tomas: while the player holds the decree (and before his hint), an evidence intent or
  a question about the stair, the throne or his father → `reveal_passage`. Without the decree, asking for the secret
  outright also proposes it, and the engine refuses it (`needs_evidence`).
* The Hollow Knight: `remind_name` or `offer_peace` → `hollow_knight_remembers` (the engine
  decides: his name and the memory are needed); `attack` → `fight_hollow_knight`.
* The Shadow: `acknowledge_sacrifice`, or `present_evidence` that names the memory →
  `acknowledge_sacrifice`; `offer_peace` → `negotiate_shadow`; `attack` → `fight_shadow`.

A refusal by the engine gets an honest outcome text (`NEEDS_EVIDENCE_TEXT` per NPC), never
a claim of success.

**Phases.** `phase_of(npc, state)` is what is settled for good: Sir Aldric `confessed`,
`forgiven`, `condemned` or `enlisted`; the Hollow Knight `redeemed` or `fallen`; None
otherwise. The phase is used three ways:

* `PHASE_TEXT` becomes the phase line of `npc_dialogue.v4` and `npc_action_followup.v3`,
  so it stays known after the turn has left the six-turn history. The Shadow's line also
  says which seals burn (`seals_text`).
* `PHASE_PERSONA` replaces the redeemed Hollow Knight's persona, speaking style and goals
  in the prompts (prompt set v3 only).
* The fixed lines have phase variants (`"<key>:<phase>"` in `content/fallback_lines.json`),
  used by templates, fallbacks and the `/talk` greeting.

**The trust rule.** For the outcomes in `TRUSTING_OUTCOMES` (the iron key, an accepted
apology, Aldric enlisted, the three hints, Corvin's acknowledgement and the peace),
`npc_action_followup.v3` gets rule 6 (`workflow.TRUST_RULE`): the follow-up must show the
trust and not doubt, test or refuse the player.

### 12.5 Output validation

The v2 checks stay (schema, length, speaker, unknown entities, secret leaks, give claims,
meta leaks, the SemIf consistency check). v3 adds or extends:

| Check | Problem | What it catches |
|---|---|---|
| `GIVE_CLAIM` (extended) | `false_claim` | giving a fragment (the journal or "diary", the crystal, the decree) as well as a key, the rune or the potion; perfect and progressive forms, "belongs to you". A negated "take" ("None shall take the decree") is not a gift |
| `STATE_CLAIMS` | `false_claim` | the speaker opening a door, lighting a seal or ending the curse, unless this turn's outcome did (`door`, `seal`, `ending`) |
| `DOOR_STATIVES`, `SEAL_STATIVES` | `false_claim` | "the hidden door stands open", "the Seal of Courage burns" while that flag is not set |
| `contradicts_outcome` (`OUTCOME_CONTRADICTIONS`) | `contradicts_outcome` | a follow-up that takes the action back: doubts after the key or an accepted apology; the Shadow denying that he is Corvin after the peace or the acknowledgement |
| `asks_for_judgement` | `asks_for_judgement` | Sir Aldric asking for a verdict that is already given |
| `_repeats` (extended) | `repeats_action_sentence` | a follow-up that names again every key noun (two or more) of the action sentence's variants |
| `unknown_entities` (extended) | `unknown_entity` | invented names built from registered parts ("Hollow Lord"; `STRICT_PARTS`); the player's name is accepted without accents and after a form of address (`HONORIFICS`) |
| speaker label | `wrong_speaker` | "The Hollow Knight:" and "The Shadow:" labels (`ARTICLE_NAMES`, `own_labels`) |

`workflow.allowed_claims(outcome, state)` lists what a line may state: the acts of this
turn, and from the state the doors that stand open, the seals that burn and an ending
that has happened. Conditions and wishes ("until the curse is lifted") are not claims.
Remembered player turns in the `npc_dialogue.v4` history are escaped like the current
one (`escape_untrusted`: delimiters, chat tokens, control characters), and a turn the game
refused is not repeated to the model.

### 12.6 Prompt versions

| Kind | `prompt_set "v3"` (the game) | `prompt_set "v2"` (as v2 measured) |
|---|---|---|
| NPC line | `npc_dialogue.v4`, every player | `npc_dialogue.v2`; `v3` with a chosen name |
| Action follow-up | `npc_action_followup.v3`, every player | `npc_action_followup.v1`; `v2` with a chosen name |
| Area intro | `narrator_area_intro.v3` (names the storey) | `narrator_area_intro.v1`; `v2` with a chosen name |
| Epilogue framing | `narrator_epilogue.v4` (four endings) | `narrator_epilogue.v3`; `epilogue_version` 2 or 3 selects one; the Eternal Guardian always v4 |

The decision prompts are unchanged (`decision_semif_direct.v1`, `intent_criterion.v1`,
`intent_confirm.v1`, `respect_criterion.v1`, `outcome_consistency.v1`). `prompt_set "v2"`
restores prompts, not the v2 world, so E1–E7 still reproduce only at their commits (§8).

## 13. Godot client (v3)

### 13.1 The builder split

| Script | Builds |
|---|---|
| `castle_builder.gd` (`CastleBuilder`) | Level I (gate, barracks, courtyard, library, chapel), the shared helpers (pieces, colliders, `doorway()`, `archway()`, ceilings, lights), regions, characters, door interactables |
| `level_two.gd` (`LevelTwo`) | Level II: galleries, royal hall, bedchamber, alchemy laboratory, hall of memories, throne room |
| `level_three.gd` (`LevelThree`) | Level III: catacombs, chamber of lost souls, hall of guardians, Corvin's prison, the Heart chamber |
| `castle_stairs.gd` (`CastleStairs`) | the Eastern Staircase (I → II), the Hidden Staircase (II → III), the chapel stair (III → I) |
| `level_atmosphere.gd` (`LevelAtmosphere`) | ambient light and fog per storey, blended over 1.2 s when the camera changes storey; it acts only then, so an ending effect on one storey is not undone |

`CastleBuilder.build(root, with_npcs, levels)` builds each storey under its own node
(`Level1`, `Level2`, `Level3`), then each stair tower (`EastStair`, `HiddenStair`,
`ChapelStair`). The title screen builds Level I only.

### 13.2 Regions and storeys

`REGION_TABLE` gives each of the eighteen locations its storey, rectangles, floor and
height; floors are 0 (Level I), 9 (Level II) and −9 (Level III) (`FLOORS`; 8 m of walls
and a 1 m slab per storey). `region_at(p)` matches a point whose y is in
[floor − 0.5, floor + height − 0.5) and that lies in a rectangle shrunk by 0.6 m, so rooms
stacked on the three storeys never mix and the band in doorways belongs to no region.
The stair towers span storeys: `east_stair` has floor 0 and height 18, `hidden_stair`
floor −9 and height 27. `storey_floor(y)` gives the storey's floor for a height.
`crossings` records every opening between two regions; `test_levels.gd` checks them
against the neighbours in `world.json`. A fall guard returns a player who leaves the
castle's volume (`BOUNDS` and the height limits), or who is in no region and 3 m below
the floor of the current one, to the last safe position.

### 13.3 Render layers and cull masks

| Node | Render layer bits | Light cull mask (without the player bit) |
|---|---|---|
| `Level1` | 1 | 1 |
| `Level2` | 4 | 4 |
| `Level3` | 8 | 8 |
| `EastStair` | 1 \| 4 | 1 \| 4 |
| `HiddenStair` | 1 \| 4 \| 8 | 1 \| 4 \| 8 |
| `ChapelStair` | 1 \| 8 | 1 \| 8 |
| the player's meshes | 2 | — |

The builder gives each light its node's bits plus the player bit 2 (`set_layers`). At
runtime `game._light_player_storey` keeps bit 2 only on the lights whose mask includes the
player's storey (storey from the player's height) and clears it on the others, so a light
on another storey does not shine on the player through a floor slab. The moon (a
directional light) lights Levels I and II and the player. The player's own fill light
lights only the player's layer; its energy depends on the storey (`Player.FILL_ENERGY`,
higher on Level III). The game camera keeps its default cull mask (it hides the player's
layer only when pushed within 0.9 m, as in v2), so every storey in view is drawn.

### 13.4 Doors

`doorway(door_id, center, rot_deg, style, stacks)` builds every door (v2); v3 adds
`archway()`, the same frame without a leaf, the trapdoor style and a cover:

| Style | Leaf | Doors |
|---|---|---|
| `hinged` | the KayKit wooden leaf, hung on the face it opens towards | `library_door`; `hidden_door`, with a tapestry `cover` that rolls up as it opens |
| `portcullis` | iron bars that lift 2.6 m into the lintel | `courtyard_gate`, `prison_gate` |
| `slab` | a stone slab with a sigil that sinks 2.9 m; an optional light fades | `stair_seal`, `heart_door` |
| `trapdoor` (v3) | a 4 × 3.5 m hatch in a floor, hinged on its north edge, that swings up; no frame | `chapel_trapdoor` (its lever is in the catacombs) |

`game.DOOR_FLAGS` maps each door to its state flag; a leaf follows its flag.

### 13.5 Stairs (ramps)

`CastleStairs.flight()` builds one flight: a convex wedge collider from the walking
surface down to its base, drawn with KayKit stairs pieces whose step line is that
surface, and an optional railing collider. It asserts an angle of at most 30°
(`MAX_ANGLE`) and records `{name, bottom, top, width, angle}` in `ramps`. Seven flights:
`east_lower` and `east_upper` (0 → 4.5 → 9), `hidden_1` to `hidden_4` (9 → −9 in two lanes
with landings), and `chapel` (−9 → 0, up to the trapdoor). The same wedges are walked by
the body and baked into the navigation mesh.

### 13.6 Navigation: the threaded bake

`bake_navigation()` parses the static colliders of all three storeys (collision layer 1,
so roofs on the ceiling layer are left out) on the main thread, then bakes on a
`WorkerThreadPool` task. The mesh goes into the region when the task is done, or after
`NAV_BAKE_FRAMES` (4) physics frames, when the main thread waits for it. One bake runs at a
time, and a request during it bakes again afterwards; bakes are at least three physics
frames apart, and each mesh is pushed to the navigation server a second time four frames
later. `nav_synced()` is false until `NAV_SYNC_FRAMES` (20) frames after that push; a click
that needs a path waits for it. A door that settles and the guardians' fall (their
bodies stop colliding) start a rebake. (v2: the bake ran on the main thread.)

### 13.7 Foes, menus and the confirmation UI

`game.ENEMIES` gives each foe its action, room, health fields and whether it can be
talked to. A click on the Hollow Knight or the Shadow opens Talk/Attack until a fight
begins, then attacks; the guardians cannot be talked to, so a click attacks them; [F]
strikes the nearest foe in reach. A defeated or redeemed foe is friendly. The
HUD shows the storey ("Level II — The Forgotten Truth") and the boss bar of the foe of the
current room.

`ChoiceMenu.open_choices()` asks every question with consequences. `choice_context.kind`
is `npc` (Talk/Attack), `vials`, `seal_truth`, `heart`, `vigil_confirm` or
`dialogue_confirm`. The safe option has the focus; Esc or a click beside the menu
cancels. A question takes no click for 0.35 s after it opens and no second click of a
double click for 1 s (`ARM_SECONDS`, `DOUBLE_CLICK_SECONDS`), so a double click on "Take
up the vigil" cannot also answer the confirmation that follows.

The confirmation UI: when a `/dialogue` reply has a `confirm` object, the conversation
shows the character's line, then the question with the accept and decline labels
(decline has the focus). The text box is locked meanwhile. The answer is sent as
`POST /confirm {id, accept}`, and the reply is shown like a dialogue reply;
`no_pending` shows "The question is no longer open." Closing the conversation drops the
question. The Heart's menu offers Destroy only once the Shadow has fallen, and the vigil
only under the engine's conditions (the Seals of Truth and Courage, Corvin understood,
the Shadow standing). The vigil is asked a second time in the client; the engine still
checks `take_up_vigil` itself.

## 14. Dafny model (v3)

`verification/GameRules.dfy` now models the v3 rules contract: the eighteen locations,
the seven doors (sides, items, conditions), seven items, five NPCs, the documents and the
two readable fragments, the vials, the seals and the Seal of Truth's answers, every flag of
`ALL_FLAGS`, four HP values (player, Shadow, Hollow Knight, guardians), the inventory, the
braziers, the set of books read, the ending and the turn. Every action of `NPC_ACTIONS` and
`WORLD_ACTIONS` is modelled with the engine's preconditions and effects, for the player or
an NPC as actor. (v2: four areas, three doors, four items, four NPCs.)

Proved, for every state and every action:

* `Inv`, in seven groups (bounds, reachability, doors, item sources, story, progress,
  endings), holds initially and after every action by every actor (`DoPreservesInv`,
  `StepPreservesInv`, `RunPreservesInv`, `ReachableStatesAreValid`);
* transition safety (`TransitionSafety`): monotonic flags, no foe heals, the turn advances
  by one, nothing after an ending, rejected steps change nothing, no reward twice, at most
  one item per step, keys and fragments never lost, each victory only from its own action;
* authority (`NpcAuthority`, `PlayerAloneNeverGetsIronKey`, `PlayerAloneNeverGetsNpcFlags`,
  `PlayerAloneNeverMakesPeace`): an NPC causes only its own actions; no NPC moves the
  player, opens a door, lights a seal or reads a book;
* endings (`EndingIsAbsorbing`, `EndingConditions`, `ReachableEndingConditions`,
  `Consequences`);
* winnability: concrete runs from a new game reach each victory with every step accepted
  (`PeacefulRouteWins`, `CombatRouteWins`, `VigilRouteWins`). They are proved in segments
  of at most seven steps joined by `RunConcat`; `tools/gen_dafny_routes.py` generates the
  segments from the routes in `tests/conftest.py`.

Not modelled: messages, reason codes, effects, quests, the objective, the journal and the
view; history, NPC memory, notes other than the books read, the player's name and the
`max_health` field; invalid ids and unknown actions; saves and the v2 migration; the
server (swing counter, HTTP allow-list, the pending confirmation); the AI layer; Godot.
The link between the model and the engine is tested, not proved (§8).

## 15. Known limitations (v3)

| Area | Limitation |
|---|---|
| Output checks | Old Tomas's repeat check is partial: a follow-up that says "it" instead of "key" still passes. |
| Output checks | Sir Aldric's model-written follow-ups sometimes add invented details ("the path lies open", "Lady Isolde would approve"); no check covers them. |
| Retrieval gates | The character sheets (`content/world.json` `persona`, `goals` and `speech_style`) are in the dialogue prompt and are not gated by retrieval. Some carry gated content: the Hollow Knight's sheet links him to the captain, and the Shadow's has content that `shadow_council` gates (§12.1, EVALUATION.md §6.11.1). |
| Leak check | `Retriever.hidden_secret_patterns` drops a secret pattern that a visible document shares, and the patterns match fixed wordings. So leaks with a shared name or a paraphrase are not detected. E10's 0/274 is what the patterns see; the audit's non-blind review found 2/90 real leaks, both paraphrases (§12.1, EVALUATION.md §6.11.1). |
| Input safety | `classify_semif` puts the remembered turns (`recent_dialogue`) into the decision prompt as JSON strings (quotes and line breaks escaped), but unlike the `npc_dialogue.v4` history (`escape_untrusted`) chat-template tokens from a crafted save are not removed, and the prompt is tokenised with special tokens enabled. |
| Entity check | A misspelt player name such as "Élisée" for "Élise" is still rejected as an unknown entity; only accent variants and forms of address are accepted. |
| Rendering | Nothing culls the storeys above and below (§13.3), so draw calls rose to 2279 in the busiest view. GPU time measured by `godot/tests/visual_probe.gd` is 5.34–8.09 ms per frame at 1600 × 900 on an Apple M4 (final probe, DEVELOPMENT_LOG.md §10.11). Level III is dark by design. |
| Godot | Godot prints "BUG, indexing did not unpair geometries from light" at teardown, in windowed debug runs only. |
| Model routing | At autoplay pace many area intros fall back to the scripted line: `narrator.area_intro` waits only 0.5 s (`wait_s`) for the model's lock, which a dialogue turn often holds. |
| Test harness | Fixed in the final build: the autoplay's main-menu screenshots (`godot/scripts/ui/main_menu.gd` `_capture`) now wait at most 5 s for a drawn frame (`frame_post_draw`) and are then skipped, so a covered window no longer stalls them. Both capture paths (`autoplay.gd` `shot()` and `main_menu.gd` `_capture`) also restore the project's window size (1600 × 900) before each capture, log the restore, and log a warning if an image is still not full size; in one offline run, a window that something resized during the run gave small screenshots (DEVELOPMENT_LOG.md §10.11). What remains: a skipped menu screenshot is only logged and does not fail the run, and what resized the window is not known. |
| Evaluation | E1–E7 reproduce only at the commits they were recorded at (`RECORDED_AT` in `eval/run_eval.py`). |
