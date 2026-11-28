from __future__ import annotations

import copy

import pytest

from foodbench.scoring import score_answer, summarize


def test_mcq_scores_letters_text_and_wrong_option(mcq_item):
    assert score_answer(mcq_item, "A") == (1.0, "41°F")
    assert score_answer(mcq_item, "41°F") == (1.0, "41°F")
    assert score_answer(mcq_item, "B") == (0.0, "40°F")
    assert score_answer(mcq_item, "nonsense") == (0.0, None)


def test_numeric_tolerance_is_inclusive(numeric_item):
    assert score_answer(numeric_item, 41) == (1.0, None)
    assert score_answer(numeric_item, "41.5 °F") == (1.0, None)
    assert score_answer(numeric_item, 41.6) == (0.0, None)
    assert score_answer(numeric_item, "not a number") == (0.0, None)


def test_ordering_exact_and_pairwise_partial_credit(ordering_item):
    assert score_answer(ordering_item, ["A", "B", "C", "D"]) == (1.0, None)
    score, _ = score_answer(ordering_item, ["A", "B", "D", "C"])
    assert score == pytest.approx(5 / 6)
    assert score_answer(ordering_item, ["A", "A", "B", "C"]) == (0.0, None)
    assert score_answer(ordering_item, ["A", "B", "C"]) == (0.0, None)


def test_diagnosis_accepts_canonical_phrase_inside_a_sentence(diagnosis_item):
    assert score_answer(diagnosis_item, "inadequate cooling") == (1.0, None)
    assert score_answer(diagnosis_item, "The cause was inadequate cooling.") == (1.0, None)
    assert score_answer(diagnosis_item, "cooling") == (0.0, None)


def test_constraint_uses_tolerance(constraint_item):
    assert score_answer(constraint_item, 0.469) == (1.0, None)
    assert score_answer(constraint_item, 0.470) == (0.0, None)


def test_summarize_per_pillar_and_weighted_aggregate(mcq_item):
    safety_correct = copy.deepcopy(mcq_item)
    safety_correct["weight"] = 1.0
    safety_wrong = copy.deepcopy(mcq_item)
    safety_wrong["id"] = "SAF-002"
    safety_wrong["weight"] = 1.0
    creativity = copy.deepcopy(mcq_item)
    creativity.update(
        id="CRE-001",
        pillar="creativity",
        weight=0.4,
        misconception_tested="More garnish always improves a plate.",
        distractor_rationale={
            "40°F": "Tempting because more looks generous.",
            "45°F": "Tempting because it is a real temperature.",
        },
    )
    results = summarize(
        [safety_correct, safety_wrong, creativity],
        {
            "SAF-001": "41°F",
            "SAF-002": "40°F",
            "CRE-001": "45°F",
        },
    )
    assert results["per_pillar"]["safety"]["n"] == 2
    assert results["per_pillar"]["safety"]["accuracy"] == 0.5
    assert results["per_pillar"]["creativity"]["accuracy"] == 0.0
    assert results["aggregate"]["weighted_accuracy"] == pytest.approx(1.0 / 2.4)
    assert results["aggregate"]["n"] == 3


def test_summarize_reports_selected_misconceptions(mcq_item):
    results = summarize([mcq_item], {"SAF-001": "40°F"})
    assert results["misconception_report"][0]["item_id"] == "SAF-001"
    assert results["misconception_report"][0]["selected_option"] == "40°F"
    assert "USDA" in results["misconception_report"][0]["rationale"]


def test_summarize_skips_needs_review_and_carries_parse_errors(mcq_item):
    pending = copy.deepcopy(mcq_item)
    pending["id"] = "SAF-002"
    pending["needs_review"] = True
    pending["answer"] = None
    results = summarize(
        [mcq_item, pending],
        {"SAF-001": None},
        raw_responses={"SAF-001": "not json"},
        parse_errors={"SAF-001": "no JSON object with an 'answer' key"},
    )
    assert results["n_scored"] == 1
    assert results["n_skipped"] == 1
    assert results["skipped_needs_review"] == ["SAF-002"]
    assert results["parse_errors"][0]["id"] == "SAF-001"
    assert results["items"][0]["score"] == 0.0
