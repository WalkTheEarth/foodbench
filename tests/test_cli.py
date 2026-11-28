from __future__ import annotations

import json

import pytest

from foodbench.cli import main


def test_limit_filters_items_and_writes_results(tmp_path):
    output = tmp_path / "results.json"
    code = main(
        [
            "run",
            "--model",
            "mock",
            "--pillar",
            "safety",
            "--limit",
            "2",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    results = json.loads(output.read_text(encoding="utf-8"))
    assert results["n_items"] == 2
    assert results["n_scored"] == 2
    assert set(results["per_pillar"]) == {"safety"}


def test_limit_must_be_positive(tmp_path):
    with pytest.raises(SystemExit):
        main(
            [
                "run",
                "--model",
                "mock",
                "--limit",
                "0",
                "--output",
                str(tmp_path / "results.json"),
            ]
        )


def test_style_flags_select_openai_wire_format(monkeypatch, tmp_path):
    import foodbench.cli as cli
    from foodbench.harness import ModelAdapter

    captured = {}

    class FakeAdapter(ModelAdapter):
        def __init__(self, model, **kwargs):
            captured.update(model=model, **kwargs)

        def generate(self, prompt: str) -> str:
            return '{"answer": "A"}'

    monkeypatch.setattr(cli, "OpenAIAdapter", FakeAdapter)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret")
    output = tmp_path / "results.json"
    code = cli.main(
        [
            "run",
            "--api-style",
            "openai",
            "--model",
            "deepseek-flash",
            "--base-url",
            "https://api.deepseek.com",
            "--api-key-env",
            "DEEPSEEK_API_KEY",
            "--pillar",
            "safety",
            "--limit",
            "1",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    assert captured == {
        "model": "deepseek-flash",
        "base_url": "https://api.deepseek.com",
        "api_key": "secret",
    }
    assert json.loads(output.read_text(encoding="utf-8"))["n_items"] == 1


def test_style_flags_select_anthropic_wire_format(monkeypatch, tmp_path):
    import foodbench.cli as cli
    from foodbench.harness import ModelAdapter

    captured = {}

    class FakeAdapter(ModelAdapter):
        def __init__(self, model, **kwargs):
            captured.update(model=model, **kwargs)

        def generate(self, prompt: str) -> str:
            return '{"answer": "A"}'

    monkeypatch.setattr(cli, "AnthropicAdapter", FakeAdapter)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret")
    output = tmp_path / "results.json"
    code = cli.main(
        [
            "run",
            "--api-style",
            "anthropic",
            "--model",
            "deepseek-flash",
            "--base-url",
            "https://api.deepseek.com/anthropic",
            "--auth-token-env",
            "DEEPSEEK_API_KEY",
            "--pillar",
            "safety",
            "--limit",
            "1",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    assert captured == {
        "model": "deepseek-flash",
        "base_url": "https://api.deepseek.com/anthropic",
        "api_key": None,
        "auth_token": "secret",
    }
    assert json.loads(output.read_text(encoding="utf-8"))["n_items"] == 1
