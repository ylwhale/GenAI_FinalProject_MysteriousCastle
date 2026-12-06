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
