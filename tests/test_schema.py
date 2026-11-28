from __future__ import annotations

import copy

import pytest
from jsonschema import Draft202012Validator

from foodbench.loader import load_schema

VALIDATOR = Draft202012Validator(load_schema())


def test_format_fixtures_validate(
    mcq_item, numeric_item, ordering_item, diagnosis_item, constraint_item
):
    for item in (mcq_item, numeric_item, ordering_item, diagnosis_item, constraint_item):
        VALIDATOR.validate(item)


def test_missing_source_is_rejected(mcq_item):
    item = copy.deepcopy(mcq_item)
    del item["source"]
    assert not VALIDATOR.is_valid(item)


def test_bad_id_prefix_is_rejected(mcq_item):
    item = copy.deepcopy(mcq_item)
    item["id"] = "FOO-001"
    assert not VALIDATOR.is_valid(item)


def test_mcq_requires_distractor_rationale(mcq_item):
    item = copy.deepcopy(mcq_item)
    del item["distractor_rationale"]
    assert not VALIDATOR.is_valid(item)


def test_numeric_requires_tolerance(numeric_item):
    item = copy.deepcopy(numeric_item)
    del item["tolerance"]
    assert not VALIDATOR.is_valid(item)


def test_non_mcq_must_not_have_options(diagnosis_item):
    item = copy.deepcopy(diagnosis_item)
    item["options"] = ["A", "B"]
    assert not VALIDATOR.is_valid(item)


def test_needs_review_requires_null_answer(mcq_item):
    item = copy.deepcopy(mcq_item)
    item["needs_review"] = True
    assert not VALIDATOR.is_valid(item)
    item["answer"] = None
    VALIDATOR.validate(item)


def test_unreviewed_item_cannot_have_null_answer(mcq_item):
    item = copy.deepcopy(mcq_item)
    item["answer"] = None
    assert not VALIDATOR.is_valid(item)


@pytest.mark.parametrize("field", ["pillar", "format", "question", "answer", "source"])
def test_required_fields(mcq_item, field):
    item = copy.deepcopy(mcq_item)
    del item[field]
    assert not VALIDATOR.is_valid(item)


def test_seed_items_validate_with_expected_counts():
    from foodbench.loader import load_items

    items = load_items()
    counts = {}
    for item in items:
        counts[item["pillar"]] = counts.get(item["pillar"], 0) + 1
    assert len(items) == 50
    assert counts == {"safety": 20, "technique": 15, "product_dev": 10, "creativity": 5}
    assert sum(item["needs_review"] for item in items) == 0
    assert all(
        item["culturally_variable"] for item in items if item["pillar"] == "creativity"
    )
    assert sum(item["format"] == "diagnosis" for item in items) >= 3
    assert sum(
        item["format"] == "constraint" and item["pillar"] == "product_dev"
        for item in items
    ) >= 2
