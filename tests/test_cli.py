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
