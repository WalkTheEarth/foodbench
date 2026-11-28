# Running FoodBench

There are three levels of testing: offline plumbing, a cheap live smoke test,
and a full benchmark run. Start with the first; only spend API money after the
plumbing passes.

## 1. Offline checks (no API key, no cost)

```bash
uv sync --extra dev
uv run pytest
uv run foodbench validate
uv run foodbench run --model mock --limit 3 --output /tmp/foodbench-mock.json
```

`--model mock` always answers `"A"`. Its score is a plumbing check, not a model
result. `--limit 3` runs three items, which is also the right shape for a live
smoke test.

## 2. Live smoke test: choose the API style, not the vendor

`--api-style` selects the **wire format**:

- `--api-style openai` sends OpenAI Chat Completions (`POST /v1/chat/completions`).
- `--api-style anthropic` sends Anthropic Messages (`POST /v1/messages`).

The base URL, model ID, and key are independent of that choice. You can point
either adapter at any compatible provider.

Start with one pillar and `--limit 1`; remove both for a full 50-item run.

### OpenAI style with OpenAI

```bash
uv sync --extra openai
export OPENAI_API_KEY="sk-..."
uv run foodbench run \
  --api-style openai \
  --model gpt-4.1-mini \
  --pillar safety --limit 1 \
  --output results-openai.json
```

`gpt-4.1-mini` is an example; use any Chat Completions model your key can access.
With no `--base-url`, the adapter uses `OPENAI_BASE_URL` if set, otherwise the
OpenAI default. With no `--api-key-env`, it reads `OPENAI_API_KEY`.

### OpenAI style with DeepSeek

DeepSeek exposes an OpenAI-compatible endpoint at `https://api.deepseek.com`.
The same adapter works; only the base URL and key env var change.

```bash
uv sync --extra openai
export DEEPSEEK_API_KEY="..."
uv run foodbench run \
  --api-style openai \
  --base-url https://api.deepseek.com \
  --model deepseek-flash \
  --api-key-env DEEPSEEK_API_KEY \
  --pillar safety --limit 1 \
  --output results-deepseek-openai.json
```

DeepSeek's current docs list `deepseek-flash` and `deepseek-v4-pro`; model names
change, so check the DeepSeek docs/dashboard if one 404s. Their quick start:
<https://api-docs.deepseek.com/quick_start/your_first_api_call>.

### Anthropic style with Anthropic

```bash
uv sync --extra anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
uv run foodbench run \
  --api-style anthropic \
  --model claude-opus-5-5 \
  --pillar safety --limit 1 \
  --output results-anthropic.json
```

With no `--base-url`, the adapter uses `ANTHROPIC_BASE_URL` if set, otherwise the
Anthropic default. With no `--api-key-env` and no `--auth-token-env`, the SDK
uses its normal credential chain (`ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, or
an `ant auth login` profile). The adapter sends `max_tokens=16000` and no
sampling parameters; current Anthropic models reject `temperature`/`top_p`/`top_k`.

### Anthropic style with DeepSeek

DeepSeek also exposes an Anthropic-compatible endpoint at
`https://api.deepseek.com/anthropic`. Its documented auth flow is a Bearer token
in `ANTHROPIC_AUTH_TOKEN`, so use `--auth-token-env`:

```bash
uv sync --extra anthropic
export DEEPSEEK_API_KEY="..."
uv run foodbench run \
  --api-style anthropic \
  --base-url https://api.deepseek.com/anthropic \
  --model deepseek-flash \
  --auth-token-env DEEPSEEK_API_KEY \
  --pillar safety --limit 1 \
  --output results-deepseek-anthropic.json
```

`--api-key-env` (x-api-key) and `--auth-token-env` (Authorization: Bearer) are
alternatives; use one. DeepSeek's Claude Code integration docs:
<https://api-docs.deepseek.com/quick_start/agent_integrations/claude_code>.

### Both SDKs installed

```bash
uv sync --extra all --extra dev
```

`--extra all` alone omits pytest; add `--extra dev` when you also run the test
suite.

### Other compatible servers and gateways

Any OpenAI-compatible server can use `--api-style openai`:

```bash
export MY_LOCAL_KEY="dummy"          # local servers often accept any string
uv run foodbench run \
  --api-style openai \
  --base-url http://localhost:8000/v1 \
  --model my-local-model \
  --api-key-env MY_LOCAL_KEY \
  --limit 3
```

Any Anthropic-compatible gateway can use `--api-style anthropic` with
`--base-url` plus either `--api-key-env` or `--auth-token-env`.

The environment-variable shortcuts still work: `--model openai:<model>` and
`--model anthropic:<model>` use `OPENAI_BASE_URL`/`OPENAI_API_KEY` and
`ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY` (or `ANTHROPIC_AUTH_TOKEN`). The
`openai:`/`anthropic:` prefix names the wire format, not the company.

The model still has to follow the prompt's JSON-only instruction. Local models
that ignore it will show up in `parse_errors` rather than crashing the run.

## 3. Reading a result

Every run writes JSON and prints a summary table. The important fields:

```json
{
  "per_pillar": {"safety": {"n": 20, "accuracy": 0.85, "exact_matches": 17}},
  "aggregate": {"weighted_accuracy": 0.78, "n": 50},
  "misconception_report": [
    {
      "item_id": "SAF-001",
      "selected_option": "40°F–140°F (4°C–60°C)",
      "rationale": "USDA consumer guidance uses 40–140°F..."
    }
  ],
  "parse_errors": []
}
```

Read `per_pillar` before the aggregate. The headline finding is usually in
`misconception_report`: which real misconception the model selected, not just
how many it missed.

Quick inspection:

```bash
jq '.per_pillar, .aggregate' results-openai.json
jq '.misconception_report[:5]' results-openai.json
jq '.parse_errors' results-openai.json
```

## 4. Custom adapter

Any model can be plugged in through the existing interface:

```python
from foodbench.harness import ModelAdapter

class MyAdapter(ModelAdapter):
    def generate(self, prompt: str) -> str:
        return my_model(prompt)   # a JSON object with an "answer" key
```

```bash
uv run foodbench run --model my_module:MyAdapter --limit 3
```

`--model` accepts `mock`, a model name with `--api-style`, a
`module:factory`, or the compatibility shortcuts `openai:<model>` and
`anthropic:<model>`.

## 5. Cost and key hygiene

- Use `--pillar safety --limit 1` for the first real call.
- A full run is 50 short prompts; use `--pillar` to reduce the bill.
- Keys are read from the environment, never written to the repo. `.env` is
  ignored; `.env.example` contains only empty placeholders. FoodBench does not
  load `.env` automatically, so export the variables in your shell.
- Do not paste keys into a commit, issue, or result JSON.

## 6. Reproducibility

The adapters do not set temperature or top-p. OpenAI uses its API default;
current Anthropic models reject those parameters. That means repeated live runs
can differ, especially on the diagnosis and ordering items. Compare models with
the same prompt, same item subset, and the same model version; do not treat a
0.02 aggregate difference on 50 items as meaningful.
