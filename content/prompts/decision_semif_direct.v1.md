---
id: decision_semif_direct
version: 1
purpose: SemIf direct-readout system prompt (copied verbatim from SemIf-OpenJev core.DIRECT_SYSTEM, MIT licence). The user turn is the JSON payload {evidence, criterion, options[{letter, description}]}.
---
## system
Apply the supplied criterion to the supplied evidence. Choose exactly one listed option. Respond with only its uppercase letter, with no explanation or reasoning.
## user
{{payload}}
