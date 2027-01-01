# Synthetic support-classification dataset

Dataset generation is offline and deterministic. No provider requests or payment
actions occur. The dataset classifies reported support issues, not verified payment
truth and never authorization to retry, transfer or refund.

## Artifacts

- `../payment_issues.csv`: 1,050 rows, 150 per label. Columns: message_id, text,
  label and family_id. Only text is a classifier feature. Metadata and labels
  must not be included in TF-IDF input or LLM question text.
- `message_templates.json`: 70 independently authored base wordings, seven per
  family; each has 15 deterministic synthetic payment-ID substitutions.
- `split_manifest.json`: frozen family assignments and policy hashes.
- `row_splits.json`: explicit row-to-split mapping tied to the CSV hash.
- `comparison_subset.json`: 70 frozen test IDs, five per test family/label,
  shared by both classifiers. This freezes evaluation data; it does not
  execute either classifier.
- `dataset_audit.json`: counts, source hashes, provenance and leakage checks.

| Split | Families | Rows | Per label |
| --- | --- | --- | --- |
| Train | 7 | 735 | 105 |
| Validation | 1 | 105 | 15 |
| Test | 2 | 210 | 30 |
| Shared test comparison subset | Same 2 test families | 70 | 10 |

The seven labels are provider_timeout, insufficient_funds, authorization_failure,
duplicate_payment, network_error, refund and unknown. Policy v1 and the original
family assignments are preserved. Every generated row can be reconstructed from
its family/label template, variant index and deterministic payment-ID hash.

## Reproduce and validate

From the project root with the project-local environment:

```sh
.venv/bin/python -m evals.generate_payment_issues --output-dir /tmp/week3-generated
.venv/bin/python -m unittest discover -s tests -p test_week3_dataset.py -v
```

The generator refuses to overwrite its outputs. Choose a new output directory on
repeat runs. Without --output-dir it targets data/ and will reject existing files.
Generation and input ordering do not change row IDs or output bytes. The default
row order is a stable hash ordering, not grouped by label.

## Leakage review and limitations

All identifier variants of a base template inherit the frozen family split.
Base templates contain no shared cross-family symptom-fragment pool. Reviewed
wording preserves one primary issue per label; unknown does not infer a cause from
vague failure. Provider deadline expiry is distinguished from an explicit network
connection failure. Refund wording makes the refund intent primary.

Validated: unique message/template IDs; 70 family-label combinations; exact row
provenance; complete split mapping; no case/whitespace-normalized text reused
across splits; no exact base-template reuse across splits; zero base-template
pairs flagged at SequenceMatcher ratio >=0.85 across splits. The character check
is a review aid, not proof of semantic independence. Same issue concepts and
necessary vocabulary recur across splits; related generation lineage does not.

Fifteen identifier substitutions are not fifteen independent language examples.
There are 70 base wordings, 49 training / 7 validation / 14 test. Synthetic scores
may therefore be optimistic and must not be presented as production evidence or
as 1,050 independent human-authored examples. Keep test labels and wording out of
prompt tuning. Fit TF-IDF only on train, choose settings on validation, and freeze
both classifiers before evaluating the common test IDs.

## Evaluation workflow

Dataset generation and validation are offline and require no API key. The
classical classifier fits TF-IDF and logistic regression on train, selects settings
on validation, then evaluates the frozen configuration on held-out data. Both
classifiers use the same 70 comparison IDs. Live LLM collection requires explicit
request limits and a spending allowance; saved predictions can be scored offline.

The frozen policy and generated metadata retain historical phase labels to
preserve their recorded hashes and byte-for-byte reproduction. Those labels do
not describe pending implementation work.
