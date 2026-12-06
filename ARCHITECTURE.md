# ARCHITECTURE

## 1. Overview

```text
┌──────────────────────── Godot 4.7 client (godot/) ────────────────────────┐
│ Presentation: 3D castle (CC0 KayKit), animation, lighting, UI             │
│ Controls: third-person controller, interaction raycast, menus             │
│ BackendClient autoload: launches/supervises backend, async HTTP, token    │
│ GameSession autoload: read-only mirror of authoritative state → visuals   │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │ JSON state / dialogue / narration    │ JSON requests
                │                                      ▼  127.0.0.1 + X-Session-Token
┌────────────────────────── Python backend (backend/) ──────────────────────┐
│ server.py      ThreadingHTTPServer, routes, auth, parent-PID watchdog      │
│ engine/        AUTHORITATIVE state, rules, invariants, saves (no AI here)  │
│ ai/workflow    LangGraph dialogue graph + interaction (turn) graph         │
│ ai/router      deterministic rules → decision model → keyword fallback     │
│ ai/decision    SemIf direct option scoring on the local model's logits     │
│ ai/retrieval   BM25 over content/knowledge with known_by / requires gates  │
│ ai/validation  guard (injection), schema, entity, leak and claim checks    │
│ ai/llm         llama-cpp-python runtime: background load, lock, timeouts   │
│ ai/narrator    area intros and epilogue (LLM or deterministic fallback)    │
└───────────────▲──────────────────────────────────────┬─────────────────────┘
                │                                      │
     content/ (world.json, knowledge/*.md,       models/*.gguf (local,
     prompts/*.md, fallback_lines.json)          not in git)
```

Separation of concerns:

| Concern | Location | Notes |
|---|---|---|
| 3D presentation & rendering | `godot/scripts/world/`, `godot/scenes/` | Level is assembled in code from modular 4 m KayKit pieces; colliders are explicit boxes. |
| Player controls & interaction | `godot/scripts/player/`, `godot/scripts/world/interactable.gd` | Interaction sends an *action request*; visuals change only after the backend confirms. |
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
     3 retrieve       BM25 top-k over chunks visible to this NPC at this progression state
     4 propose        NPC policy(intent, state, retrieved ids [, SemIf judgement]) → candidate action or none
     5 validate act   allowlist for this NPC + engine preconditions (engine.check)
     6 apply          engine.apply under the state lock → authoritative outcome event
     7 select model   template (greeting/farewell/refusal) | llm | fallback (model not ready)
     8 generate       prompt v2 = persona + knowledge + state + outcome + history + rules;
                      grammar-constrained JSON {"line", "emotion"}; deadline stop
     9 validate out   schema, length, speaker, unknown entities, secret leaks, false claims
    10 retry/fallback one regeneration with feedback, then deterministic fallback line
    11 finalize       append to NPC memory; return line, emotion, applied action, state, trace
```

Interactions (doors, chest, braziers, combat, potion, area changes) use the
smaller **turn graph** inherited from HW7: `validate → apply_rules → narrate →
END`, where `narrate` is deterministic event text (LLM narration is reserved for
area intros and the epilogue so the interaction loop stays instant).

## 4. Model routing policy

| Operation | Handler | Why |
|---|---|---|
| Movement, collisions, animation | Godot | Real-time, deterministic |
| Door/chest/puzzle/combat/potion | Engine rules | Must be exact and verifiable |
| Greeting, farewell, injection refusal, off-topic refusal | Templates | Conventional code is reliable and instant |
| Intent classification, "is this request respectful?" | SemIf decision model (1 forward pass, no sampling) | Bounded output space; cheaper and more controllable than generation |
| Free-form NPC line, area intro, epilogue | Generative LLM | Needs language generation |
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
