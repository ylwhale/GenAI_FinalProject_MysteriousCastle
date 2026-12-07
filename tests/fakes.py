"""Scripted stand-in for LocalLLM so workflow logic is testable without a model."""
import json
import re

from backend.ai.llm import GenResult, LLMBusy, LLMUnavailable


class FakeLLM:
    name = "fake.gguf"

    def __init__(self, world, intent_fn=None, reply_fn=None, respect=True, status="ready", confirm=True, consistent=True):
        self.world = world
        self.intent_fn = intent_fn or (lambda text: "small_talk")
        self.reply_fn = reply_fn or (lambda prompt, n: json.dumps({"line": "So it is, stranger.", "emotion": "neutral"}))
        self.respect = respect
        self.confirm = confirm  # answer to the consequential-intent confirmation (intent_confirm.v1)
        self.consistent = consistent  # answer to the outcome-consistency check (outcome_consistency.v1)
        self.status = status
        self.prompts: list[str] = []
        self.generate_calls = 0
        self.timeout = False
        self.busy = False

    @property
    def ready(self):
        return self.status == "ready"

    def _check(self):
        if not self.ready:
            raise LLMUnavailable(self.status)
        if self.busy:
            raise LLMBusy("busy")

    def option_logits(self, prompt, options, wait_s=20.0):
        self._check()
        self.prompts.append(prompt)
        user = prompt.split("<|im_start|>user\n", 1)[1].split("<|im_end|>", 1)[0]
        payload = json.loads(user)
        descs = [o["description"] for o in payload["options"]]
        if descs[0].startswith("Yes:") and "Answer yes only if the utterance" in payload["criterion"]:
            target = 0 if self.confirm else 1  # consequential-intent confirmation
        elif descs[0].startswith("Yes:") and "character_reply" in payload["evidence"]:
            target = 0 if self.consistent else 1  # outcome-consistency check
        elif descs[0].startswith("Yes:"):  # respect judgement
            target = 0 if self.respect else 1
        else:
            utterance = payload["evidence"]["player_latest_utterance"]
            wanted = self.world.intents[self.intent_fn(utterance)]
            target = descs.index(wanted) if wanted in descs else 0
        return [9.0 if i == target else 1.0 for i in range(len(options))], {"input_tokens": len(prompt) // 4, "seconds": 0.01}

    def generate(self, prompt, **kwargs):
        self._check()
        self.prompts.append(prompt)
        self.generate_calls += 1
        text = self.reply_fn(prompt, self.generate_calls)
        return GenResult(text, len(prompt) // 4, 20, 0.01, timed_out=self.timeout)

    def info(self):
        return {"status": self.status, "model": self.name}


def keyword_intent(text):
    t = text.lower()
    rules = [("offer the rune", "offer_peace"), ("peace", "offer_peace"), ("attack", "attack"), ("steal", "steal"),
             ("grab", "steal"), ("fool", "threaten"), ("sorry", "apologize"), ("key", "request_item"),
             ("curse", "offer_help"), ("verse", "ask_hint"), ("brazier", "ask_hint"), ("library", "ask_hint"),
             ("what should", "ask_hint"), ("who", "ask_lore"), ("history", "ask_lore")]
    for needle, intent in rules:
        if needle in t:
            return intent
    return "small_talk"


def story_intent(text):
    """keyword_intent for the v3 story: the game's own keyword classifier over every intent (the first match wins,
    so the FakeLLM picks the same option the model-less fallback would; an option not offered falls to the first)."""
    from backend.ai.classify import KEYWORDS
    for intent, rx in KEYWORDS:
        if rx.search(text):
            return intent
    return "small_talk"


# What the player says to make each NPC action happen through the dialogue graph (v3 routes, tests/conftest.py).
# Every line is classified by the keyword fallback alone (use_llm=False), so the quest is completable without a model.
UTTERANCES = {
    "give_iron_key": "Please, good knight, I have come to lift the curse. May I have the key?",
    "reveal_fountain_hint": "How do I get into the library?",
    "reveal_brazier_order": "How do I open the reliquary?",
    "hollow_knight_remembers": "Your name is Gareth Vane. Remember who you were.",
    "fight_hollow_knight": "I attack you!",
    "reveal_passage": "Look at this royal decree, Tomas.",
    "aldric_confesses": "I carry the journal, the crystal and the decree. Confess what you did on the Hollow Night.",
    "forgive_aldric": "I forgive you, Sir Aldric.",
    "condemn_aldric": "I condemn you for your part in the lie.",
    "enlist_aldric": "Help me end the curse and make it right.",
    "acknowledge_sacrifice": "I saw your memory. You bound the darkness to save us all.",
    "negotiate_shadow": "I offer you the Rune of Dawn. Rest now.",
}


def walk_route(svc, graph, route):
    """Play a route: player steps through the engine, NPC actions through dialogue turns (verdicts through the
    confirmation the client shows). Returns the dialogue results; asserts that each NPC action was applied."""
    from backend.ai.workflow import CONFIRM_ACTIONS, resolve_confirmation, run_dialogue
    results = []
    for action, args, actor in route:
        if actor == "player":
            out = svc.engine.apply(action, args)
            assert out.ok, (action, args, out.reason, out.message)
            continue
        before = svc.engine.state.to_dict()
        r = run_dialogue(graph, svc, actor, UTTERANCES[action])
        if action in CONFIRM_ACTIONS:
            assert r["applied_action"] is None and r["confirm"] and r["confirm"]["action"] == action, (action, r["intent"])
            after = svc.engine.state.to_dict()
            assert {k: v for k, v in after.items() if k not in ("memory", "turn")} == \
                   {k: v for k, v in before.items() if k not in ("memory", "turn")}, "a pending verdict changes nothing"
            results.append(r)
            r = resolve_confirmation(svc, r["confirm"], True)
        assert r["applied_action"] == action, (action, r["intent"], r["diagnostics"]["proposal"], r["diagnostics"]["action_reject"])
        results.append(r)
    return results
