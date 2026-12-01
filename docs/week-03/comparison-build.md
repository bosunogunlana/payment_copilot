# Phase 5 — Saved-prediction comparison and recommendation

Objective: explain which classifier fits a defined support-routing task using
class-level errors, latency, cost and dataset limits. Timebox: 60–90 minutes.
No retraining, prompt tuning or API calls are needed.

## Files and ownership

- `evals/compare_classifiers.py`: assistant-provided offline evaluation scaffold.
  Reads saved artifacts, aligns IDs, computes metrics and exposes disagreements.
- `tests/test_compare_classifiers.py`: six acceptance tests for alignment, failure
  accounting and metric arithmetic.
- `evals/reports/week3-comparison-01.json`: generated metric evidence; do not edit.
- `docs/learning-notes/classifier-comparison.md`: your learner-owned explanation
  and recommendation. Write it in your words; the outline below is guidance.

Inputs are classical report 01's **comparison_subset**, LLM report 02 and its
rows JSONL, the frozen comparison IDs and original CSV expected labels. Full
classical test results (210 rows) are context only, not the paired comparison.

## Run and inspect

From the project root:

```sh
../.venv/bin/python -m evals.compare_classifiers \
  --output evals/reports/week3-comparison-01.json
../.venv/bin/python -m unittest discover -s tests -p test_compare_classifiers.py -v
```

The output file is exclusively created. For a repeat run choose a new filename.
The script verifies dataset/subset hashes, unique exact ID coverage and expected
labels against the CSV. It preserves frozen ID order. Accuracy includes every
selected example; refused/skipped predictions are retained as false negatives,
not converted to unknown. Confusion matrices use seven true-label rows and eight
predicted columns; the last column is __no_prediction__ (all zero for this run).
Macro-F1 averages the seven real labels, including unknown, with zero for
undefined class metrics. Neither historical source hashes nor report timestamps
must equal the current checkout: inputs are saved experiment evidence.

## Write one report covering these questions

1. **Experiment and result.** What was classified, using what labels and splits?
   State the 70-ID common scope, input artifacts, accuracy, macro-F1, API-fee
   estimates and latency for each model. Distinguish zero API fees from zero
   compute/operational cost and training from inference.
2. **Class-level evidence.** Include both confusion matrices (label axes), and
   per-class precision, recall, F1 and support. Explain one off-diagonal cell.
   Inspect the 10 disagreements using their actual CSV text/family. Group repeated
   identifier variants by underlying wording: 10 rows are not 10 independent
   failure patterns. Quote representative messages, identify the supported issue
   and describe what the classical prediction missed; don't claim access to the
   classifier's internal reasoning.
3. **Costly errors.** Use label_policy.json costly_outcome fields. Identify and
   justify the most costly false-positive class for your intended workflow;
   distinguish observed errors from hypothetical risk. Explain whether precision
   or recall should lead for that class. Classification only routes support:
   it cannot authorize refunds, retries or payment actions.
4. **Learning.** Explain train/validation/test roles, TF-IDF/classifier fitting
   versus frozen prediction, and overfitting. Relate perfect validation to weaker
   held-out classical results without claiming that gap alone proves overfitting.
   Discuss unseen-family wording and the dataset's 70 base templates, with 15
   identifier variants each. LLM 70/70 is not proof of production reliability,
   calibration, general prompt-injection resistance or independent significance.
5. **Recommendation.** Choose a defined scope (prototype routing, shadow mode,
   etc.) and justify quality/cost/latency tradeoffs. Name remaining evidence needed
   before broader deployment. Give one concrete task where a $0 deterministic
   classifier is preferable, e.g. mapping a trusted structured simulator error
   code to an issue label. Explain why a language model adds little there; don't
   describe the trained TF-IDF model as a deterministic rules baseline.

Keep the recommendation proportional: no hybrid router or new model is required.
A possible hybrid can be discussed as a future experiment, not claimed evaluated.

## Review evidence and stop

Bring the written note, generated report and passing tests. Be able to explain
refund precision/recall from the confusion counts and why the two latency means
are measured differently. The note can be concise as long as it supports the
recommendation with evidence. Stop before Phase 6 local handoff; don't mark
curriculum explanations complete merely because a script generated metrics.
