# Phase 4 — Provider integration and frozen comparison collection

Objective: connect the reviewed classifier to the existing structured transport
and collect auditable predictions on the 70 frozen comparison IDs.
Timebox: 90–120 minutes. No paid execution is authorized by this brief.
Keep this simple: extend one transport, add one collector module, reuse the
existing dataset validation. No framework, new client hierarchy, retries or
changes to the label policy or dataset.

## Files and responsibilities

- `app/clients/openai_transport.py`: learner-owned schema-neutral request adapter.
- `evals/collect_classification.py`: learner-owned collection/CLI exercise for this
  batch, integrating the existing classifier; assistant supplies its tests.
- `tests/test_classification_transport.py`: four mocked integration tests.
- `tests/test_collect_classification.py`: nine collector/CLI tests.
- `tests/test_openai_transport.py`: existing diagnosis regression coverage.
- Target live artifacts: report JSON plus sibling `.rows.jsonl` incremental
  predictions. Both use exclusive creation; never overwrite previous reports.

## 1. Extend the transport without changing its interface

Keep OpenAITransport(client=..., model=..., max_output_tokens=...) and __call__.
Deep-copy the supplied schema. Set root additionalProperties=False, require all
root properties, and remove defaults on each root property generically. Preserve
nullable types and enum definitions/$defs. Do not access likely_cause by name.
Only our two current flat object schemas need support; no recursive schema
framework is needed. Keep the existing nonblank format name or choose a generic
one; it does not select the model's schema.

Validate max_output_tokens as a positive int excluding bool. Keep instructions
and input separate, store=False, normalized status/refusal/output_json/usage,
exception translation and usage preservation. Update diagnosis-specific docs to
explain that the transport now serves both adapters. Existing diagnosis tests
must remain green; no diagnosis prompt or application behavior changes.

Official contract: all object fields required and additionalProperties=false:
https://developers.openai.com/api/docs/guides/structured-outputs

## 2. Collector interface

Implement this public function in `evals/collect_classification.py`:

```python
def collect(
    rows: list[SupportMessage],
    *,
    classifier: LLMClassifier,
    budget_usd: Decimal,
    reserve_usd: Decimal,
    input_usd_per_million: Decimal,
    output_usd_per_million: Decimal,
    emit: Callable[[dict], None],
) -> dict: ...

def main(argv: list[str] | None = None) -> int: ...
```

Use Decimal for money, perf_counter for latency. Reject empty rows, duplicate IDs,
nonfinite/nonpositive budgets/reservations and nonfinite/negative rates before
calls. Zero rates are permitted, but live rates must be verified and recorded.
The collector can accept small fixture lists; the CLI enforces the frozen 70 IDs.

For each row in order:

1. If reserved + reserve exceeds budget, stop requesting and mark remaining
   rows skipped with reason budget. Otherwise reserve before the call.
2. Time exactly classifier.classify(row.text). No IDs, labels or family metadata
   go into the model input. Keep the classifier's result even on late success.
3. Emit one JSON-compatible record. Record failed classifications too; do not
   retry. Preserve tokens on refused, incomplete and malformed responses.
4. Estimate known API cost as (input_tokens * input_rate + output_tokens *
   output_rate) / 1_000_000. Rates are uncached token estimates; not invoices.
5. After an API_FAILURE stop with api_failure; otherwise missing usage stops
   with missing_usage; otherwise cost above this request's reservation stops
   with reserve_exceeded. The current result is kept. Stop reasons apply to
   subsequent rows; emit a skipped record for each one. Valid usage on a refusal
   or other non-API error permits continuing.

Reservations are never reclaimed, even if actual cost is lower. They are local
accounting, not a provider-enforced billing cap. Select them conservatively;
if an observed request exceeds its reservation, stop further spending.

Record keys for every row:

```text
message_id, expected, predicted (label or null), error (enum string or null),
usage (plain dict or null), latency_ms (float or null for skipped),
skip_reason (null for attempted), estimated_cost_usd (decimal string or null)
```

Summary keys:

```text
total, attempted, skipped, schema_valid, correct,
accuracy = correct / total,
reserved_usd (decimal string),
known_cost_usd (decimal string, sum of observed usage costs),
estimated_cost_usd (same known total unless an attempted request lacks usage,
                    in which case null),
input_tokens, output_tokens (known totals),
latency_total_ms, latency_mean_ms (attempted-call time; mean null if no attempts),
stop_reason (null or budget/api_failure/missing_usage/reserve_exceeded)
```

Skipped rows are not assigned a fake label, usage, cost or latency. Accuracy is
explicitly the full selected-set rate: failures and skips cannot improve it.
Schema-valid count includes valid unknown and incorrect labels, excludes errors
and skips. Full per-class comparison/macro-F1 analysis belongs to Phase 5.

## 3. CLI and provenance

Default is dry-run: validate/load artifacts, print configuration and selected
count; do not read an API key, create a client, create outputs or make requests.
Accept --output (required), --model (default Models.DEFAULT), --max-output-tokens
(default 512). Live mode additionally requires all of:

```text
--live --acknowledge-spend --budget-usd --reserve-usd
--input-usd-per-million --output-usd-per-million
```

Validate all flags and output paths before constructing the SDK client. A missing
live key must fail locally. Use the existing create_openai_client() with retries
already disabled; own its context manager in main. Inject OpenAITransport into
LLMClassifier and classifier into collect. No second API request for scoring.
Expose imported create_openai_client at module scope for mocked tests.

Reuse Phase 3's CSV/manifest/policy hash checks, exact row-split equality and
comparison membership checks. Require the same 70 unique test IDs and order as
comparison_subset.json. Do not regenerate data or choose easier examples. Load
only message text into classifier requests; preserve expected labels for scoring.

Before the first request, save frozen run metadata: full prompt text/hash,
Classification schema/hash, model, max output tokens, timeout/retry defaults,
budget/reservation/rates (include pricing source and verification date), seed if
applicable (do not imply deterministic LLM generation), dataset/policy/manifest/
row-split/subset hashes, relevant source hashes and package versions. Keep these
settings unchanged during collection. A default model enum is not proof of
current API access; verify account availability and prices before live execution.

One simple report layout: exclusively create the JSON report containing metadata
and status=running, and exclusively create sibling `.rows.jsonl` before calls;
refuse if either already exists. emit appends/flushes each row and prints progress
`[n/70] message_id: label/error/skipped`. On normal finish, rewrite your own report
with metadata + status=finished + summary. Leave rows/metadata intact if execution
is interrupted; automatic resume is out of scope.

For the dry-run, report exists checks must not create either file. The required
--output is only a proposed destination. A live user-supplied allowance authorizes
that run only; don't reuse an earlier week's allowance.

## Acceptance and evidence

```sh
../.venv/bin/python -m unittest discover -s tests -p test_classification_transport.py -v
../.venv/bin/python -m unittest discover -s tests -p test_collect_classification.py -v
../.venv/bin/python -m unittest discover -s tests -q
../.venv/bin/python -m evals.collect_classification --output evals/reports/week3-llm-01.json
```

New tests are deliberately red until implementation. Provider tests use a mocked
SDK; collector tests use a mocked classifier. Rates in tests are synthetic and
must never be treated as current pricing. Tests cover real-schema composition,
diagnosis compatibility via the existing suite, refusals/incomplete usage,
configuration guards, reservation exhaustion, cost/missing-usage stops, failure
accounting, dry-run and spend-ack gate.

For review: provide passing tests and the dry-run output first. Live evidence
requires explicit allowance, verified rates, the frozen 70-ID run and saved
metadata/rows/summary. If stopped early, report it as partial; don't mark the
held-out comparison complete. No test-driven retuning of prompt/configuration
on these IDs. Stop before Phase 5 error analysis and deployment recommendation.
