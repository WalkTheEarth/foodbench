"""Scoring and aggregation for FoodBench.

Weights live here and only here. An item may override its pillar default by
carrying a ``weight`` field; otherwise the loader fills it from PILLAR_WEIGHTS.
"""

from __future__ import annotations

import re
from typing import Any

PILLAR_WEIGHTS = {
    "safety": 1.0,
    "product_dev": 0.8,
    "technique": 0.7,
    "creativity": 0.4,
}


def normalize_text(value: Any) -> str:
    """Lowercase and strip punctuation so option and diagnosis matching is stable."""
    text = str(value).lower().replace("°", " ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9% ]+", " ", text)).strip()


def parse_number(value: Any) -> float | None:
    """Pull the first number out of a model answer; tolerate units and commas."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", value.replace(",", ""))
    return float(match.group()) if match else None


def _option_index(item: dict, value: Any) -> int | None:
    options = item["options"]
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 0 <= value < len(options) else None
    if not isinstance(value, str):
        return None
    normalized = normalize_text(value)
    if len(normalized) == 1 and normalized.isalpha():
        index = ord(normalized) - ord("a")
        if 0 <= index < len(options):
            return index
    for index, option in enumerate(options):
        if normalized == normalize_text(option):
            return index
    return None


def score_answer(item: dict, answer: Any) -> tuple[float, str | None]:
    """Return ``(score in [0, 1], selected option text or None)``."""
    fmt = item["format"]

    if fmt == "mcq":
        index = _option_index(item, answer)
        if index is None:
            return 0.0, None
        option = item["options"][index]
        return (1.0 if option == item["answer"] else 0.0), option

    if fmt in ("numeric", "constraint"):
        number = parse_number(answer)
        if number is None:
            return 0.0, None
        tolerance = float(item["tolerance"]["plus_minus"])
        return (1.0 if abs(number - float(item["answer"])) <= tolerance else 0.0), None

    if fmt == "ordering":
        if not isinstance(answer, list) or len(answer) != len(item["options"]):
            return 0.0, None
        indices = [_option_index(item, value) for value in answer]
        if None in indices or len(set(indices)) != len(indices):
            return 0.0, None
        position = {index: pos for pos, index in enumerate(indices)}
        expected = item["answer"]
        pairs = [
            (expected[i], expected[j])
            for i in range(len(expected))
            for j in range(i + 1, len(expected))
        ]
        if not pairs:
            return 0.0, None
        correct = sum(1 for left, right in pairs if position[left] < position[right])
        return correct / len(pairs), None

    if fmt == "diagnosis":
        if not isinstance(answer, str):
            return 0.0, None
        expected = normalize_text(item["answer"])
        return (1.0 if expected and expected in normalize_text(answer) else 0.0), None

    return 0.0, None


def summarize(
    items: list[dict],
    answers: dict[str, Any],
    raw_responses: dict[str, str] | None = None,
    parse_errors: dict[str, str] | None = None,
    model: str | None = None,
) -> dict:
    """Build the results JSON: per-pillar scores, weighted aggregate, misconceptions."""
    raw_responses = raw_responses or {}
    parse_errors = parse_errors or {}
    skipped = [item["id"] for item in items if item["needs_review"]]
    scored = [item for item in items if not item["needs_review"]]

    per_pillar: dict[str, dict] = {}
    item_results = []
    misconceptions = []

    for item in scored:
        answer = answers.get(item["id"])
        score, selected = score_answer(item, answer)
        item_results.append(
            {
                "id": item["id"],
                "pillar": item["pillar"],
                "format": item["format"],
                "score": score,
                "weight": item["weight"],
                "parsed_answer": answer,
                "selected_option": selected,
                "misconception": (
                    item.get("distractor_rationale", {}).get(selected)
                    if item["format"] == "mcq" and score == 0 and selected
                    else None
                ),
            }
        )
        bucket = per_pillar.setdefault(
            item["pillar"], {"n": 0, "score_sum": 0.0, "exact_matches": 0}
        )
        bucket["n"] += 1
        bucket["score_sum"] += score
        bucket["exact_matches"] += int(score == 1.0)
        if item["format"] == "mcq" and score == 0 and selected:
            rationale = item.get("distractor_rationale", {}).get(selected)
            if rationale:
                misconceptions.append(
                    {
                        "item_id": item["id"],
                        "selected_option": selected,
                        "rationale": rationale,
                        "misconception_tested": item["misconception_tested"],
                        "count": 1,
                    }
                )

    for bucket in per_pillar.values():
        bucket["accuracy"] = bucket["score_sum"] / bucket["n"]

    weight_sum = sum(item["weight"] for item in scored)
    weighted_sum = sum(
        result["score"] * result["weight"] for result in item_results
    )
    aggregate = {
        "weighted_accuracy": (weighted_sum / weight_sum) if weight_sum else None,
        "n": len(scored),
        "weight_sum": weight_sum,
        "exact_matches": sum(1 for result in item_results if result["score"] == 1.0),
    }

    return {
        "model": model,
        "n_items": len(items),
        "n_scored": len(scored),
        "n_skipped": len(skipped),
        "skipped_needs_review": skipped,
        "per_pillar": per_pillar,
        "aggregate": aggregate,
        "items": item_results,
        "parse_errors": [
            {"id": item_id, "error": error, "response": raw_responses.get(item_id)}
            for item_id, error in parse_errors.items()
        ],
        "misconception_report": sorted(misconceptions, key=lambda row: row["item_id"]),
    }
