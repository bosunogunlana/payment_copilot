# Week 3 local guide — Payment-support classification

Run commands from `payment_copilot/`. Everything below is offline. Reading saved
LLM predictions does not need credentials or make a new provider request.

## Setup

Use Python 3.13 for the verified version of this project:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-classical.txt
export COPILOT_PYTHON="$PWD/.venv/bin/python"
```

The existing development environment uses `../.venv/bin/python`; if reusing it:

```sh
export COPILOT_PYTHON="$PWD/../.venv/bin/python"
```

`requirements-classical.txt` includes the base requirements and scikit-learn.
Direct dependencies are pinned; transitive versions are not locked. Clean-source
verification reuses the invoking interpreter, so it does not establish that a
fresh dependency installation succeeds. Inspect the verification report for exact
versions and platform. The generic base requirements alone do not include sklearn.

## Offline acceptance

```sh
"$COPILOT_PYTHON" -m unittest discover -s tests -q
"$COPILOT_PYTHON" -m evals.collect_classification \
  --output /private/tmp/week3-dry-run.json
```

Dry-run should report zero requests and 70 planned requests, without creating
report/prediction files. Use a proposed path that does not already exist.
One negative CLI test intentionally prints an argparse error; the suite's final
OK/FAILED status determines whether the tests pass.

To regenerate classical or comparison evidence, choose new filenames:

```sh
"$COPILOT_PYTHON" -m experiments.classical_classifier \
  --output /private/tmp/week3-classical-rerun.json
"$COPILOT_PYTHON" -m evals.compare_classifiers \
  --output /private/tmp/week3-comparison-rerun.json
```

Do not overwrite frozen reports or tune against test errors. Recorded timings
can vary; compare predictions/metrics separately from latency. These commands
have no API fees but consume local compute.

## Committed-source verification

```sh
"$COPILOT_PYTHON" -m evals.verify_week3 \
  --output evals/reports/week3-local-verification-02.json
```

The verifier exports **committed HEAD** via git archive into a temporary source
tree. It runs existing tests, reproduces dataset bytes, retrains the classical
pipeline and compares predictions/metrics, recomputes the paired comparison,
and verifies the no-key dry-run creates no outputs. It records the commit,
working-tree status, package versions, commands, results and limitations.

Uncommitted work is excluded from the source export. A passing report proves
its named commit, not all current working files. Save a new report path for each
run. [Verification report 01](../../evals/reports/week3-local-verification-01.json)
records implementation commit `1232883`. The local guide and verification harness
were prepared afterward and reviewed separately; that report does not claim to
include them in its source snapshot. A documentation-only cleanup does not
require repeating model experiments. No fresh environment, deployment or live
LLM repeatability is claimed.

Final [verification report 02](../../evals/reports/week3-local-verification-02.json)
verifies packaged commit `1c1bb84`, including this guide and the verifier. It
passes 230 tests and all nine checks using the existing dependency environment.

## Closeout

Phase 5's [comparison note](../learning-notes/classifier-comparison.md) is the
engineering explanation: it covers the failure patterns, measured tradeoffs,
limitations and bounded pilot recommendation. No separate handoff essay is
required. Phase 6 adds only setup instructions, committed-source verification
and an evidence inventory.

The deliberate missing-usage failure is covered by
[collector acceptance tests](../../tests/test_collect_classification.py): keep
the current prediction, record unknown cost as null and skip subsequent calls.
The archived-source suite executed this mocked test; it does not claim a live
provider failure was induced. All implementation deliverables and learning
explanations are linked below and tracked in the build tracker.

The next curriculum action is Week 4 orientation. The proposed real-message
shadow pilot remains future validation, not an executed experiment. Week 3 is closed locally; browser course completion and Required readings
are still user-controlled.

## Evidence map

| Artifact | Purpose |
| --- | --- |
| [Label/split contract](../../experiments/classification_contract.py) | Seven labels and leakage boundaries |
| [Dataset provenance](../../data/week3/README.md) | Generation, hashes, splits and wording limitations |
| [Classical classifier](../../experiments/classical_classifier.py) | Train-only fit, validation selection, frozen prediction |
| [LLM classifier](../../experiments/llm_classifier.py) | Label schema and explicit response/error outcomes |
| [Classical run 01](../../evals/reports/week3-classical-01.json) | Full test and common subset predictions |
| [LLM run 02](../../evals/reports/week3-llm-02.json) | Primary LLM run with corrected supplied rates |
| [LLM prediction rows](../../evals/reports/week3-llm-02.rows.jsonl) | Incremental per-message evidence |
| [Paired comparison](../../evals/reports/week3-comparison-01.json) | Same-ID metrics, matrices and disagreements |
| [Analysis and recommendation](../learning-notes/classifier-comparison.md) | Learning, operational consequences and bounded pilot recommendation |
| [Build tracker](build-ship-tracker.md) | Evidence-backed phase status |

LLM run 01 is historical evidence with incorrect cost rates. Use run 02 for
comparisons. No live rerun is required for closeout. Future live calls need a
new explicit allowance and independently checked prices; the collector's sample
rates are not authoritative pricing.

## Limitations

See the comparison note for dataset and model limitations. Verification reuses
the existing dependencies and recorded API evidence; it establishes neither a
fresh installation nor a deployed system. Browser completion is separate.
