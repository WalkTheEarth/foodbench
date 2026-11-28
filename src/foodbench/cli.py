"""Command line entry point: ``foodbench run`` and ``foodbench validate``."""

from __future__ import annotations

import argparse
import json
import os
from importlib import import_module
from pathlib import Path

from .adapters import AnthropicAdapter, OpenAIAdapter
from .harness import MockAdapter, ModelAdapter, run_benchmark
from .loader import DEFAULT_DATA_DIR, load_items
from .scoring import PILLAR_WEIGHTS


def _read_env(name: str | None) -> str | None:
    if not name:
        return None
    value = os.getenv(name)
    if not value:
        raise ValueError(f"environment variable {name} is not set")
    return value


def load_adapter(
    spec: str,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    auth_token: str | None = None,
) -> ModelAdapter:
    if spec == "mock":
        return MockAdapter()
    if spec.startswith("openai:"):
        model = spec.split(":", 1)[1].strip()
        if not model:
            raise ValueError("use --model openai:<model>")
        if auth_token:
            raise ValueError(
                "--auth-token-env is only valid with the Anthropic API style"
            )
        return OpenAIAdapter(model, base_url=base_url, api_key=api_key)
    if spec.startswith("anthropic:"):
        model = spec.split(":", 1)[1].strip()
        if not model:
            raise ValueError("use --model anthropic:<model>")
        if api_key and auth_token:
            raise ValueError("use only one of --api-key-env and --auth-token-env")
        return AnthropicAdapter(
            model, base_url=base_url, api_key=api_key, auth_token=auth_token
        )
    if ":" not in spec:
        raise ValueError(
            f"unknown model {spec!r}; use 'mock', --api-style with --model, "
            "openai:<model>, anthropic:<model>, or module:factory"
        )
    module_name, attr = spec.split(":", 1)
    target = getattr(import_module(module_name), attr)
    adapter = target() if callable(target) else target
    if not isinstance(adapter, ModelAdapter):
        raise TypeError(f"{spec} did not produce a ModelAdapter")
    return adapter


def build_adapter(
    *,
    style: str | None,
    model: str | None,
    base_url: str | None,
    api_key_env: str | None,
    auth_token_env: str | None,
) -> ModelAdapter:
    if style == "openai" and auth_token_env:
        raise ValueError("--auth-token-env is only valid with --api-style anthropic")
    if style == "anthropic" and api_key_env and auth_token_env:
        raise ValueError("use only one of --api-key-env and --auth-token-env")
    if style and not model:
        raise ValueError("--api-style requires --model <model-name>")
    if style and model:
        prefix, sep, rest = model.partition(":")
        if sep and rest and prefix in ("openai", "anthropic"):
            if prefix != style:
                raise ValueError(
                    f"--model prefix {prefix}: conflicts with --api-style {style}"
                )
            model = rest

    api_key = _read_env(api_key_env)
    auth_token = _read_env(auth_token_env)
    if style:
        return load_adapter(
            f"{style}:{model}",
            base_url=base_url,
            api_key=api_key,
            auth_token=auth_token,
        )
    return load_adapter(
        model or "mock",
        base_url=base_url,
        api_key=api_key,
        auth_token=auth_token,
    )


def _print_summary(results: dict) -> None:
    print(
        f"FoodBench model={results['model']} "
        f"scored={results['n_scored']} skipped={results['n_skipped']}"
    )
    print(f"{'pillar':<14}{'n':>4}{'accuracy':>10}{'exact':>7}")
    for pillar in PILLAR_WEIGHTS:
        bucket = results["per_pillar"].get(pillar)
        if bucket:
            print(
                f"{pillar:<14}{bucket['n']:>4}"
                f"{bucket['accuracy']:>10.3f}{bucket['exact_matches']:>7}"
            )
    aggregate = results["aggregate"]
    if aggregate["weighted_accuracy"] is not None:
        print(f"weighted aggregate: {aggregate['weighted_accuracy']:.3f}")
    if results["parse_errors"]:
        print(f"unparseable responses: {len(results['parse_errors'])}")
    if results["misconception_report"]:
        print("\nSelected misconceptions:")
        for row in results["misconception_report"][:5]:
            print(f"- {row['item_id']}: {row['rationale']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="foodbench")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a model against the benchmark")
    run.add_argument(
        "--model",
        default=None,
        help=(
            "'mock' (offline; default), a model name when --api-style is set, "
            "openai:<model>, anthropic:<model>, or module:factory"
        ),
    )
    run.add_argument(
        "--api-style",
        choices=["openai", "anthropic"],
        default=None,
        help="wire format: OpenAI Chat Completions or Anthropic Messages",
    )
    run.add_argument(
        "--base-url",
        default=None,
        help="endpoint base URL, e.g. https://api.deepseek.com",
    )
    run.add_argument(
        "--api-key-env",
        default=None,
        metavar="VAR",
        help="environment variable holding the key; default OPENAI_API_KEY/ANTHROPIC_API_KEY",
    )
    run.add_argument(
        "--auth-token-env",
        default=None,
        metavar="VAR",
        help="Anthropic style only: env var holding a Bearer token (e.g. DeepSeek)",
    )
    run.add_argument(
        "--pillar",
        action="append",
        choices=sorted(PILLAR_WEIGHTS),
        help="repeatable; default is all pillars",
    )
    run.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="run only the first N selected items (useful for a cheap smoke test)",
    )
    run.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    run.add_argument("--output", type=Path, default=Path("results.json"))

    validate = sub.add_parser("validate", help="validate all seed items")
    validate.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)

    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            items = load_items(args.data_dir)
            counts: dict[str, int] = {}
            for item in items:
                counts[item["pillar"]] = counts.get(item["pillar"], 0) + 1
            print(f"validated {len(items)} items: {counts}")
            print(f"needs_review: {sum(item['needs_review'] for item in items)}")
            return 0

        items = load_items(args.data_dir, pillars=args.pillar)
        if args.limit is not None:
            if args.limit < 1:
                raise ValueError("--limit must be at least 1")
            items = items[: args.limit]
        try:
            adapter = build_adapter(
                style=args.api_style,
                model=args.model,
                base_url=args.base_url,
                api_key_env=args.api_key_env,
                auth_token_env=args.auth_token_env,
            )
        except Exception as exc:  # missing extra, missing key, bad module, ...
            parser.error(f"could not initialize model: {exc}")
        label = (
            f"{args.api_style}:{args.model}"
            if args.api_style
            else (args.model or "mock")
        )
        results = run_benchmark(items, adapter, model=label)
        args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        _print_summary(results)
        print(f"\nresults written to {args.output}")
        return 0
    except (FileNotFoundError, ValueError, TypeError, ImportError, AttributeError) as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
