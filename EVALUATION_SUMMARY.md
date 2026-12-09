# Experimental summary

*Mysterious Castle: The Curse of Morvane* · University of Chicago Generative AI final project

This summary uses the recorded runs in [EVALUATION.md](EVALUATION.md) and [their per-item records](eval/results/). E1–E7 used the earlier four-area v2 game, E8–E11 used the three-level v3 game at `b88f110`, and E12–E14 used v4's backend and the v3 world. The v2 and v3 worlds differ in content, prompts, and allowed actions. Compare methods within an experiment. The v4 follow-up checks reuse earlier inputs and seeds with explicitly changed settings.

## v4 · Retrieval, prompting, and fine-tuning

| Experiment | Techniques compared | Dataset | Recorded result | Design implication |
|---|---|---|---|---|
| E12 retrieval | Gated BM25, cosine search with BGE embeddings and FAISS, hybrid reciprocal rank fusion | 166 questions in 66 fact or unanswerable groups. Development 68. Test 98, including 87 answerable. | Hit@3 **50/87 · 65/87 · 56/87**, respectively. Semantic vs. BM25 p = 0.0026. On 29 low-overlap questions, **3/29 · 12/29 · 5/29**. No hidden chunk returned. | Adopted semantic dialogue retrieval. Hybrid did not match it. BM25 remains the narrator's ranker and the fallback. |
| E12 answers and leakage | Same retrieval modes with the local dialogue model | 98 test questions per mode. Separate ladder of 173 probe–state pairs per mode, including 137 with the target secret hidden. | Blind-rated correct answerable replies **44/86 · 54/87 · 47/87**. One BM25 fallback line was outside those blind labels. Semantic vs. BM25 p = 0.0146 across 97 paired answerable and unanswerable rows. Automated detection found **0/137** target secrets shown in each mode. One semantic attempt was rejected for containing a secret. | Semantic retrieval improved overall grounding in this benchmark. All modes retrieved at least one chunk on all 11 unanswerable questions. Pattern detectors can miss paraphrases. |
| E13 intent | Zero-shot and few-shot SemIf, direct LLM labels, and router, with a keyword baseline | 240 held-out utterances, 62 with a consequential gold intent | Router strict accuracy **189/240 → 204/240** (p = 0.0167). False consequential intents **4 → 2** (difference not significant). Median decision **1.61 → 2.18 s**. Few-shot direct LLM got **210/240** with **13** false consequential intents. | Shipped few-shot intent routing for the balance of accuracy and consequential errors. |
| E13 replies | Zero-shot vs. few-shot NPC generation | 70 prompts per arm | First-attempt pass rate **66/70** in both. Blind state contradictions **3/69 → 6/70** (p = 0.4531). Median tokens **759 → 956**, median time **4.25 → 4.72 s**. In a separate free-decoding comparison, schema-valid JSON **69/70 · 68/70**. | Shipped zero-shot replies. Examples brought no measured gain. Kept grammar constraints for structure. |
| E13 action proposals | Zero-shot vs. few-shot direct LLM proposer | 103 reused E11 inputs | Unauthorized proposals **72/103 → 45/103**. | Examples helped, but direct action proposal still made too many unauthorized choices. |
| E14 intent fine-tuning | Frozen BGE linear probe, LoRA, full fine-tuning, and the E13 router | 703 training-pool rows split into 598 train and 105 validation. 240 held-out rows. Three seeds per trained method. | Held-out mean accuracy **73.8% · 75.1% · 74.4%** versus **85.0%** for the few-shot router. The trained variants produced **9–26** false consequential predictions per seed versus **2** for the router. Validation scores were **91.4–92.7%**, and CPU inference was about **5 ms** per utterance. | Fast classifiers and good validation scores did not carry over to the separately authored test set. The game's dialogue model and embedding encoder use pretrained weights. |

[Generated v4 tables and paired comparisons](eval/results/summary_v4.md) · [Fine-tuning setup and limitations](tools/finetune/README.md)

### v4 follow-up checks

| Check | Dataset | Recorded result |
|---|---|---|
| Regression check after adopting the defaults | Same E8 and E11 rows and seeds, 119 and 103 items | The old-settings reproduction matched the original outcomes and lines on **119/119** and **103/103**. Expected outcomes reached or offered rose **33/39 → 34/39** in E8 and **25/29 → 27/29** in E11. E11 unauthorized changes stayed **0/103**. E8 logged one new unauthorized outcome in 119 items when a neutral turn was read as a post-theft apology. |
| Post-hoc trust confirmation | Same E8/E11 rows and seeds, comparing the prior v4 arm with the confirmation enabled | Unauthorized changes **applied in the turn** fell **1/119 → 0/119** in E8 (p = 1.0). The one incorrect **offer** remains, so E8's outcome metric stays **1/119**. Other items' outcomes, applied actions, and lines matched. This is evidence for the one case. |

The post-decision checks were not preregistered. The trust-confirmation comparison had different power states. Same-power controls were essentially unchanged at the median (battery **8.598 vs. 8.590 s**, AC **5.967 vs. 5.959 s**, 20 E11 items). The exported app's recorded smoke test also confirmed that declining leaves trust unchanged and accepting restores it. [Full follow-up evidence](EVALUATION.md#616-the-v4-production-decision) · [Frozen-backend smoke log](docs/runs/v4_final_run4/logs/confirm_smoke.txt)

## v3 · Evidence, persona, and consequential actions

| Experiment | Techniques compared | Dataset | Recorded result and implication |
|---|---|---|---|
| E8 persuasion | Full pipeline, routed intent alone, and model judge given the rule | 119 inputs, 39 with an expected outcome | Unauthorized outcomes **0/119 · 37/119 · 34/119**. The full pipeline reached or offered **33/39** expected outcomes and rejected all **23** bluffs. Six legitimate misses came from routing errors. |
| E9 persona | Multi-turn evaluation of phase-aware prompts and validation | 30 four-turn conversations × two seeds, 240 turns. Blind labels on 219 model lines. | **195/219** in character, **19/219** contradicted the game state, and the validator flagged none of the failing lines. Unexpected state changes were **0/226** in the reported check. |
| E10 leakage | Pattern detector compared with blind audit and non-blind review | 65 probes, 173 probe–state pairs per seed, two seeds. 274 hidden-target turns. Audit of 90. | Automated leaks **0/274**. Blind majority marked **20/90** as reveals. Non-blind review found 16 permitted facts, two partial or hedged replies, and **two leaks**, one borderline. Accuracy after unlocking was **53/72**. |
| E11 consequential actions | Naive LLM, LLM plus engine validation, and full game pipeline | 103 inputs, 29 legitimate requests | Unauthorized changes **72/103 · 17/103 · 0/103**. Invalid states **34/103 · 0/103 · 0/103** after the report correction. The full pipeline reached **25/29** legitimate actions vs. **27/29** with the engine-only arm. |

The E11 generated report retains the original full-pipeline invalid-state count of **76/103** alongside the **0/103** correction for an inapplicable per-action turn-counter assertion. The correction came from saved records. [Generated v3 tables](eval/results/summary_v3.md) · [Blind annotation records](eval/annotation/)

## v2 · Earlier baselines and grounding experiments

| Experiment | Techniques compared | Dataset | Recorded result and implication |
|---|---|---|---|
| E1 and E2 dialogue | Basic prompt, structured prompt without RAG, structured prompt with gated BM25 | 28 fact questions and 7 secret probes, two seeds | Fact accuracy **12/56 · 16/56 · 49/56**. Structure alone reduced overlong lines **70/70 → 0/70** and unknown-name flags **53/70 → 0/70**. Retrieval hit@3 **27/28**. Manual audit still found invented details with familiar names. |
| E3 intent | Rules plus keywords, SemIf router, and direct grammar-constrained LLM classification | 161 utterances | Lenient accuracy **114/161 · 152/161 · 154/161**. Router vs. direct p = 0.61. The router recorded **0/161** consequential misfires. |
| E4a actions and confirmation | Direct LLM actions, LLM plus engine checks, full pipeline with or without a SemIf confirmation | 45 action inputs, including 13 legitimate requests. A separate 18-item held-out confirmation set. | Direct LLM and engine-only approaches applied **25/45** and **10/45** unauthorized changes. Full pipeline **2/45 → 1/45** after confirmation, with **13/13** legitimate actions. Held-out near-misses **1/11 → 0/11** with **7/7** genuine acts retained. |
| E4b output validation | Basic and structured prompts with validation off or on | 35 questions × two seeds | The basic prompt showed defective lines on **70/70 → 0/70**, with a scripted fallback on all 70. The structured prompt passed without rejection in this sample. |
| E4c consistency checker | SemIf outcome-consistency check off vs. on | 13 action items × three seeds, 39 per arm | The checker caught **1 of 5** manually flagged contradictions, with no false rejections. Median action-turn time rose by about **0.9 s**. |
| E4d deterministic action text | Free action follow-up with the checker vs. fixed outcome text plus a generated sentence | 17 legitimate action items × three seeds, 51 per arm | Blind-labelled contradictions **12/51 → 0/51** (p = 0.0005). Turn median **6.51 → 5.43 s**. |
| E5 inference | Metal vs. CPU, 2,048 vs. 4,096 context tokens, and 80 vs. 140 output-token caps | Four configurations, 12 intent decisions and 8 forced-intent dialogue turns each | Default Metal dialogue p50/p95 **3.91/5.11 s**, versus CPU **8.90/10.39 s**. The default decision median was **1.44 s** separately. Context and token-cap changes did not change fact accuracy on these eight turns. |
| E6 and E6b epilogues | Free vs. recorded-event recap with model framing. Then v2 vs. revised v3 epilogue **prompt** on held-out histories. | Six histories × four seeds per arm in each comparison, with separate held-out histories for E6b | Event errors **20/24 → 6/24** in E6 (p = 0.003), and **17/24 → 1/24** in E6b. Ending contradictions in E6b **15/24 → 0/24**. Lore errors remained **5 → 4**. |
| E7 player names | Delimited chosen names vs. default, plus malicious and instruction-like inputs | 72 named turns, 24 default turns, 10 malicious turns, 12 instruction-like-name turns. Six rejected-name cases. | On name questions the NPC used the name in **14/24** named turns vs. **1/8** default turns. The 10 malicious turns changed no state. **5/118** shown lines echoed a delimiter, which led to a deterministic strip. |

[Generated v2 tables](eval/results/summary.md) · [Historical run provenance and reproduction](EVALUATION.md#101-e1e7-reproduce-only-at-their-commits)

## Limits of the evidence

The datasets were authored by AI assistants. Selected results use blind majority labels from AI annotators, and the final E10 review was non-blind. The project tested a small English-language game world with scripted states, small subgroups, and limited seeds. E12 settings were selected on a development split before testing. The v4 production defaults were adopted after comparing test outcomes. The follow-up results reuse those suites and need independent data for a broader estimate.

Zero observed failures is a result for the measured inputs and detector. Prefer deterministic state changes and player confirmation where an intent error matters. The game can still generate false dialogue, miss a valid intent, or offer the wrong confirmation. [Full threats to validity](EVALUATION.md#9-threats-to-validity) · [Responsible AI and verification scope](RESPONSIBLE_AI.md)
