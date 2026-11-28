from __future__ import annotations

import pytest


def make_item(**overrides):
    item = {
        "id": "SAF-001",
        "pillar": "safety",
        "format": "mcq",
        "question": "What is the cold-holding limit?",
        "options": ["41°F", "40°F", "45°F"],
        "answer": "41°F",
        "source": "https://example.org/source",
        "misconception_tested": "USDA consumer range equals Food Code range.",
        "culturally_variable": False,
        "needs_review": False,
        "weight": 1.0,
    }
    item.update(overrides)
    return item


@pytest.fixture
def mcq_item():
    return make_item(
        distractor_rationale={
            "40°F": "USDA consumer guidance, not the food-service Food Code.",
            "45°F": "An older cold-holding limit.",
        }
    )


@pytest.fixture
def numeric_item():
    return make_item(
        id="SAF-002",
        format="numeric",
        options=[],
        answer=41,
        tolerance={"unit": "F", "plus_minus": 0.5},
    )


@pytest.fixture
def ordering_item():
    return make_item(
        id="TEC-001",
        pillar="technique",
        format="ordering",
        options=["first", "second", "third", "fourth"],
        answer=[0, 1, 2, 3],
    )


@pytest.fixture
def diagnosis_item():
    return make_item(
        id="SAF-003",
        format="diagnosis",
        options=[],
        answer="inadequate cooling",
    )


@pytest.fixture
def constraint_item():
    return make_item(
        id="DEV-001",
        pillar="product_dev",
        format="constraint",
        options=[],
        answer=0.464,
        tolerance={"unit": "g", "plus_minus": 0.005},
    )
