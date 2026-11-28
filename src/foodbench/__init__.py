"""FoodBench: a sourced benchmark for LLM food knowledge."""

from .harness import MockAdapter, ModelAdapter, run_benchmark
from .loader import load_items
from .scoring import PILLAR_WEIGHTS, score_answer, summarize

__all__ = [
    "MockAdapter",
    "ModelAdapter",
    "PILLAR_WEIGHTS",
    "load_items",
    "run_benchmark",
    "score_answer",
    "summarize",
]
