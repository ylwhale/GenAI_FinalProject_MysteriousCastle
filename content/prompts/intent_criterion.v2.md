---
id: intent_criterion
version: 2
purpose: "v4 few-shot variant of intent_criterion.v1 for SemIf intent classification (config fewshot = true). The same criterion, followed by up to ten examples from content/fewshot/intent_examples.v1.json ({{examples}}, rendered by backend/ai/fewshot.py with the letters of the current option list; only examples whose intent is an option of the quest phase are shown, so no example names a later choice). Compared with v1 in E13 (EVALUATION.md §6.14)."
---
## criterion
Which option best describes what the player is trying to do with their latest utterance to {{npc_name}}? Judge only the player's latest utterance; earlier dialogue is context.{{examples}}
