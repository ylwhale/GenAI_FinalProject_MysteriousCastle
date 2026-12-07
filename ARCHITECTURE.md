# ARCHITECTURE

## 1. Overview

```text
┌──────────────────────── Godot 4.7 client (godot/) ────────────────────────┐
│ Presentation: 3D castle (CC0 KayKit), animation, lighting, UI             │
│ Controls: third-person controller, mouse picking, click-to-walk (navmesh) │
│ WorldInput: one router for clicks (UI > panels > camera > world target)  │
│ UI: naming screen, HUD, dialogue panel with live portrait, menus          │
│ Backend autoload: launches/supervises backend, async HTTP, session token  │
│ Session autoload: read-only mirror of authoritative state → visuals;      │
│ Settings autoload: input map, preferences (user://settings.cfg)           │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │ JSON state / dialogue / narration    │ JSON requests
                │                                      ▼  127.0.0.1 + X-Session-Token
┌────────────────────────── Python backend (backend/) ──────────────────────┐
│ server.py      ThreadingHTTPServer, routes, auth, parent-PID watchdog      │
│ engine/        AUTHORITATIVE state, rules, invariants, saves (no AI here)  │
│ ai/workflow    LangGraph dialogue graph + interaction (turn) graph         │
│ ai/classify    router: deterministic rules → decision model → keywords     │
│ ai/policy      deterministic NPC policies: intent → proposed engine action │
│ ai/decision    SemIf direct option scoring on the local model's logits     │
│ ai/retrieval   BM25 over content/knowledge with known_by / requires gates  │
│ ai/validation  guard (injection), schema, entity, leak and claim checks    │
│ ai/llm         llama-cpp-python runtime: background load, lock, timeouts   │
│ ai/narrator    area intros; epilogue = deterministic recap + LLM framing   │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │                                      │
     content/ (world.json, knowledge/*.md,       models/*.gguf (local,
     prompts/*.md, fallback_lines.json)          not in git)
```

Separation of concerns:

| Concern | Location | Notes |
|---|---|---|
| 3D presentation & rendering | `godot/scripts/world/`, `godot/scenes/` | Level is assembled in code from modular 4 m KayKit pieces; colliders are explicit boxes. |
| Player controls & interaction | `godot/scripts/player/`, `godot/scripts/game.gd`, `godot/scripts/world/interactable.gd` | Interaction sends an *action request*; visuals change only after the backend confirms. Mouse selection casts a ray from the camera (walls block it). Click-to-walk follows a path on a `NavigationMesh` baked at runtime from the static colliders, including closed-door blockers. It is rebaked when the mirrored state opens or closes a door, so a path never leads through a door the backend has not opened. Any movement key cancels the walk. |
| Input routing | `godot/scripts/world_input.gd`, `godot/scripts/ui/choice_menu.gd`, `godot/scripts/ui/cursors.gd` | Godot gives every event to the GUI first; what a Control takes never reaches `_unhandled_input`. WorldInput handles the remaining left clicks: ignored while a panel is open, for two frames after one closes, and while the camera turns; otherwise the first collider under the cursor decides: friendly character → talk, hostile → attack, the Shadow before any fight → Talk/Attack menu, object → use. Hover glows and cursors use the same classification. Opening a conversation or panel cancels walks, queued clicks and swings that have not landed. |
| Combat (client side) | `godot/scripts/game.gd` (attack_npc, swings) | A swing plays at once; 0.4 s later, if the target is still in reach (same room, line of sight), one numbered `fight_shadow` request is sent. The backend refuses a swing number it has already seen (`server.py`), and the engine applies the blow. Damage numbers, health bars and hit/death animations follow the backend's answer. |
| Doors | `godot/scripts/world/door.gd`, `CastleBuilder.doorway()` | One builder for all doorways: frame, jamb/lintel/arch colliders and a leaf (hinged door, portcullis or stone seal) whose meshes and collider hang under one moving pivot, so the collision follows the drawn leaf. A hinged leaf is hung on the wall face it opens towards. Doors move only when the mirrored state changes; the navigation mesh is rebaked when they settle. |
| Game mechanics & authoritative state | `backend/engine/` | Pure Python, no I/O except saves. Same code is used by the game, tests, experiments. |
| AI orchestration | `backend/ai/workflow.py` | LangGraph `StateGraph`s. |
| Local inference | `backend/ai/llm.py` | One `Llama` instance, a lock, deadline-based stopping. |
| Knowledge retrieval | `backend/ai/retrieval.py`, `content/knowledge/` | Deterministic, explainable BM25; filters before ranking. |
| Persistence | `backend/engine/saves.py` (game state), `godot/scripts/autoload/settings.gd` (preferences) | Saves carry a checksum and are validated on load. |
| Validation & security | `backend/ai/validation.py`, `backend/engine/rules.py` invariants, `backend/server.py` auth | Defense in depth. |
| Testing | `tests/` (pytest), `godot/tests/` (GDScript), `eval/` (experiments), `verification/` (Dafny) | |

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
                                                     this NPC's allowed intents) ── unavailable → keyword classifier
                                     consequential intent (steal/attack/offer_peace/threaten):
                                       p < 0.5, or SemIf yes/no confirmation p(yes) < 0.5 → downgraded
     3 retrieve       BM25 top-k over chunks visible to this NPC at this progression state
     4 propose        NPC policy(intent, state, retrieved ids [, SemIf judgement]) → candidate action or none
     5 validate act   allowlist for this NPC + engine preconditions (engine.check)
     6 apply          engine.apply under the state lock → authoritative outcome event
     7 select model   template (manipulation / off-topic refusal) | llm | fallback (model not ready;
                      greetings and farewells fall back to their fixed lines)
     8 generate       no action applied: prompt v2 = persona + knowledge + state + outcome + history + rules
                      (v3 = v2 + the player's chosen name as delimited data, used only for a custom name);
                      action applied: fixed action sentence (action_lines.json) + ONE model sentence
                      (npc_action_followup.v1, no persona/goals; v2 adds the chosen name);
                      grammar-constrained JSON {"line", "emotion"}; deadline stop
     9 validate out   schema, length, speaker, unknown entities, secret leaks, false claims;
                      on action turns these run on the model's follow-up alone (+ empty / repeats the
                      fixed sentence; secrets also on the whole line);
                      if an action was applied: SemIf yes/no "does the line agree with it?" (p(yes) ≥ 0.5)
    10 retry/fallback one regeneration with feedback, then deterministic fallback line
    11 finalize       append to NPC memory; return line, emotion, applied action, state, trace
```

Interactions (doors, chest, braziers, combat, potion, area changes) use the
smaller **turn graph** inherited from HW7: `validate → apply_rules → narrate →
END`, where `narrate` is deterministic event text (LLM narration is reserved for
area intros and the epilogue so the interaction loop stays instant).

The **epilogue** (`narrator.epilogue`, prompt `narrator_epilogue.v3`) is a deterministic
recap of the player's choices (`narrator.recap`: facts from state flags, notes,
inventory and Shadow HP; order and counts from the history only where it is complete)
between a model-written opening and closing sentence. The prompt states how things stand
at the end (from the ending) and, for peaceful and combat endings, leaves out lore facts with
"still", "remains", "to this day" or "now" (a keyword filter). The framing is rejected, and a scripted one used, if it retells the
record, names another character, or contradicts the record or the ending (including
claims that the Shadow still guards after it was freed or destroyed).

The **player's name** is chosen on the naming screen, checked by `POST /check_name`, and
sent with `POST /new_game`. The backend normalises and validates it (`engine/names.py`,
plus the injection guard) and keeps it in `GameState.player_name`, which is saved with the
game. Prompts receive it only through the name-aware versions above; a default-name game
uses the earlier prompts unchanged.

## 4. Model routing policy

| Operation | Handler | Why |
|---|---|---|
| Movement, collisions, animation, mouse picking, path finding | Godot | Real-time, deterministic |
| Door/chest/puzzle/combat/potion | Engine rules | Must be exact and verifiable |
| Injection / manipulation refusal, off-topic refusal | Templates | Reliable and instant; such turns never reach the model |
| Greeting, farewell | Generative LLM, with the fixed line as fallback | The reply can answer what was said and use the player's name; until the change the template was used (still selectable with `scripted_social`) |
| Intent classification, "is this request respectful?" | SemIf decision model (1 forward pass, no sampling) | Bounded output space; cheaper and more controllable than generation |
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
   (`godot/tests/test_client.gd` builds it and checks regions and blockers). Ceilings,
   beams and arches are on their own physics layer (3), which the player and the camera's
   spring arm collide with but mouse picking and the navigation bake ignore.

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
user dir), never inside the bundle.

## 8. Assurance layers

| Layer | Artefact | Guarantees |
|---|---|---|
| Formal model | `verification/GameRules.dfy` | Proved for all states and actions of the model: invariant preservation, transition safety, NPC authority, absorbing endings, winnability |
| Model ↔ code link | `tests/test_dafny_differential.py` | Engine and compiled Dafny model agree step by step on 400 random sequences + both routes (tested, not proved) |
| Engine | `tests/test_engine.py` (incl. hypothesis), `tests/test_saves.py` | Preconditions, rollback, duplicate rewards, save validation |
| AI pipeline | `tests/test_workflow.py`, `tests/test_validation.py`, `tests/test_retrieval_prompts.py` (scripted fake LLM) | Every node, retry/fallback path, injection, leak and claim handling |
| Server | `tests/test_server.py` | Loopback bind, token auth, body limits, full playthrough over HTTP, save/load |
| Client | `godot/tests/*.gd`, `godot/scripts/autoplay.gd` | Scripts load; world/regions/UI; full playthrough through real input paths with the real model |
| Deployment | `tools/offline_test.sh` | Exported app completes the game with all non-loopback network denied |
| Behaviour of the model | `eval/run_eval.py` | Measured accuracy, leak/hallucination rates, validation effect, latency (EVALUATION.md) |
