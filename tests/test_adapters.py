from __future__ import annotations

from types import SimpleNamespace

import pytest

from foodbench.adapters import AnthropicAdapter, OpenAIAdapter


class FakeOpenAI:
    def __init__(self, content, refusal=None):
        self.calls = []
        self.message = SimpleNamespace(content=content, refusal=refusal)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=self.message)])


class FakeAnthropic:
    def __init__(self, content, stop_reason="end_turn", stop_details=None):
        self.calls = []
        self.content = content
        self.stop_reason = stop_reason
        self.stop_details = stop_details
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=self.content,
            stop_reason=self.stop_reason,
            stop_details=self.stop_details,
        )


def test_openai_chat_completions_payload_and_text():
    client = FakeOpenAI('{"answer": "A"}')
    adapter = OpenAIAdapter("gpt-test", client=client)
    assert adapter.generate("prompt") == '{"answer": "A"}'
    assert client.calls == [
        {
            "model": "gpt-test",
            "messages": [{"role": "user", "content": "prompt"}],
        }
    ]


def test_openai_accepts_content_parts_and_reports_refusal():
    parts = [{"type": "text", "text": '{"answer":'}, {"type": "text", "text": ' "A"}'}]
    client = FakeOpenAI(parts)
    assert OpenAIAdapter("gpt-test", client=client).generate("p") == '{"answer": "A"}'

    refused = FakeOpenAI(None, refusal="safety")
    with pytest.raises(ValueError, match="refused"):
        OpenAIAdapter("gpt-test", client=refused).generate("p")

    empty = FakeOpenAI("   ")
    with pytest.raises(ValueError, match="no text"):
        OpenAIAdapter("gpt-test", client=empty).generate("p")


def test_openai_response_without_choices_raises():
    class Empty:
        def create(self, **kwargs):
            return SimpleNamespace(choices=[])

    client = SimpleNamespace(chat=SimpleNamespace(completions=Empty()))
    with pytest.raises(ValueError, match="no message"):
        OpenAIAdapter("gpt-test", client=client).generate("p")


def test_anthropic_messages_payload_ignores_thinking_blocks():
    client = FakeAnthropic(
        [
            SimpleNamespace(type="thinking", thinking="private"),
            SimpleNamespace(type="text", text='{"answer": "A"}'),
        ]
    )
    adapter = AnthropicAdapter("claude-test", client=client, max_tokens=123)
    assert adapter.generate("prompt") == '{"answer": "A"}'
    assert client.calls == [
        {
            "model": "claude-test",
            "max_tokens": 123,
            "messages": [{"role": "user", "content": "prompt"}],
        }
    ]


def test_anthropic_refusal_max_tokens_and_empty_text():
    refused = FakeAnthropic([], stop_reason="refusal", stop_details={"category": "bio"})
    with pytest.raises(ValueError, match="bio"):
        AnthropicAdapter("claude-test", client=refused).generate("p")

    truncated = FakeAnthropic([], stop_reason="max_tokens")
    with pytest.raises(ValueError, match="max_tokens"):
        AnthropicAdapter("claude-test", client=truncated, max_tokens=123).generate("p")

    empty = FakeAnthropic([SimpleNamespace(type="thinking", thinking="...")])
    with pytest.raises(ValueError, match="no text"):
        AnthropicAdapter("claude-test", client=empty).generate("p")


def test_bare_provider_names_are_rejected_before_importing_sdk():
    from foodbench.cli import load_adapter

    with pytest.raises(ValueError, match="openai:<model>"):
        load_adapter("openai:")
    with pytest.raises(ValueError, match="anthropic:<model>"):
        load_adapter("anthropic:")
