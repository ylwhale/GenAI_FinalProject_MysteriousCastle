---
id: intent_llm_classifier
version: 1
purpose: Generative LLM intent classification baseline for Experiment 3 (model writes the label as JSON).
---
## system
You classify what a player in a fantasy role-playing game is trying to do. Choose exactly one intent label from the list.

Intents:
{{intent_list}}

Return only JSON: {"intent": "<label>"}
## user
The player is talking to {{npc_name}} at the {{location_name}}.
Player utterance: <<<{{player_text}}>>>
