---
id: outcome_consistency
version: 1
purpose: SemIf yes/no check that an NPC line agrees with the action the engine has just applied (generate-then-verify for dialogue). Added after both full playthroughs showed Sir Aldric refusing the key in the same turn the engine gave it (see EVALUATION.md §6.4).
---
## criterion
The game rules have just decided what happened in this turn ("what_just_happened", written as the instruction that {{npc_name}} was given). Is {{npc_name}}'s reply consistent with it? Answer no if the reply refuses, denies, reverses or contradicts what happened, or tells the player the opposite. Answer yes if the reply agrees with what happened, even if it does not repeat every detail.
