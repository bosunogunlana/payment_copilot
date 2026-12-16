# Running PaymentCopilot

Run from the repository root. Install the full dependency set as described in the
[README](../README.md). Commands here use the project-local `.venv`.

## Offline checks

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m evals.smoke_diagnosis
.venv/bin/python -m evals.collect_tool_selection
.venv/bin/python -m evals.collect_classification --output /tmp/copilot-dry-run.json
.venv/bin/python -m experiments.classical_classifier --output /tmp/copilot-classical.json
.venv/bin/python -m evals.compare_classifiers --output /tmp/copilot-comparison.json
.venv/bin/python -m evals.recovery_evidence --output /tmp/copilot-recovery.json
```

Collectors default to zero-request plans. Use new output paths for runners that
refuse to overwrite reports. An expected negative CLI test can print argparse
usage; read the final test status. Inspect `--help` for the live collectors before
setting credentials and explicit spending allowances. No live call is needed to
score saved predictions.

## Committed-source verification

```sh
.venv/bin/python -m evals.verify_week3 --output /tmp/copilot-source-verification.json
```

This exports committed HEAD with git archive, then runs the test suite, dataset
reproduction, classical retraining and saved comparison checks in a temporary
source directory. The existing interpreter/dependencies are reused; it does not
verify a fresh installation. Uncommitted source is outside that snapshot.
Historical report filenames are stable experiment IDs. Old reports describe the
exact recorded source/layout; later reorganisations do not invalidate that
historical evidence or turn it into a claim about the current tree.

The product repository needs neither the learning repository nor its browser
tracker to execute these commands.
