# TEST REPORT

Every result below comes from a real run on the development machine (Apple M4, 24 GB,
macOS 26.6.2, Godot 4.7.2, Python 3.13.14, Dafny 4.11.0) of the code in the
final commit. Commands are given so each result can be reproduced. Rates and latencies
of the language model are in EVALUATION.md, not here.

## 1. Summary

| Check | Result |
|---|---|
| Python tests (pytest) | **541 passed**, 0 failed |
| Godot: every script loads / client tests | 23 scripts, 0 failed / **59 passed**, 0 failed |
| Dafny proofs | **189 verified, 0 errors** |
| Exported app, peaceful route, network denied | **PASS**: peaceful victory, 0 autoplay failures, only loopback sockets |
| Exported app, combat route | combat victory, 0 autoplay failures |
| App bundle | 3.0 GB, `codesign --verify --deep --strict` passes |

All of these were re-run on the final code of this commit.

## 2. Python test suite (pytest)

```bash
.venv/bin/python -m pytest -q
```

Result: **541 passed** in 8.6 s (0 failed, 0 skipped).

| File | Tests |
|---|---|
| `test_dafny_differential.py` | 403 (300 random + 100 valid-biased sequences, plus fixed cases) |
| `test_workflow.py` | 39 |
| `test_narrator.py` | 30 (several are property tests over random histories) |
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
| `test_retrieval_prompts.py` | All prompts parse with ids; missing placeholder raises; character knowledge scope; progression gate; self-reference and hidden secrets |
| `test_saves.py` | Round trip; slot whitelist (path traversal); tampered checksum; recomputed checksum with an invalid state; corrupted and wrongly typed data; non-finite positions |
| `test_server.py` | Binds 127.0.0.1 only; token required; large/bad bodies rejected; player cannot call NPC actions over HTTP; **full playthrough over HTTP with save/load**; slot traversal blocked; dialogue with an absent NPC rejected |

## 3. Godot client tests (headless)

```bash
godot --headless --path godot -s tests/check_scripts.gd
godot --headless --path godot -s tests/test_client.gd
```

Result: `checked 23 scripts, 0 failed` and `client tests: 59 passed, 0 failed`.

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
uses: walking into areas, the interact key, typing into the dialogue box and the attack
key. It never calls state-changing endpoints directly. Long walks between distant points
are teleports, but every region change is still validated by the backend. Dialogue is
answered by the real local model; each conversation is retried with a rephrasing up to
three times, and every attempt is logged.

Final run (exported app, inside the offline sandbox, `tools/offline_test.sh`):
`docs/screenshots/autoplay_log_peaceful.txt`.

| Step | Result |
|---|---|
| Model ready | already ready when the autoplay started, 4.6 s after launch (`Qwen_Qwen3.5-4B-Q4_K_M.gguf`; the model file was probably in the OS file cache from earlier runs) |
| Sir Aldric (`offer_help`, decision model) | `give_iron_key` applied; fixed sentence "By my oath, I give you my iron key." + model follow-up, 8.7 s |
| Old Tomas (`request_item`, decision model) | `reveal_fountain_hint` applied; fixed sentence + model follow-up, 8.0 s |
| Archivist Elowen (`ask_hint`, decision model) | `reveal_brazier_order` applied; the Vigil Verse + model follow-up, 8.6 s |
| Braziers Sun → Moon → Star, rune, crypt seal | all accepted |
| One attack on the Shadow, then the Shadow (`offer_peace`) | `negotiate_shadow` → peaceful victory, 7.9 s |
| Ending | `AUTOPLAY_RESULT ending=peaceful_victory failures=0` at 89.8 s; epilogue = recap from the record + model opening and closing |
| Screenshots | 18 (`docs/screenshots/00–17`), all from this run |

Each conversation succeeded on the first phrasing, and all four follow-up sentences came
from the model. The dialogue times include the simulated typing and UI waits as well as
model time. The recap retells every choice correctly, including the strike before the
peaceful offer. The model-written follow-ups still have flaws that no test asserts against,
e.g. Aldric's tone clashes with the key he gives (EVALUATION.md §8).

**Combat route** (same exported app, outside the sandbox):
```bash
"build/MysteriousCastle.app/Contents/MacOS/Mysterious Castle" -- --autoplay --route=combat --quit-after --shots=<dir>
```
The same three conversations were held, then the Shadow was attacked with the attack key
until it fell: `AUTOPLAY_RESULT ending=combat_victory failures=0` at 83.2 s. The recap says
"you struck the Shadow three times" (60 HP, 20 per blow) and that the rune stayed unused.
The model's closing still says Corvin's shadow "guards the seal" after it unravelled, the
residual error measured in EVALUATION.md §6.6. The log and the combat and ending
screenshots are in `docs/runs/` (`autoplay_log_combat.txt`, `combat_15_combat.png`,
`combat_17_ending.png`).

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
| Playthrough exit code | **0** (peaceful victory, 0 autoplay failures), 107 s |
| Sockets observed (106 samples with sockets) | only `127.0.0.1` ↔ `127.0.0.1:48233` (the backend's per-launch port) |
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

The final bundle was rebuilt after the last backend change. The signature was re-verified
after the offline test and the combat run; neither writes into the bundle. While this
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

## 9. Not tested / limitations

* Only one machine (M4, macOS 26.6). Other Apple Silicon Macs and macOS versions have not
  been tried. Intel Macs are not supported.
* No human play-testing study. Playability evidence is the automated playthrough plus the
  author's manual runs during development.
* Model output quality is measured statistically (EVALUATION.md) rather than asserted by
  unit tests, because it is stochastic.
* The combat route was run with the final exported app (§5), but outside the sandbox.
  The defeat ending is covered by the engine, server and differential tests, not by a
  client playthrough.
* Model-written text still contains factual errors that no test asserts against: NPC lines on
  turns without an action, the follow-up sentence on action turns, and the epilogue's opening
  and closing (EVALUATION.md §5.2, §6.5, §6.6, §8). The fixed outcome sentences and the
  epilogue recap are deterministic and tested.
