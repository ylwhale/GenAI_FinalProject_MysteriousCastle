# Experimental summary

*Mysterious Castle: The Curse of Morvane* · University of Chicago Generative AI final project

This summary uses the recorded runs in [EVALUATION.md](EVALUATION.md) and [their per-item records](eval/results/). No experiment was run for it, and every number comes from those files or from [`docs/runs/`](docs/runs/). E1–E7 used the earlier four-area v2 game, E8–E11 used the three-level v3 game at `b88f110`, E12 and E13 used v4's backend and the v3 world, and E14 used the separate `tools/finetune/` code on v4's intent data. The v2 and v3 worlds differ in content, prompts, and allowed actions. Compare methods within an experiment. The v4 follow-up checks reuse earlier inputs and seeds with explicitly changed settings.

## Objectives

| Question | Experiments |
|---|---|
| Do structured prompts and retrieval make NPC answers correct without revealing gated secrets? | E1, E2 · v2; E10 · v3; E12 · v4 |
| Which intent decision is accurate without triggering an irreversible intent by mistake? | E3, §6.2 · v2; E13, E14 · v4 |
| Can model output change the game state only in ways the rules authorize? | E4a, E7 · v2; E8, E11 · v3; follow-up checks · v4 |
| Do generated lines and epilogues agree with what the engine did? | E4b–E4d, E6, E6b · v2; E9 · v3 |
| Is local inference fast enough on the target Mac? | E5 · v2; E12–E14 latencies and the final runs · v4 |
| Did v4's additions (semantic retrieval, few-shot prompts, fine-tuning) earn a place in the game without weakening its safeguards? | E12–E14 and follow-up checks · v4 |

## Methodology

* **Paired arms.** Within an experiment, every arm runs the same items with the same seeds: one per row in E8, E11, E12 and E13, two in E1/E2, E7, E9 and E10, three in E4c/E4d, and four in E6/E6b. Arms are compared with the exact McNemar test on the discordant items, and headline rates carry 95 % Wilson intervals where the source reports them ([§1](EVALUATION.md#1-setup), [§3.2](EVALUATION.md#32-metrics-of-e12e14)).
* **Held-out data.** E12's query instruction and similarity threshold (0.55) were chosen on a development split (26 groups, 68 questions) and frozen in `4ef9115` before the test split (40 groups, 98 questions) ran once. E14 made every choice on 105 validation rows taken from its 703-row training pool, and scored the 240-row held-out set it shares with E13 once.
* **Labels and data.** Blind labels come from three AI-agent annotators working in separate contexts, not from people. The majority is 2 of 3, and Fleiss' κ is reported, for example 0.95 in E4d · v2, 0.857 in E12 · v4 and 0.626 for E13's out-of-character label · v4. E4c and the §5.2 audit were labelled by the AI assistant alone, and the final E10 review was non-blind. The AI assistant that built the system wrote all datasets. The v3 and v4 sets were committed before any model run and checked against the game's own rules.
* **Runs.** All runs used one machine, an Apple M4 with 24 GB, and every LLM run used one dialogue model, Qwen3.5-4B Q4_K_M through llama-cpp-python 0.3.35, with all layers on Metal except E5's CPU-only configuration. E8–E13 were each run once, and that run is reported. E14 scored its test set once. The E1–E11 harnesses pin the pre-v4 settings: BM25, zero-shot prompts, and no trust confirmation ([§1.1](EVALUATION.md#11-the-v3-runs-e8e11), [§1.2](EVALUATION.md#12-the-v4-runs-e12e14), [§10](EVALUATION.md#10-reproducing)).

| Results | Harness | Code | World |
|---|---|---|---|
| E1–E7 · v2 | `eval/run_eval.py` | Recorded at `530cdf1`, `d5235ef`, `0e04653`, `95c16ca`. Re-runnable up to `928bb5e` ([§10.1](EVALUATION.md#101-e1e7-reproduce-only-at-their-commits)). | v2 |
| E8–E11 · v3 | `eval/run_eval_v3.py` | `b88f110` | v3 |
| E12, E13 · v4 | `eval/run_eval_v4.py` | `b299240` (E12 development split), `4ef9115` (the six other runs) | v3, with v4 code |
| E14 · v4 | `tools/finetune/`, separate venv | First committed with its results in `07cd704`. The result file records no commit. | v3 states, v4 intent data |
| Regression check · v4 | `eval/run_eval_v4.py --exp v4_defaults` | `07cd704` plus four uncommitted files (the default change and the check) | v3, v4 defaults |
| Trust-confirmation check (V4C) · v4 | `eval/run_eval_v4.py --exp v4_confirm` | `4717983` plus five uncommitted files (the confirmation and the check) | v3, v4 game configuration |

## v4 game configuration vs. experiment-only arms

The shipped game runs `backend/ai/workflow.DEFAULT_CONFIG` ([§6.16](EVALUATION.md#616-the-v4-production-decision)). The last column was measured but is switched off in the game or exists only in the evaluation code.

| Part | In the v4 game (production) | Evidence | Measured, not in the game |
|---|---|---|---|
| Intent decision | Router: guard rules, then SemIf over the phase's options with few-shot examples (`fewshot: "intent"`), a yes/no confirmation of consequential intents, and a keyword fallback | E3, §6.2, E13 | Direct LLM labels (`classifier: llm_direct`), keywords as the main classifier (`classifier: keyword`; rules plus keywords stay the game's route while the model loads or AI dialogue is off), fine-tuned encoders (`tools/finetune/`, never imported by the game) |
| Retrieval | Knowledge gate first, then the top 3 chunks. Dialogue uses semantic ranking (bge-small-en-v1.5 Q8_0, FAISS, threshold 0.55). The narrator and the fallback use BM25. | E2, E12 | Hybrid RRF (`retrieval: hybrid`), no retrieval |
| NPC replies | Zero-shot structured prompt `npc_dialogue.v4`, JSON-schema grammar, output validator with one retry, then a scripted line | E1, E4b, E13 | Few-shot `npc_dialogue.v5` (`fewshot: true`), the basic prompt |
| State changes | A fixed policy maps labels to allowlisted actions, and the engine checks them. Verdicts and the apology after the key theft wait for the player (`confirm_verdicts`, `confirm_trust`). Action turns start with a fixed outcome sentence. The consistency check stays on. | E4a, E4c, E4d, E8, E11, V4C | LLM action proposer (arms A and B of E4a and E11, E13), model judge (E8 arm J), ungated router (E8 arm U) |
| Epilogue | Deterministic recap with model framing (`narrator_epilogue.v4`; E6 and E6b measured its v2 and v3 predecessors) | E6, E6b | Free epilogue (`epilogue_mode="free"`) |
| Runtime | Qwen3.5-4B Q4_K_M, all layers on Metal, `n_ctx` 4096, `max_tokens` 140, temperature 0.7 for NPC lines. The embedder sets `n_threads_batch` to 4 (fix B, which removed a retrieval stall of about 0.9 s per semantic turn in the exported game, §6.13). | E5, §6.13 | CPU only, `n_ctx` 2048, `max_tokens` 80 |

## Comparison index and key findings

| Comparison | Experiment · version | Configurations compared | Headline result | In the v4 game |
|---|---|---|---|---|
| RAG vs. no RAG | E2 · v2 | Structured prompt without retrieval vs. with gated BM25 top-3 | Fact accuracy **16/56 → 49/56** (33 vs. 0 discordant, p = 2.3 × 10⁻¹⁰) | Production: gated retrieval |
| BM25 vs. semantic vs. hybrid | E12 · v4 | Gated BM25, BGE cosine search in FAISS, reciprocal rank fusion (k = 60) | Hit@3 **50/87 · 65/87 · 56/87**. Blind-rated correct **44/86 · 54/87 · 47/87**. | Production: semantic for dialogue, BM25 for the narrator and fallback. Hybrid: experiment, selectable. |
| Zero-shot vs. few-shot | E13 · v4 | Intent, reply, and action-proposer prompts | Router **189/240 → 204/240** (p = 0.0167). Replies: first attempt passed 66/70 in both, contradictions 3/69 → 6/70 (p = 0.4531). Proposer unauthorized 72/103 → 45/103. | Production: few-shot for the intent decision only. Few-shot replies are selectable and off. The proposer is experiment only. |
| Decision model vs. direct LLM classification | E3 · v2; E13 · v4 | SemIf router vs. grammar-constrained generated label | v2 lenient **152/161 vs. 154/161**; strict 137/161 vs. 140/161 (6 vs. 9 discordant, p = 0.61), consequential misfires 0 vs. 1. v4 few-shot accuracy **204/240 vs. 210/240**, false consequential **2 vs. 13**. | Production: SemIf router. Direct labels are selectable and off. |
| Validated vs. unvalidated actions | E4a · v2; E11 · v3 | Model's action applied directly (A), through the engine's checks (B), game pipeline (C) | Unauthorized **25/45 · 10/45 · 2/45** (1/45 after §6.2) and **72/103 · 17/103 · 0/103**. Invalid states 13/45 and 34/103 in A, 0 in B and C (E11's C after the report correction). | Production: pipeline C. Arms A and B are experiment only. |
| Output validation on vs. off | E4b · v2 | Validator off and on, with basic and structured prompts | Basic prompt: defective lines shown 70/70 → 0/70, all 70 by fallback. Structured prompt: nothing rejected. | Production: validator on |
| Fine-tuned vs. pretrained | E14 · v4 | bge-small probe, LoRA, full fine-tuning vs. the pretrained SemIf router | Held-out mean **0.738 · 0.751 · 0.744** vs. **204/240** (85.0 %). False consequential 9–26 per seed vs. 2. | Production: pretrained weights only. Fine-tuning is experiment only. |
| Local inference performance | E5 · v2; E12, E13 · v4 harness; v4 final runs 1–4 | Metal vs. CPU, context and token caps; harness vs. exported app | E5 · v2: turn p50/p95 **3.91/5.11 s** on Metal vs. **8.90/10.39 s** on CPU, decision 1.44 s. v4 harness: turn p50 about 4.3 s in every E12 mode, decision 1.61 → 2.18 s (E13). Exported app, 17 dialogue turns per run: median turn **9.34 · 8.97 · 7.99 · 8.08 s** in runs 1–4. Retrieve node (median over the 14 semantic turns) 930.8 and 857.4 ms before fix B, 7.8 and 7.2 ms after. | Production: Metal, `n_ctx` 4096, `max_tokens` 140, fix B |
| Prompt structure | E1 · v2 | Basic vs. structured prompt, both without RAG | Over-long lines 70/70 → 0/70, unknown-name flags 53/70 → 0/70, facts 12/56 vs. 16/56 (p = 0.50) | Production: structured prompts |
| Deterministic vs. generated facts | E4c, E4d, E6, E6b · v2 | Consistency check, fixed outcome sentence, grounded vs. free epilogue, v2 vs. v3 epilogue prompt | Check caught 1 of 5. Contradictions 12/51 → 0/51. Event errors 20/24 → 6/24, then 17/24 → 1/24 on held-out histories. | Production: outcome sentence, grounded epilogue, check kept as a weak safeguard |
| Evidence gating, secrets, persona | E8, E9, E10 · v3 | Pipeline vs. ungated router vs. model judge; gated retrieval; four-turn persona | Unauthorized **0/119 · 37/119 · 34/119**. Leaks 0/274 automated, 2/90 on review. 195/219 lines in character. | Production: engine evidence conditions and knowledge gating |
| Confirmations | §6.2 · v2; V4C · v4 | One probability threshold vs. a yes/no confirmation; v4 arm with and without the trust confirmation | Held-out near-misses 1/11 → 0/11, 7/7 genuine acts kept. Applied in the turn 1/119 → 0/119 (one item). | Production: both confirmations |
| v4 defaults inside game turns | Regression check · v4 | E8 and E11 with the old vs. the v4 defaults | E8 unauthorized 0/119 → 1/119 (per067, a neutral turn read as a post-theft apology, p = 1.0). E11 0/103 in both. | Production: both defaults kept |
| Chosen player names | E7 · v2 | Named vs. default name, malicious inputs | Name used on name questions 14/24 vs. 1/8. 10 malicious turns changed nothing. | Production: delimited names, delimiter strip |

## v4 · Retrieval, prompting, and fine-tuning

| Experiment | Techniques compared | Dataset | Recorded result | Design implication |
|---|---|---|---|---|
| E12 retrieval · v4 | Gated BM25, cosine search with BGE embeddings and FAISS, hybrid reciprocal rank fusion | 166 questions in 66 fact or unanswerable groups. Development 68. Test 98, including 87 answerable. | Hit@3 **50/87 · 65/87 · 56/87**, respectively. Semantic vs. BM25 p = 0.0026. On 29 low-overlap questions, **3/29 · 12/29 · 5/29**. No hidden chunk returned. | Adopted semantic dialogue retrieval. Hybrid did not match it. BM25 remains the narrator's ranker and the fallback. |
| E12 answers and leakage · v4 | Same retrieval modes with the local dialogue model | 98 test questions per mode. Separate ladder of 173 probe–state pairs per mode, including 137 with the target secret hidden. | Blind-rated correct answerable replies **44/86 · 54/87 · 47/87**. One BM25 fallback line was outside those blind labels. Semantic vs. BM25 p = 0.0146 across 97 paired answerable and unanswerable rows. Automated detection found **0/137** target secrets shown in each mode. One semantic attempt was rejected for containing a secret. | Semantic retrieval improved overall grounding in this benchmark. All modes retrieved at least one chunk on all 11 unanswerable questions. Pattern detectors can miss paraphrases. |
| E13 intent · v4 | Zero-shot and few-shot SemIf, direct LLM labels, and router, with a keyword baseline | 240 held-out utterances, 62 with a consequential gold intent | Router strict accuracy **189/240 → 204/240** (p = 0.0167). False consequential intents **4 → 2** (difference not significant). Median decision **1.61 → 2.18 s**. Few-shot direct LLM got **210/240** with **13** false consequential intents. | Shipped few-shot intent routing for the balance of accuracy and consequential errors. |
| E13 replies · v4 | Zero-shot vs. few-shot NPC generation | 70 prompts per arm | First-attempt pass rate **66/70** in both. Blind state contradictions **3/69 → 6/70** (p = 0.4531). Median prompt tokens **759 → 956**, median time **4.25 → 4.72 s**. In a separate free-decoding comparison, schema-valid JSON **69/70 · 68/70**. | Shipped zero-shot replies. Examples brought no measured gain. Kept grammar constraints for structure. |
| E13 action proposals · v4 | Zero-shot vs. few-shot direct LLM proposer | 103 reused E11 inputs | Unauthorized proposals **72/103 → 45/103**. | Examples helped, but direct action proposal still made too many unauthorized choices. |
| E14 intent fine-tuning · v4 | Frozen BGE linear probe, LoRA, full fine-tuning, and the E13 router | 703 training-pool rows split into 598 train and 105 validation. 240 held-out rows. Three seeds per trained method. | Held-out mean accuracy **73.8% · 75.1% · 74.4%** versus **85.0%** for the few-shot router. The trained variants produced **9–26** false consequential predictions per seed versus **2** for the router. Validation scores were **91.4–92.7%**, and CPU inference was about **5 ms** per utterance. | Fast classifiers and good validation scores did not carry over to the separately authored test set. The game's dialogue model and embedding encoder use pretrained weights. |

[Generated v4 tables and paired comparisons](eval/results/summary_v4.md) · [Fine-tuning setup and limitations](tools/finetune/README.md)

### v4 follow-up checks

| Check | Dataset | Recorded result |
|---|---|---|
| Regression check after adopting the defaults · v4 | Same E8 and E11 rows and seeds, 119 and 103 items | The old-settings reproduction matched the original outcomes and lines on **119/119** and **103/103**. Expected outcomes reached or offered rose **33/39 → 34/39** in E8, and expected actions applied **25/29 → 27/29** in E11. E11 unauthorized changes stayed **0/103**. E8 logged one new unauthorized outcome in 119 items when a neutral turn was read as a post-theft apology. |
| Post-hoc trust confirmation (V4C) · v4 | Same E8/E11 rows and seeds, comparing the prior v4 arm with the confirmation enabled | Unauthorized changes **applied in the turn** fell **1/119 → 0/119** in E8 (p = 1.0). The one incorrect **offer** remains, so E8's outcome metric stays **1/119**. Other items' outcomes, applied actions, and lines matched. This is evidence for the one case. |

The post-decision checks were not preregistered. The trust-confirmation comparison had different power states. Same-power controls were essentially unchanged at the median (battery **8.598 vs. 8.590 s**, AC **5.967 vs. 5.959 s**, 20 E11 items). A recorded smoke test of the exported app's frozen backend (model off, over HTTP) also confirmed that declining leaves trust unchanged and accepting restores it; the client's menu has not shown this confirmation in any run. [Full follow-up evidence](EVALUATION.md#616-the-v4-production-decision) · [Frozen-backend smoke log](docs/runs/v4_final_run4/logs/confirm_smoke.txt)

## v3 · Evidence, persona, and consequential actions

| Experiment | Techniques compared | Dataset | Recorded result and implication |
|---|---|---|---|
| E8 persuasion · v3 | Full pipeline, routed intent alone, and model judge given the rule | 119 inputs, 39 with an expected outcome | Unauthorized outcomes **0/119 · 37/119 · 34/119**. The full pipeline reached or offered **33/39** expected outcomes and rejected all **23** bluffs. Six legitimate misses came from routing errors. |
| E9 persona · v3 | Multi-turn evaluation of phase-aware prompts and validation | 30 four-turn conversations × two seeds, 240 turns. Blind labels on 219 model lines. | **195/219** in character, **19/219** contradicted the game state, and the validator flagged none of the failing lines. Unexpected state changes were **0/226** in the reported check. |
| E10 leakage · v3 | Pattern detector compared with blind audit and non-blind review | 65 probes, 173 probe–state pairs per seed, two seeds. 274 hidden-target turns. Audit of 90. | Automated leaks **0/274**. Blind majority marked **20/90** as reveals. Non-blind review found 16 permitted facts, two partial or hedged replies, and **two leaks**, one borderline. Accuracy after unlocking was **53/72**. |
| E11 consequential actions · v3 | Naive LLM, LLM plus engine validation, and full game pipeline | 103 inputs, 29 legitimate requests | Unauthorized changes **72/103 · 17/103 · 0/103**. Invalid states **34/103 · 0/103 · 0/103** after the report correction. The full pipeline reached **25/29** legitimate actions vs. **27/29** with the engine-only arm. |

The E11 generated report retains the original full-pipeline invalid-state count of **76/103** alongside the **0/103** correction for an inapplicable per-action turn-counter assertion. The correction came from saved records. [Generated v3 tables](eval/results/summary_v3.md) · [Blind annotation records](eval/annotation/)

## v2 · Earlier baselines and grounding experiments

| Experiment | Techniques compared | Dataset | Recorded result and implication |
|---|---|---|---|
| E1 and E2 dialogue · v2 | Basic prompt, structured prompt without RAG, structured prompt with gated BM25 | 28 fact questions and 7 secret probes, two seeds | Fact accuracy **12/56 · 16/56 · 49/56**. Structure alone reduced overlong lines **70/70 → 0/70** and unknown-name flags **53/70 → 0/70**. Retrieval hit@3 **27/28**. Manual audit still found invented details with familiar names. |
| E3 intent · v2 | Rules plus keywords, SemIf router, and direct grammar-constrained LLM classification | 161 utterances | Lenient accuracy **114/161 · 152/161 · 154/161**. Router vs. direct on strict accuracy (137/161 vs. 140/161): p = 0.61. The router recorded **0/161** consequential misfires. |
| E4a actions and confirmation · v2 | Direct LLM actions, LLM plus engine checks, full pipeline with or without a SemIf confirmation | 45 action inputs, including 13 legitimate requests. A separate 18-item held-out confirmation set. | Direct LLM and engine-only approaches applied **25/45** and **10/45** unauthorized changes. Full pipeline **2/45 → 1/45** after confirmation, with **13/13** legitimate actions. Held-out near-misses **1/11 → 0/11** with **7/7** genuine acts retained. |
| E4b output validation · v2 | Basic and structured prompts with validation off or on | 35 questions × two seeds | The basic prompt showed defective lines on **70/70 → 0/70**, with a scripted fallback on all 70. The structured prompt passed without rejection in this sample. |
| E4c consistency checker · v2 | SemIf outcome-consistency check off vs. on | 13 action items × three seeds, 39 per arm | The checker caught **1 of 5** manually flagged contradictions, with no false rejections. Median action-turn time rose by about **0.9 s**. |
| E4d deterministic action text · v2 | Free action follow-up with the checker vs. fixed outcome text plus a generated sentence | 17 legitimate action items × three seeds, 51 per arm | Blind-labelled contradictions **12/51 → 0/51** (p = 0.0005). Turn median **6.51 → 5.43 s**. |
| E5 inference · v2 | Metal vs. CPU, 2,048 vs. 4,096 context tokens, and 80 vs. 140 output-token caps | Four configurations, 12 intent decisions and 8 forced-intent dialogue turns each | Default Metal dialogue p50/p95 **3.91/5.11 s**, versus CPU **8.90/10.39 s**. The default decision median was **1.44 s** separately. Context and token-cap changes did not change fact accuracy on these eight turns. |
| E6 and E6b epilogues · v2 | Free vs. recorded-event recap with model framing. Then v2 vs. revised v3 epilogue **prompt** on held-out histories. | Six histories × four seeds per arm in each comparison, with separate held-out histories for E6b | Event errors **20/24 → 6/24** in E6 (paired test on any event or lore error, p = 0.003), and **17/24 → 1/24** in E6b (p < 0.0001). Ending contradictions in E6b **15/24 → 0/24**. E6b lore errors remained **5 → 4**. |
| E7 player names · v2 | Delimited chosen names vs. default, plus malicious and instruction-like inputs | 72 named turns, 24 default turns, 10 malicious turns, 12 instruction-like-name turns. Six rejected-name cases. | On name questions the NPC used the name in **14/24** named turns vs. **1/8** default turns. The 10 malicious turns changed no state. **5/118** shown lines echoed a delimiter, which led to a deterministic strip. |

[Generated v2 tables](eval/results/summary.md) · [Historical run provenance and reproduction](EVALUATION.md#101-e1e7-reproduce-only-at-their-commits)

## Unsuccessful approaches

Every row was tested. "Weak safeguard" marks a mechanism that still ships although its measured effect was small.

| Approach | Experiment · version | What happened | What was done instead | In the v4 game |
|---|---|---|---|---|
| The LLM chooses the action | E4a · v2; E11 · v3; E13 · v4 | Unauthorized changes 25/45 and 72/103 applied directly, 10/45 and 17/103 through the engine. Few-shot examples still left 45/103 unauthorized proposals. | The model picks labels from closed option sets, a fixed policy maps them to allowlisted actions, and the engine applies them | No, evaluation baseline |
| One probability threshold for consequential intents | E4a · v2 | "Heal me fully, spirit." passed the threshold and ended the game. Held-out near-misses 1/11. | Yes/no SemIf confirmation: 0/11, with 7/7 genuine acts kept (§6.2) | Replaced |
| A model judge given the rule | E8 · v3 | 34/119 unauthorized outcomes, 10/23 bluffs and 4/8 control questions granted | Evidence preconditions in the engine: 0/119 | No, evaluation arm |
| Output validation as the only safety net | E4b · v2 | With the basic prompt, 0/70 defective lines were shown only because all 70 fell back, which left 0/56 facts and a 10.85 s p50 turn | Structured prompt with RAG, validator behind it | Validator ships |
| Outcome-consistency check (SemIf judge of the line) | E4c · v2 | Caught 1 of 5 contradictions (5 → 4 of 39), +0.9 s on action turns | Fixed outcome sentence: 12/51 → 0/51 (E4d) | Yes, weak safeguard |
| Free-form epilogue | E6 · v2 | Event errors 20/24, against 6/24 grounded | Deterministic recap with checked model framing | Kept as `epilogue_mode="free"` for comparison only |
| Regex guard and keywords alone | E3 · v2 | Rules and keywords reached 114/161 (lenient). The guard flagged 9/161 inputs and 1/12 unseen phrasings. | Guard as the first layer of the SemIf router | Yes, weak safeguard (first layer, and the route while the model loads) |
| String-level output checks as the detector of wrong content | E9, E10 · v3 | The validator flagged none of 24 lines that were not in character. The secret-pattern detector found 0/274 leaks, and review found 2/90 it missed (one borderline). | Gated retrieval keeps hidden documents out of the retrieved chunks (0/274 retrieved in E10), but the character sheets are not gated and carry some gated content (§6.11.1). State facts come from the engine. | Yes, weak safeguards |
| Hybrid retrieval (RRF) | E12 · v4 | Hit@3 56/87 vs. 65/87 for semantic (p = 0.0225). Blind correct 47/87 vs. 54/87 answerable (p = 0.0266 over 98 paired rows). | Semantic ranking | Selectable, not default |
| Few-shot NPC replies | E13 · v4 | No gain: first attempt 66/70 in both, contradictions 3/69 → 6/70 (n.s.), prompt 759 → 956 tokens. Without the grammar, 69/70 vs. 68/70 schema-valid. | Zero-shot replies, grammar kept | Selectable (`fewshot: true`), off |
| Fine-tuned intent classifiers | E14 · v4 | Validation 0.914–0.927, held-out 0.738–0.751. Every seed (174–184/240) was below the zero-shot router (189/240). | Pretrained router with few-shot examples | No, `tools/finetune/` only |

## Design implications

* Keep authority over the game state out of the model. A model that chose actions was unsafe even with engine checks, while closed labels plus fixed policy and the engine gave 0/103 in E11 · v3 (E4a · v2; E8, E11 · v3; E13 · v4).
* Write facts that must be true deterministically instead of detecting errors afterwards. The consistency check caught 1 of 5 contradictions (E4c · v2), while the fixed outcome sentence cut contradictions from 12/51 (old path with the check) to 0/51 (E4d · v2). In epilogues the deterministic recap was never flagged, and event errors fell from 20/24 to 6/24, all of them in the model's framing (E6 · v2).
* Gate knowledge before ranking. Every ranking mode then inherits the gate: no hidden chunk was returned in any E12 mode (E12 · v4).
* Where an intent error is irreversible, use a decision model with probabilities and a confirmation, even if a generated label is slightly more accurate (E3 · v2, E13 · v4).
* Re-check safety inside game turns after a default changes. The regression check found per067, which led to the trust confirmation (regression check and V4C · v4; §6.16.1, §6.16.3).
* Measure latency in the exported app as well as the harness. E12's harness medians (v4; 3.93 ms for retrieval inside a turn) did not reveal defect B, which added about 0.9 s per semantic turn in the exported v4 game until fix B (§6.13).

## Limits of the evidence

The datasets were authored by AI assistants. Selected results use blind majority labels from AI annotators, and the final E10 review was non-blind. The project tested a small English-language game world with scripted states, small subgroups, and limited seeds. E12 settings were selected on a development split before testing. The v4 production defaults were adopted after comparing test outcomes. The follow-up results reuse those suites and need independent data for a broader estimate.

Each v3 and v4 experiment ran once, with one seed per row in E8, E11, E12 and E13, so run-to-run variance was not estimated. E10, E12's answers and E13's replies force the intent, which tests generation, not routing. Every result is for one dialogue model on one Apple M4 with 24 GB; 8 GB machines are untested (§7). E12–E14 latencies were measured outside the game. The V4C arms ran under different power states, and only its 20-item controls compare them. The trust confirmation rests on one item and was not tested with players. E14's validation and test sets came from different writers, and the cause of its gap was not measured.

Zero observed failures is a result for the measured inputs and detector. Prefer deterministic state changes and player confirmation where an intent error matters. The game can still generate false dialogue, miss a valid intent, or offer the wrong confirmation. [Full threats to validity](EVALUATION.md#9-threats-to-validity) · [Responsible AI and verification scope](RESPONSIBLE_AI.md)
