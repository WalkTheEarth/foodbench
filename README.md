# FoodBench

FoodBench is a small, sourced benchmark for evaluating an LLM's food knowledge across
three pillars: food safety, practical cookery, and product development. A fourth,
clearly lower-weight creativity pillar is included separately and flagged as
subjective.

Ground truth is cited, not invented. Every item carries a source URL; food-safety
numerics are taken from the FDA Food Code 2022 or other named regulatory sources.
See `docs/SOURCES.md` for the item-by-item provenance table and `docs/METHODOLOGY.md`
for weighting, scope, and limitations.

Seed bank: **50 items** — safety 20, technique 15, product development 10,
creativity 5. All 50 currently have `needs_review: false`; the harness reports and
skips any item that does not.

## Quick start

```bash
uv sync --extra dev
uv run foodbench validate
uv run foodbench run --model mock --limit 3
uv run pytest
```

Without uv, use Python 3.11+:

```bash
python -m pip install -e '.[dev]'
foodbench validate
foodbench run --model mock --pillar safety
pytest
```

`--model mock` runs offline and returns a fixed answer, so it is a plumbing test,
not a meaningful score. To plug in a model, implement `foodbench.harness.ModelAdapter`:

```python
from foodbench.harness import ModelAdapter

class MyAdapter(ModelAdapter):
    def generate(self, prompt: str) -> str:
        return my_model(prompt)  # must return a JSON object with an "answer" key
```

Then pass `--model my_module:MyAdapter` (the factory is called with no arguments).

### Live runs: pick the API style, not the vendor

`--api-style openai` sends OpenAI **Chat Completions**; `--api-style anthropic`
sends Anthropic **Messages**. The base URL, model, and key are independent, so
either style can point at another compatible provider. DeepSeek, for example,
offers both:

```bash
uv sync --extra openai
export DEEPSEEK_API_KEY="..."
uv run foodbench run --api-style openai \
  --base-url https://api.deepseek.com \
  --model deepseek-flash \
  --api-key-env DEEPSEEK_API_KEY \
  --pillar safety --limit 1

uv sync --extra anthropic
uv run foodbench run --api-style anthropic \
  --base-url https://api.deepseek.com/anthropic \
  --model deepseek-flash \
  --auth-token-env DEEPSEEK_API_KEY \
  --pillar safety --limit 1
```

Official-provider defaults work too:

```bash
uv run foodbench run --api-style openai --model gpt-4.1-mini
uv run foodbench run --api-style anthropic --model claude-opus-5-5
```

`--limit 1` is a cheap smoke test; omit it for all 50 items. The older
`--model openai:<model>` / `--model anthropic:<model>` shortcuts still work with
the standard base-URL/key environment variables. See
[`docs/RUNNING.md`](docs/RUNNING.md) for full commands, compatible gateways,
cost controls, and result inspection.

## Layout

```
schema/question.schema.json   JSON Schema for every item
data/safety.jsonl             20 items
data/technique.jsonl          15 items
data/product_dev.jsonl        10 items
data/creativity.jsonl          5 items (low weight, flagged)
src/foodbench/loader.py       load + schema/semantic validation
src/foodbench/harness.py      adapter interface, prompt building, parsing
src/foodbench/adapters.py     OpenAI Chat Completions + Anthropic Messages
src/foodbench/scoring.py      weights, per-format scoring, per-pillar aggregation
src/foodbench/cli.py          foodbench run / validate
docs/SOURCES.md               item_id -> citation + URL
docs/METHODOLOGY.md           weighting, scoring rules, scope, bias
docs/RUNNING.md               offline, live, and compatible-endpoint cookbook
.env.example                  empty key placeholders (FoodBench reads env vars)
```

## Results

`foodbench run` writes a JSON report with:

- `per_pillar`: item count, unweighted accuracy, and exact-match count for each
  pillar. Read these before the aggregate.
- `aggregate`: weighted accuracy using the weights in `src/foodbench/scoring.py`.
- `items`: per-item score, weight, parsed answer, selected option, and matched
  misconception (if any).
- `parse_errors`: unparseable model responses; these score 0 and never crash a run.
- `misconception_report`: the wrong MCQ options a model selected, with the
  distractor rationale each selection confirms.

A single score hides the interesting failure: a model can be fluent in technique
and still miss food-safety numerics. Per-pillar reporting and the misconception
report are the point; the aggregate is a secondary summary.

## Add an item

1. Add a JSON object on one line in the matching `data/*.jsonl` file.
2. Follow `schema/question.schema.json` and the ID prefix rule:
   `SAF-###`, `TEC-###`, `DEV-###`, `CRE-###`.
3. For `mcq`, fill `distractor_rationale` for **every wrong option** with the
   real misconception that makes it tempting. The loader rejects mismatches.
4. For `numeric`/`constraint`, provide `tolerance` with a unit and `plus_minus`.
5. Cite a real source with a URL. If you cannot verify a value, set
   `needs_review: true` and `answer: null`; the harness skips it.
6. Run `foodbench validate` and `pytest`.

## Pillar rationale

- **Safety** (highest weight): time/temperature, cooling, pH/aw, allergens, HACCP.
  Errors here can make someone ill; the questions are scoped to the FDA Food Code
  food-service framework.
- **Technique**: causal explanations of browning, emulsions, gluten, resting,
  knife cuts, and mother sauces. This tests procedural understanding, not taste.
- **Product development**: scaling, nutrition arithmetic, cost/yield, and
  reformulation under constraints. This is where food knowledge becomes an
  engineering problem.
- **Creativity** (lowest weight, flagged): plating, texture, flavor balance.
  These items are scoped to a Western professional rubric and are not objective
  measures of taste.

## Contamination warning

Recipe sites and social media routinely repeat food-safety myths (for example,
"searing seals in juices" or "alcohol cooks off completely"). Do not source
food-safety values from recipe content. Use the primary sources named in
`docs/SOURCES.md`; the benchmark's value depends on that discipline.

## Limits

FoodBench measures declarative and procedural knowledge. It does not measure
taste, smell, motor skill, or real kitchen performance. US FDA Food Code answers
are not universal: Canada, the EU, FSANZ, and other jurisdictions differ. Food
Code questions state their jurisdiction explicitly; items whose answer depends
on a culinary canon or a jurisdiction-varying list (for example, allergens or
knife cuts) are marked `culturally_variable: true`, and creativity items are both
flagged and down-weighted.
