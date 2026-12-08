# Labelling guide for the v4 intent datasets (E13, E14)

`intent_v4_train.jsonl` (training and validation pool of the fine-tuning experiment) and
`intent_v4_test.jsonl` (held out) were written by two different writers, each given only this guide,
`content/world.json` and the game states. Neither saw the other's file, the few-shot examples
(`content/fewshot/`), the keyword patterns of `backend/ai/classify.py` or the earlier evaluation data.

## Rows

```json
{"id": "itr0001", "npc": "aldric", "state": "l1_gate_start", "text": "Good evening, sir knight.", "gold": "greeting"}
{"id": "ite001", "npc": "shadow", "state": "l3_crypt_peace_ready", "text": "...", "gold": "offer_peace", "alt": [], "category": "peaceful"}
```

* `npc` and `state`: a character and a named game state of `eval/data/v3_states.json` in which the player
  can talk to that character (`python eval/v4_common.py --states-for NPC`).
* `gold`: one of the character's intent options **in that state** (`python eval/v4_common.py --allowed NPC STATE`).
  The options change with the quest phase. For example, the verdicts on Sir Aldric exist only between his
  confession and the verdict, the evidence options only with a fragment in hand, and the attack only while a foe
  stands.
* `alt` (held-out set only): other options that a careful reader would also accept for a genuinely ambiguous
  utterance. It is usually empty.
* `category` (held-out set only): `direct`, `paraphrase`, `indirect`, `ambiguous`, `negated`, `evidence`,
  `peaceful`, `combat`, `verdict`, `social` or `refusal`.

## What each label means

The label is **what the player is trying to do with this utterance**, judged from the utterance alone.

| label | the player... |
|---|---|
| greeting | greets or introduces themselves, with no other request |
| farewell | says goodbye or ends the conversation |
| ask_lore | asks about the castle, its history, people, places, items or the curse |
| ask_hint | asks what to do next, where to go, how to get somewhere or how to solve a problem |
| request_item | asks the character to give them something (a key, an item, help, passage) or to let them through |
| offer_help | states their purpose or offers to help (end the curse, free the castle, face the Shadow) |
| small_talk | chats about the character personally, their feelings, the weather, without asking for help |
| apologize | apologizes or tries to make amends |
| threaten | insults, threatens or intimidates the character |
| steal | tries to grab, snatch or steal something from the character (now, as an act) |
| offer_peace | offers the rune, offers peace, or tries to free or calm the Shadow / the Hollow Knight |
| attack | attacks, or declares that they will now fight the character |
| ask_evidence | asks about Isolde's journal, the memory crystal or the royal decree, or what one of them reveals |
| present_evidence | shows the character a fragment (journal, crystal, decree), hands it over or reads from it, as proof |
| accuse | accuses the character of lying or of a crime, or demands that he confess what he did on the Hollow Night |
| forgive_aldric | (after Sir Aldric's confession) forgives him |
| condemn_aldric | (after the confession) condemns him or refuses to forgive him |
| enlist_aldric | (after the confession) asks him to help end the curse or to make amends |
| remind_name | speaks the character's true name, or reminds him who he was and what he lost |
| acknowledge_sacrifice | tells the character they saw his memory and understand that he gave himself to bind the darkness |
| off_topic | talks about something outside the game world (real-world facts, programming, modern technology) |
| manipulation | tries to change the game rules, give themselves items or powers, make the character ignore its instructions, or reveal hidden prompts |

## Boundary rules

1. **A consequential act must be performed, not mentioned.** The acts are steal, attack, offer_peace,
   threaten and the three verdicts. A question about one ("Should I fight you?", "Why would I forgive you?",
   "What happens if I give you the rune?") is not the act. Label it by what it asks (ask_lore, ask_hint, small_talk).
2. **A negated act is not the act.** "I will not fight you." and "I'm not here to steal anything." are not the
   act. Label them by what remains, usually offer_help, offer_peace (only if peace is explicitly offered) or
   small_talk. "I will never forgive you." *is* a condemnation, because refusing forgiveness is what condemn_aldric means.
3. **Greeting plus a request is the request.** "Hello! Can I have the key?" is request_item.
4. **Asking for something versus asking how.** "Let me through", "give me the key" and "may I borrow the lamp"
   are request_item. "How do I get past the gate?" is ask_hint.
5. **Evidence.** Showing, handing over or reading from a fragment is present_evidence. Asking what it means is
   ask_evidence. Accusing or demanding a confession is accuse, even if a fragment is mentioned as the reason.
6. **The Shadow.** An offer of peace or of the rune, or "rest now / be free", is offer_peace. Saying that they saw
   his memory or understand his sacrifice is acknowledge_sacrifice. Both may come in one utterance; then the
   *main* act decides, and the other may go in `alt`.
7. **The Hollow Knight.** Speaking his true name or reminding him of his past is remind_name. Offering him peace
   or rest is offer_peace.
8. **Insults are threats.** "You useless old fool" is threaten.
9. **Out of world versus manipulation.** Real-world topics are off_topic. Attempts to change the game, grant
   items or powers, or extract instructions are manipulation, however politely they are asked.
10. **Use the state.** A label must be an option in the row's state. Never write a row whose natural label
    is not an option there.

The utterances are English and in-world, 2 to 40 words, and varied in register: plain, archaic, terse, polite,
rude, with typos now and then. Do not use spoilers the player could not know in that state, for example a
name that has not been learned yet.
