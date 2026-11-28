from __future__ import annotations

import pytest

from foodbench.harness import (
    MockAdapter,
    ModelAdapter,
    build_prompt,
    parse_response,
    run_benchmark,
)


def test_prompt_contains_question_and_options_but_not_source(mcq_item):
    prompt = build_prompt(mcq_item)
    assert mcq_item["question"] in prompt
    assert "A. 41°F" in prompt
    assert "example.org" not in prompt
    assert '{"answer": "<option letter>"}' in prompt


def test_parse_response_handles_fenced_json_and_prose():
    assert parse_response('```json\n{"answer": "A"}\n```') == "A"
    assert parse_response('The answer is {"answer": [0, 2, 1]}') == [0, 2, 1]


def test_parse_response_rejects_non_json():
    with pytest.raises(ValueError, match="answer"):
        parse_response("I think it is 41°F.")


def test_run_with_mock_adapter_offline(mcq_item):
    results = run_benchmark([mcq_item], MockAdapter('{"answer": "A"}'))
    assert results["aggregate"]["weighted_accuracy"] == 1.0
    assert results["parse_errors"] == []
    assert results["model"] == "MockAdapter"


def test_unparseable_response_is_logged_not_raised(mcq_item):
    results = run_benchmark([mcq_item], MockAdapter("no json here"))
    assert results["aggregate"]["weighted_accuracy"] == 0.0
    assert len(results["parse_errors"]) == 1


def test_adapter_error_is_logged_not_raised(mcq_item):
    class BoomAdapter(ModelAdapter):
        def generate(self, prompt: str) -> str:
            raise RuntimeError("network down")

    results = run_benchmark([mcq_item], BoomAdapter())
    assert results["aggregate"]["weighted_accuracy"] == 0.0
    assert "adapter error" in results["parse_errors"][0]["error"]
