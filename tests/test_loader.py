from __future__ import annotations

import copy
import json

import pytest

from foodbench.loader import DATA_FILES, SCHEMA_PATH, load_items


def write_items(tmp_path, pillar, items):
    path = tmp_path / DATA_FILES[pillar]
    path.write_text(
        "\n".join(json.dumps(item) for item in items) + "\n", encoding="utf-8"
    )
    return path


def test_loads_valid_file_and_applies_default_weight(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    del item["weight"]
    write_items(tmp_path, "safety", [item])
    loaded = load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)
    assert len(loaded) == 1
    assert loaded[0]["weight"] == 1.0


def test_item_weight_override_is_kept(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    item["weight"] = 2.5
    write_items(tmp_path, "safety", [item])
    loaded = load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)
    assert loaded[0]["weight"] == 2.5


def test_rejects_rationale_that_does_not_cover_wrong_options(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    item["distractor_rationale"] = {"40°F": "only one wrong option covered"}
    write_items(tmp_path, "safety", [item])
    with pytest.raises(ValueError, match="distractor_rationale"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_rejects_duplicate_ids(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    write_items(tmp_path, "safety", [item, copy.deepcopy(item)])
    with pytest.raises(ValueError, match="duplicate item id"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_rejects_needs_review_with_answer(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    item["needs_review"] = True
    write_items(tmp_path, "safety", [item])
    with pytest.raises(ValueError, match="schema error"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_rejects_item_in_wrong_pillar_file(tmp_path, mcq_item):
    item = copy.deepcopy(mcq_item)
    item["pillar"] = "technique"
    item["id"] = "TEC-001"
    write_items(tmp_path, "safety", [item])
    with pytest.raises(ValueError, match="pillar"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_rejects_non_permutation_ordering_answer(tmp_path, ordering_item):
    item = copy.deepcopy(ordering_item)
    item["answer"] = [0, 1, 2]
    write_items(tmp_path, "technique", [item])
    with pytest.raises(ValueError, match="permutation"):
        load_items(tmp_path, pillars=["technique"], schema_path=SCHEMA_PATH)


def test_rejects_unknown_pillar(tmp_path):
    with pytest.raises(ValueError, match="unknown pillars"):
        load_items(tmp_path, pillars=["dessert"], schema_path=SCHEMA_PATH)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="safety.jsonl"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_invalid_json_reports_line_number(tmp_path):
    (tmp_path / DATA_FILES["safety"]).write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="safety.jsonl:1"):
        load_items(tmp_path, pillars=["safety"], schema_path=SCHEMA_PATH)


def test_seed_default_weights_rank_safety_above_creativity():
    items = {item["id"]: item for item in load_items()}
    assert items["SAF-001"]["weight"] == 1.0
    assert items["DEV-001"]["weight"] == 0.8
    assert items["TEC-001"]["weight"] == 0.7
    assert items["CRE-001"]["weight"] == 0.4
