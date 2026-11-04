# Week 3 Phase 3 — Classical text-classification baseline

Objective: fit TF-IDF + logistic regression on train, select regularization using
validation only, freeze the chosen pipeline and record held-out predictions.
Timebox: 60–90 minutes. No API key or spending allowance is needed.

## Files and responsibilities

- `experiments/classical_classifier.py`: learner-owned pipeline construction,
  train/validation selection, frozen evaluation and CLI wiring.
- `tests/test_classical_classifier.py`: assistant-owned acceptance tests for the
  entire batch, including vocabulary leakage and inference-only evaluation.
- `requirements-classical.txt`: optional direct dependency pins, including the
  existing project requirements and scikit-learn 1.9.1. No pandas is needed.
- `evals/reports/week3-classical-01.json`: target result artifact, not generated
  by this build. Include provenance, selection scores and all predictions.

Data remains in the frozen Phase 2 files; do not regenerate or random-split it.

## Model and interface structure

Use sklearn Pipeline for learned behavior and a dataclass for the internal fit
result. There is no external schema requiring a Pydantic model for FitResult.

```python
@dataclass
class FitResult:
    pipeline: Pipeline
    selected_c: float
    validation_scores: list[dict[str, float]]  # each has C and macro_f1
    training_ms: float                        # summed fit time across candidates
    validation_ms: float                      # summed validation predict/score time


def build_pipeline(*, C: float = 1.0, random_state: int = 42) -> Pipeline: ...


def fit_baseline(
    train_rows: list[SupportMessage],
    validation_rows: list[SupportMessage],
    *, c_values: tuple[float, ...] = (0.1, 1.0, 10.0),
    random_state: int = 42,
) -> FitResult: ...


def evaluate(pipeline: Pipeline, rows: list[SupportMessage]) -> dict: ...
```

Pipeline step names are `tfidf` and `classifier`. Start with TfidfVectorizer
(lowercase=True, ngram_range=(1,2), min_df=1) and LogisticRegression with C,
max_iter=1000 and random_state. Preserve sparse features; don't call toarray.
Check C is finite and positive, excluding bool. Reject empty candidate grids and
empty train/validation inputs before fitting. Training needs at least two labels;
our actual dataset covers all seven. Do not suppress convergence warnings.

C is inverse regularization strength: smaller C applies stronger regularization.
Select the largest validation macro-F1; break exact ties by smaller C, regardless
of input candidate order. Keep the winning train-fitted pipeline. Do not refit on
validation or test in this phase. No cross-validation or extra tuning grid needed.

## Algorithm and leakage boundary

1. Load CSV rows with csv.DictReader and SupportMessage.model_validate.
2. Parse the frozen SplitManifest, verify Phase 2 artifact hashes and family
   coverage, then use split_rows for train/validation/test. Reuse existing checks.
3. For each C, build a fresh pipeline and fit on `[row.text for row in train]`
   with `[row.label.value for row in train]` as targets. IDs/family/split/labels
   must not be concatenated into input text.
4. Predict validation text and compute macro-F1 across all seven IssueLabel values
   with zero_division=0. Save each score and track fit/validation durations separately.
5. Freeze the winning pipeline/configuration. Only now call evaluate on the full
   test partition (210 rows), and separately on the 70 frozen comparison IDs.
6. Write a new JSON report; preserve existing reports. Keep every miss and stable
   message ID so the later LLM classifier can be compared on identical examples.

fit_baseline accepts no test rows. evaluate must call predict, never fit or
fit_transform. TF-IDF learns both vocabulary and IDF weights from train; transform
on validation/test must not update them. Inspecting test errors must not feed back
into this run's candidate selection.

## Evaluation and report contract

`evaluate` returns:

```text
accuracy: float
macro_f1: float
labels: list[str]                         # IssueLabel declaration order
confusion_matrix: list[list[int]]         # true rows / predicted columns
per_class: dict[str, dict]                # precision, recall, f1-score, support
predictions: list[dict]                   # message_id, expected, predicted
inference_total_ms: float                 # measured predict call only
inference_mean_ms: float                  # total / rows
api_cost_usd: 0.0                         # no API fee; excludes local compute
```

Reject empty evaluation rows. Always use the complete label order for metrics,
even if a particular subset lacks a class. Convert numpy scalars/arrays to plain
Python values so the report is JSON-serializable. Accuracy is a useful headline;
macro-F1 and per-class precision/recall reveal errors hidden by the headline.
Do not label API cost zero as zero hardware/training/operational cost.

CLI target (learner-owned main):

```sh
../.venv/bin/python -m experiments.classical_classifier \
  --output evals/reports/week3-classical-01.json
```

Include dataset/manifest/subset hashes, source hash, dependency versions, seed,
vectorizer settings, C candidates, validation scores, selected C, training_ms,
validation_ms, full-test evaluation and comparison-subset evaluation. Do not
store a pickle merely for this report. The saved predictions are sufficient for
Phase 5 analysis; model persistence can be considered separately if needed.

## Setup and acceptance

```sh
../.venv/bin/python -m pip install -r requirements-classical.txt
../.venv/bin/python -m unittest discover -s tests -p test_classical_classifier.py -v
../.venv/bin/python -m unittest discover -s tests -q
```

The environment did not have sklearn installed when this scaffold was added.
The new acceptance module intentionally fails until the dependency and learner
implementation exist. Existing tests remain separate evidence; no model training
or baseline score is claimed by this build.

References: https://scikit-learn.org/stable/common_pitfalls.html and
https://scikit-learn.org/stable/modules/generated/sklearn.pipeline.Pipeline.html .
The direct dependency pin was checked against https://pypi.org/project/scikit-learn/1.9.1/ .

## Evidence and stop boundary

For review, provide passing tests and the saved report with validation selection,
held-out metrics and separate fit/inference timing. Explain one confusion-matrix
entry using its true-row/predicted-column orientation. High scores remain limited
by 70 synthetic wordings and identifier-only variants; do not claim production
quality. No LLM implementation, paid requests or Phase 4 work in this batch.
