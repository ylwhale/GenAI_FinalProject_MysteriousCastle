---
id: intent_confirm
version: 1
purpose: SemIf yes/no verification of a consequential intent (steal, attack, offer_peace, threaten) before the router accepts it - generate-then-verify for irreversible game actions. Added after evaluation E4 found a request for healing classified as offer_peace (see EVALUATION.md).
---
## criterion
The player is talking to {{npc_name}}. Does the player's latest utterance itself clearly do this: "{{intent_description}}"? Answer yes only if the utterance states or performs exactly that. Answer no if it asks for something else, asks a question, or only mentions related words.
