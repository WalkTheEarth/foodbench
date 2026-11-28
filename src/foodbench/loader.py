"""Load and validate FoodBench JSONL items."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from jsonschema import Draft202012Validator

from .scoring import PILLAR_WEIGHTS

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schema" / "question.schema.json"
DEFAULT_DATA_DIR = ROOT / "data"

DATA_FILES = {
    "safety": "safety.jsonl",
    "technique": "technique.jsonl",
    "product_dev": "product_dev.jsonl",
    "creativity": "creativity.jsonl",
}
ID_PREFIX = {
    "safety": "SAF",
    "technique": "TEC",
    "product_dev": "DEV",
    "creativity": "CRE",
}


def load_schema(path: Path | str = SCHEMA_PATH) -> dict:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def _semantic_error(item: dict) -> str | None:
    prefix = ID_PREFIX[item["pillar"]]
    if not item["id"].startswith(f"{prefix}-"):
        return f"id {item['id']} does not match pillar {item['pillar']} (expected {prefix}-)"

    fmt = item["format"]
    answer = item["answer"]
    options = item["options"]

    if item["needs_review"]:
        return None

    if fmt == "mcq":
        if not isinstance(answer, str) or answer not in options:
            return "mcq answer must be one of the options"
        wrong = set(options) - {answer}
        keys = set(item.get("distractor_rationale", {}))
        if keys != wrong:
            return (
                "distractor_rationale must cover exactly the wrong options "
                f"(missing={sorted(wrong - keys)}, extra={sorted(keys - wrong)})"
            )
    elif fmt == "ordering":
        if not isinstance(answer, list) or sorted(answer) != list(range(len(options))):
            return "ordering answer must be a permutation of option indices"
    elif fmt in ("numeric", "constraint"):
        if not isinstance(answer, (int, float)) or isinstance(answer, bool):
            return f"{fmt} answer must be a number"
    elif fmt == "diagnosis":
        if not isinstance(answer, str) or not answer.strip():
            return "diagnosis answer must be a non-empty phrase"

    return None


def _read_file(path: Path, expected_pillar: str, validator: Draft202012Validator):
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            where = f"{path.name}:{line_number}"
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{where}: invalid JSON: {exc}") from exc

            errors = sorted(validator.iter_errors(item), key=lambda error: error.path)
            if errors:
                error = errors[0]
                location = ".".join(str(part) for part in error.path) or "<root>"
                raise ValueError(f"{where}: schema error at {location}: {error.message}")

            if item["pillar"] != expected_pillar:
                raise ValueError(
                    f"{where}: pillar {item['pillar']} in {expected_pillar} file"
                )
            semantic = _semantic_error(item)
            if semantic:
                raise ValueError(f"{where}: {semantic}")

            item.setdefault("weight", PILLAR_WEIGHTS[item["pillar"]])
            yield item


def load_items(
    data_dir: Path | str = DEFAULT_DATA_DIR,
    pillars: Iterable[str] | None = None,
    schema_path: Path | str = SCHEMA_PATH,
) -> list[dict]:
    """Load, schema-validate, and semantically validate every item."""
    data_dir = Path(data_dir)
    selected = list(pillars) if pillars else list(DATA_FILES)
    unknown = set(selected) - set(DATA_FILES)
    if unknown:
        raise ValueError(f"unknown pillars: {sorted(unknown)}")

    validator = Draft202012Validator(load_schema(schema_path))
    items: list[dict] = []
    seen: set[str] = set()

    for pillar in selected:
        path = data_dir / DATA_FILES[pillar]
        if not path.exists():
            raise FileNotFoundError(f"missing data file: {path}")
        for item in _read_file(path, pillar, validator):
            if item["id"] in seen:
                raise ValueError(f"duplicate item id: {item['id']}")
            seen.add(item["id"])
            items.append(item)
    return items
