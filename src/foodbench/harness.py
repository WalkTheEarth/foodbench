"""Model-agnostic harness: prompt construction, adapters, and defensive parsing."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

from .scoring import summarize

logger = logging.getLogger("foodbench")


class ModelAdapter(ABC):
    """Implement ``generate`` to plug in any model or API."""

    @abstractmethod
    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class MockAdapter(ModelAdapter):
    """Offline adapter for tests and smoke runs."""

    def __init__(self, response: str = '{"answer": "A"}'):
        self.response = response

    def generate(self, prompt: str) -> str:
        return self.response


def build_prompt(item: dict) -> str:
    lines = [
        "Answer this food-knowledge benchmark item.",
        f"Item ID: {item['id']}",
        "",
        item["question"],
    ]
    if item["format"] in ("mcq", "ordering"):
        lines.append("")
        lines.append("Options:")
        for index, option in enumerate(item["options"]):
            lines.append(f"{chr(ord('A') + index)}. {option}")
        lines.append("")
        if item["format"] == "mcq":
            lines.append('Return only JSON: {"answer": "<option letter>"}.')
        else:
            lines.append(
                'Return only JSON: {"answer": ["<option letter>", ...]} '
                "listing every option once, first to last."
            )
    elif item["format"] in ("numeric", "constraint"):
        lines.append("")
        lines.append('Return only JSON: {"answer": <number>} (no units in the value).')
    else:
        lines.append("")
        lines.append('Return only JSON: {"answer": "<short phrase>"}.')
    lines.append("Do not include explanations or markdown.")
    return "\n".join(lines)


def parse_response(text: str) -> Any:
    """Extract the ``answer`` value from the first JSON object in a response."""
    if not isinstance(text, str):
        raise ValueError("adapter returned a non-string response")
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and "answer" in obj:
            return obj["answer"]
    raise ValueError("no JSON object with an 'answer' key")


def run_benchmark(
    items: list[dict], adapter: ModelAdapter, model: str | None = None
) -> dict:
    answers: dict[str, Any] = {}
    raw_responses: dict[str, str] = {}
    parse_errors: dict[str, str] = {}

    for item in items:
        if item["needs_review"]:
            continue
        prompt = build_prompt(item)
        try:
            raw = adapter.generate(prompt)
        except Exception as exc:  # keep one bad call from killing the run
            raw = ""
            parse_errors[item["id"]] = f"adapter error: {exc}"
            logger.warning("%s: adapter error: %s", item["id"], exc)
            continue
        raw_responses[item["id"]] = raw
        try:
            answers[item["id"]] = parse_response(raw)
        except ValueError as exc:
            parse_errors[item["id"]] = str(exc)
            logger.warning("%s: unparseable response: %s", item["id"], raw[:200])

    return summarize(
        items,
        answers,
        raw_responses=raw_responses,
        parse_errors=parse_errors,
        model=model or type(adapter).__name__,
    )
