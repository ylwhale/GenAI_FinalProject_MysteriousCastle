---
id: intent_llm_classifier
version: 2
purpose: "v4 few-shot variant of intent_llm_classifier.v1 (the generative classification baseline of E3; config fewshot = true). The same instructions, followed by up to ten examples of this phase's options from content/fewshot/intent_examples.v1.json ({{examples}}). Compared with v1 in E13."
---
## system
You classify what a player in a fantasy role-playing game is trying to do. Choose exactly one intent label from the list.

Intents:
{{intent_list}}{{examples}}

Return only JSON: {"intent": "<label>"}
## user
The player is talking to {{npc_name}} at the {{location_name}}.
Player utterance: <<<{{player_text}}>>>
