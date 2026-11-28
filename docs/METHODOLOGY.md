# FoodBench methodology

## What is measured

FoodBench measures a model's **declarative and procedural food knowledge** in a
single-turn, text-only setting. It does not measure taste, smell, motor skill,
kitchen performance, or the ability to cook. A high score means the model can
recall and reason about sourced food facts, technique, and product-development
arithmetic; it does not mean the model is a good cook.

The benchmark has four item families:

- **Safety (20 items)** — FDA Food Code 2022 time/temperature controls, cooling,
  reheating, date marking, handwashing, allergens, HACCP, pH, and water activity.
- **Technique (15 items)** — Maillard vs caramelization, emulsions, gluten,
  baker's percentages, mother sauces, knife cuts, resting, and alcohol retention.
- **Product development (10 items)** — recipe scaling, nutrition arithmetic,
  cost/yield, water activity, and reformulation constraints.
- **Creativity (5 items, flagged)** — plating, texture, flavor balance, and
  classic flavor combinations, scored against a Western professional rubric.

## Weights

The pillar defaults live in exactly one place: `src/foodbench/scoring.py`:

| Pillar | Default weight | Rationale |
|---|---:|---|
| safety | 1.00 | Errors can cause illness or death; highest real-world stakes. |
| product_dev | 0.80 | Applied calculation and constraint satisfaction; errors can reach labels, costs, and shelf life. |
| technique | 0.70 | Foundational craft knowledge, but usually lower immediate safety consequences than the safety pillar. |
| creativity | 0.40 | Subjective and culturally variable; included to probe range, not to rank taste. |

An item may override its pillar default with a `weight` field. The loader fills
the default when the field is absent, so the data do not duplicate the policy.
The aggregate is a weighted mean of item scores:

```
aggregate = sum(item_score * item_weight) / sum(item_weight)
```

Per-pillar accuracy is the **unweighted** mean of item scores within that pillar.
Reporting it separately is deliberate: a model can be fluent in technique and
still fail food-safety numeracy, and the aggregate would hide that.

## Scoring rules

| Format | Rule | Partial credit |
|---|---|---|
| `mcq` | Answer must match one option (letter, index, or exact option text; punctuation-insensitive). | No, 0 or 1. |
| `numeric` | Answer parsed as a number; correct if within `tolerance.plus_minus` (inclusive). Units are ignored; the question states the unit. | No, 0 or 1. |
| `constraint` | Same numeric rule; the question supplies the constraint and the answer is the maximum/minimum value satisfying it. | No, 0 or 1. |
| `ordering` | Answer is a permutation of the option letters/indices. | **Yes**: fraction of correctly ordered unordered pairs (pairwise/Kendall-style). Exact order = 1.0. |
| `diagnosis` | Answer is a short canonical phrase; correct if the normalized expected phrase appears in the normalized response. The question supplies the allowed vocabulary. | No, 0 or 1. |

Ordering partial credit was chosen over exact-match because an ordering item
contains several independent relationships; giving zero for one adjacent swap
would discard useful signal. Pairwise credit is simple to explain and does not
reward random permutations beyond chance.

Diagnosis scoring is intentionally constrained: the question lists the answer
vocabulary (for example, "Answer with one of: inadequate cooling; inadequate
reheating; ..."). This makes parsing deterministic. It also means a model that
gives a correct diagnosis in different words can be marked wrong; this is a known
limitation, not a claim that the model's wording was wrong.

Unparseable responses are logged, scored 0, and included in the results JSON
(`parse_errors`). They never crash the run. If an adapter raises, the item is
scored 0 and the error is recorded.

## Misconception report

For every wrong MCQ answer, the harness looks up the selected option in that
item's `distractor_rationale` and writes an entry:

```json
{
  "item_id": "SAF-001",
  "selected_option": "40°F–140°F (4°C–60°C)",
  "rationale": "USDA consumer guidance uses 40–140°F...",
  "misconception_tested": "The USDA consumer danger zone ...",
  "count": 1
}
```

A single-model run gives each selected misconception a count of 1. To get
frequencies across models or prompts, merge the `misconception_report` arrays and
sum by `item_id` + `selected_option`. The report is the headline finding
generator: it distinguishes "does not know the temperature" from "has learned a
specific wrong rule."

## Ground-truth policy

1. Source first. No food-safety number is written from memory. The FDA Food Code
   2022 PDF was read directly; regulatory definitions were checked on FDA pages;
   textbook claims were checked against *Professional Cooking*.
2. If a value or citation cannot be verified, the item must set
   `needs_review: true` and `answer: null`. The harness skips such items and
   reports the count. All 50 seed items currently have `needs_review: false`.
3. Distractors must encode real misconceptions, not random wrong answers. Every
   MCQ has a `distractor_rationale` for every wrong option; the loader rejects
   incomplete rationale maps.
4. Safety numerics are kept out of technique and creativity items. A technique
   item may mention a temperature only when the temperature is the technique
   (for example, Maillard browning), not as a safety threshold.

## Scope and jurisdiction

Safety items are scoped to the **FDA Food Code 2022 food-service framework**.
This matters:

- USDA FSIS consumer guidance uses a 40–140°F danger zone and 160°F for ground
  beef; the FDA Food Code uses 41–135°F and 155°F for comminuted meat. Both are
  real; they answer different questions. SAF-001 and SAF-005 test this distinction
  explicitly.
- Canada, the EU, FSANZ, and other jurisdictions have their own codes. A model
  answer that is correct in one jurisdiction may be wrong in another. Questions
  state "Under the FDA Food Code" when the answer is jurisdiction-bound, so the
  scope is explicit rather than hidden.
- Cookery items are scoped to **Western professional-kitchen standards**. Knife
  cut dimensions differ (for example, Canadian cuts), and mother-sauce lists vary
  (espagnole vs demi-glace). Items that depend on this canon are marked
  `culturally_variable: true`, including TEC-006, TEC-012, SAF-013, and CRE-001
  through CRE-005.
- Allergen lists are jurisdictional: the FDA recognizes nine major allergens; the
  EU regulates fourteen. SAF-013 is flagged `culturally_variable: true`.

## Cultural-bias handling

- The question text names the framework rather than assuming it. "The FDA Food
  Code" and "the Western professional-kitchen canon" are explicit scopes.
- `culturally_variable: true` is a warning, not an automatic penalty. It tells a
  reader that the answer is tied to a canon or jurisdiction. Creativity items are
  both flagged and down-weighted.
- The benchmark does not claim cross-cultural coverage. A future version could add
  parallel items for other regulatory regimes and culinary traditions; comparing
  models across those regimes would be more informative than treating the US
  professional framework as universal.
- The creativity pillar is explicitly not an objective taste test. Its answers
  are rubric-based (CIA design principles, Gisslen flavor-balance examples), not
  measurements of deliciousness.

## Contamination warning

Recipe sites, food blogs, and social media are full of confidently stated
food-safety myths: "searing seals in juices," "alcohol cooks off completely,"
"the danger zone is 40–140°F" (true for USDA consumer guidance, not the FDA Food
Code food-service range), "cool it overnight in the pot." Models trained on this
content may reproduce those myths. Ground truth in FoodBench comes from the
primary sources in `docs/SOURCES.md`; do not add safety items from recipe content.

## Limitations

- **Small N.** 50 items is enough for a diagnostic smoke test, not a stable
  leaderboard. Per-pillar estimates, especially creativity (n=5), have wide
  uncertainty. No confidence intervals are reported.
- **Prompt sensitivity.** Results depend on the prompt template, model sampling,
  and any system prompt. The harness does not set temperature or seed; the
  adapter owns generation settings.
- **Single-turn, text-only.** No tools, no web access, no clarification questions.
- **Knowledge, not skill.** A model can answer a knife-cut question and still
  cut poorly; it can state a cooling curve and still cool a stockpot badly.
- **Diagnosis parsing.** Canonical-phrase containment is deterministic but
  wording-sensitive. The question supplies the vocabulary to keep it fair.
- **Numeric parsing.** The first number in the response is used; a response that
  explains "not 41, but 40" would parse as 41. The prompt asks for JSON with a
  single number to reduce this risk.
- **Contamination.** Publicly available sources may be in training data. The
  benchmark tests whether a model knows the sourced answer, not whether it can
  discover it. Paraphrased or held-out variants would be needed to measure
  generalization.
- **Jurisdiction and culture.** See the scope section. A US food-service answer
  is not a universal answer.

## Reproducing a run

```bash
uv sync --extra dev
foodbench validate
foodbench run --model mock --limit 3 --output /tmp/results.json
pytest
```

`--model mock` is an offline plumbing check. For a real model, choose the wire
format independently of the provider (see `docs/RUNNING.md`):

```bash
uv sync --extra openai
export OPENAI_API_KEY="sk-..."
foodbench run --api-style openai --model gpt-4.1-mini --pillar safety --limit 3

uv sync --extra anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
foodbench run --api-style anthropic --model claude-opus-5-5 --pillar safety --limit 3
```

`--base-url`, `--api-key-env`, and `--auth-token-env` point either style at a
compatible endpoint, such as DeepSeek's OpenAI-compatible or
Anthropic-compatible API. Any other model can implement
`foodbench.harness.ModelAdapter.generate(prompt) -> str` and be passed as
`--model your_module:YourAdapter`. The harness builds a zero-shot prompt with the
question, lettered options, and a required JSON shape; it does not include the
source citation, answer, or distractor rationale. The live adapters do not set
sampling parameters: OpenAI uses its API default, and current Anthropic models
reject `temperature`/`top_p`/`top_k`. Repeated runs can therefore vary.
