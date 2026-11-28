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

## 2. Live smoke test

Use one pillar and a small limit first. A one-item or three-item run costs very
little and proves the key, model name, and response parsing before a full run.
For the absolute minimum, use `--limit 1`.

### OpenAI

```bash
uv sync --extra openai
export OPENAI_API_KEY="sk-..."
uv run foodbench run \
  --model openai:gpt-4.1-mini \
  --pillar safety \
  --limit 3 \
  --output results-openai.json
```

Full run:

```bash
uv run foodbench run --model openai:gpt-4.1-mini --output results-openai.json
```

The OpenAI adapter uses the **Chat Completions** shape
(`POST /v1/chat/completions`). `gpt-4.1-mini` is an example; use any
Chat Completions model your key can access. The adapter does not send a
temperature, so provider defaults apply.

### Anthropic

```bash
uv sync --extra anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
uv run foodbench run \
  --model anthropic:claude-opus-5-5 \
  --pillar safety \
  --limit 3 \
  --output results-anthropic.json
```

Full run:

```bash
uv run foodbench run --model anthropic:claude-opus-5-5 --output results-anthropic.json
```

The Anthropic adapter uses the **Messages** shape (`POST /v1/messages`). It sends
`max_tokens=16000` and no sampling parameters; current Claude models reject
`temperature`/`top_p`/`top_k`. If you use `ant auth login` instead of
`ANTHROPIC_API_KEY`, the zero-argument Anthropic client can pick up that profile;
the env var is the simplest path.

### Both extras

```bash
uv sync --extra all --extra dev
```

`--extra all` alone omits pytest; add `--extra dev` when you also want to run the
test suite.

## 3. Compatible endpoint styles

Both adapters read the standard base-URL environment variables, so the same code
works against compatible servers and gateways.

OpenAI-compatible (vLLM, Ollama, LiteLLM, a proxy, etc.):

```bash
export OPENAI_BASE_URL="http://localhost:8000/v1"
export OPENAI_API_KEY="dummy"          # local servers often accept any string
uv run foodbench run --model openai:my-local-model --limit 3
```

Anthropic-compatible:

```bash
export ANTHROPIC_BASE_URL="https://your-gateway.example.com"
export ANTHROPIC_API_KEY="..."
uv run foodbench run --model anthropic:claude-opus-5-5 --limit 3
```

The model still has to follow the prompt's JSON-only instruction. Local models
that ignore it will show up in `parse_errors` rather than crashing the run.

## 4. Reading a result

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

## 5. Custom adapter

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

`--model` accepts `mock`, `openai:<model>`, `anthropic:<model>`, or
`module:factory`.

## 6. Cost and key hygiene

- Use `--pillar safety --limit 1` for the first real call.
- A full run is 50 short prompts; use `--pillar` to reduce the bill.
- Keys are read from the environment, never written to the repo. `.env` is
  ignored; `.env.example` contains only empty placeholders. FoodBench does not
  load `.env` automatically, so export the variables in your shell.
- Do not paste keys into a commit, issue, or result JSON.

## 7. Reproducibility

The adapters do not set temperature or top-p. OpenAI uses its API default;
current Anthropic models reject those parameters. That means repeated live runs
can differ, especially on the diagnosis and ordering items. Compare models with
the same prompt, same item subset, and the same model version; do not treat a
0.02 aggregate difference on 50 items as meaningful.
