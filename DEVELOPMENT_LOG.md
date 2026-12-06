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
| E4d showed only one of the three sentence variants per outcome | The variant is chosen by engine turn, equal for every item at a state | Evaluation-only `action_variant` offset per seed; `action_extra.jsonl` adds the two missing outcome states (review 2) |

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
