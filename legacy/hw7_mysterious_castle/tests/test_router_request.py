"""Regression tests for OpenRouter's actual outbound Chat Completions payload.

No API requests are made: OpenAI's client is replaced with a small fake.
"""
from types import SimpleNamespace

import pytest

from ai.narration import generate_narration_via_router
from game.state import new_game


@pytest.mark.parametrize("tier", ["default", "low", "medium", "high"])
def test_openrouter_valid_roles_and_tier(monkeypatch, tier):
    import openai

    sent = []

    def create(**kwargs):
        sent.append(kwargs)
        return SimpleNamespace(
            model="test/selected-model",
            choices=[SimpleNamespace(message=SimpleNamespace(content="The knight spoke."))],
            model_dump=lambda: {"usage": {"total_tokens": 42}},
        )

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-fake")
    monkeypatch.setenv("OPENROUTER_COST_TIER", tier)
    monkeypatch.setattr(openai, "OpenAI", FakeClient)

    story, metrics = generate_narration_via_router(
        new_game(), "The knight trusts you and gives you an iron key."
    )

    assert story == "The knight spoke."
    assert metrics["selected_model"] == "test/selected-model"
    assert len(sent) == 1
    assert sent[0]["model"] == "openrouter/auto"
    assert [message["role"] for message in sent[0]["messages"]] == [
        "system", "user"
    ]
    if tier == "default":
        assert "extra_body" not in sent[0]
    else:
        assert sent[0]["extra_body"] == {
            "plugins": [{"id": "auto-router", "cost_tier": tier}]
        }
