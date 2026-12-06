"""SemIf direct option scoring, re-implemented in-process.

Protocol reproduced from SemIf-OpenJev (MIT, TheoLeeCJ): system prompt
DIRECT_SYSTEM, user turn = JSON {evidence, criterion, options[{letter,
description}]}, chat template with thinking disabled, then ONE forward pass
and a softmax over the next-token logits of the option letters. No token is
sampled, so the output can only be one of the declared options.

Differences from the HW7 integration (which shelled out to `semif-score`):
the model stays loaded (no 8 s reload per decision), and prompts are
tokenised by the GGUF's own tokenizer, so no Hugging Face download is needed
offline. Scores are conditional option scores, not calibrated confidence.
"""
from __future__ import annotations

import json
import math
import time

from .llm import LocalLLM, chatml
from .prompts import load_prompt

LETTERS = "ABCDEFGHIJKLMNOP"


def softmax(values: list[float]) -> list[float]:
    if len(values) < 2 or any(not math.isfinite(v) for v in values):
        raise ValueError("need at least two finite scores")
    peak = max(values)
    weights = [math.exp(v - peak) for v in values]
    total = sum(weights)
    return [w / total for w in weights]


def build_decision_prompt(evidence, criterion: str, options: list[dict]) -> str:
    if not 2 <= len(options) <= len(LETTERS):
        raise ValueError("options must contain 2-16 entries")
    ids = [o["id"] for o in options]
    if len(ids) != len(set(ids)):
        raise ValueError("option ids must be unique")
    template = load_prompt("decision_semif_direct.v1")
    payload = {
        "evidence": evidence,
        "criterion": criterion,
        "options": [{"letter": LETTERS[i], "description": o["description"]} for i, o in enumerate(options)],
    }
    system = template.render("system")
    user = template.render("user", payload=json.dumps(payload, ensure_ascii=False))
    return chatml(system, user)


def decide(llm: LocalLLM, evidence, criterion: str, options: list[dict], wait_s: float = 20.0) -> dict:
    """Return {"choice", "scores", "input_tokens", "seconds"}; raises if the model is unavailable."""
    started = time.perf_counter()
    prompt = build_decision_prompt(evidence, criterion, options)
    logits, meta = llm.option_logits(prompt, list(LETTERS[: len(options)]), wait_s=wait_s)
    probs = softmax(logits)
    ids = [o["id"] for o in options]
    best = max(range(len(ids)), key=probs.__getitem__)
    # Same strict post-check as HW7 interpret_decision_result: output must align with the declared options.
    if len(probs) != len(ids) or not all(0.0 <= p <= 1.0 for p in probs):
        raise ValueError("decision output does not align with options")
    return {
        "choice": ids[best],
        "scores": {i: round(p, 4) for i, p in zip(ids, probs)},
        "margin": round(sorted(probs)[-1] - sorted(probs)[-2], 4),
        "input_tokens": meta["input_tokens"],
        "seconds": round(time.perf_counter() - started, 3),
        "engine": f"semif-direct@{llm.name}",
    }
