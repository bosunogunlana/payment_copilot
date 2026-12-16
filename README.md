# PaymentCopilot

A simulator-first payment reliability copilot with typed diagnosis, authorized
read-only tools, bounded model/tool execution, and reproducible evaluations.

The current implementation investigates synthetic payment evidence and classifies
payment-support messages. It does not move money or execute real refunds/retries.

## Capabilities

- Deterministic diagnosis and a separate structured-output LLM adapter.
- Strict tool arguments, trusted identity, tenant authorization and evidence reads.
- A bounded tool-calling loop with provider continuation state.
- Explicit failures, bounded retry/backoff and simulated idempotency controls.
- TF-IDF/logistic-regression and LLM support-message classification.
- Saved prediction traces, paired metrics, token-cost estimates and offline checks.

## Setup

Use Python 3.13 from this repository root:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-classical.txt
.venv/bin/python -m unittest discover -s tests -q
```

The base runtime dependencies are in `requirements.txt`; the full current test
suite also needs `requirements-classical.txt`. Direct dependencies are pinned;
transitive dependencies are not locked. A fresh dependency installation has not
been verified by the saved local source-verification runs.

API credentials belong in your shell environment, never source control. Offline
commands require no API key. Live collectors require explicit spending controls;
reservations are local accounting, not provider billing caps.

## Run offline

```sh
.venv/bin/python -m evals.smoke_diagnosis
.venv/bin/python -m evals.collect_classification --output /tmp/copilot-plan.json
.venv/bin/python -m evals.compare_classifiers --output /tmp/copilot-comparison.json
```

Use new output paths to preserve evidence. See [running and evaluation](docs/running.md)
for further commands and [evaluation evidence](evals/README.md) for datasets and
saved results. None of the commands above calls a model provider.

## Structure

| Path | Responsibility |
| --- | --- |
| `app/` | Models, provider clients, diagnosis and tool execution boundaries |
| `simulator/` | Synthetic payment evidence and fake effect handling |
| `experiments/` | Classical and LLM support-message classifiers |
| `data/` | Synthetic dataset, label policy and frozen split provenance |
| `evals/` | Collectors, scoring, saved reports and reproduction tools |
| `tests/` | Offline acceptance and regression coverage |
| `docs/` | Product architecture, operating commands and engineering decisions |
| `scripts/` | Manual tool-conversation demonstrations |

## Evidence and limits

The saved 70-message classification comparison records 60/70 correct for the
classical classifier and 70/70 for the LLM. These are synthetic messages derived
from a small number of base wordings, not evidence of production reliability.
Local batch latency and sequential API latency measure different workloads.
Recorded costs are supplied-rate API estimates, not invoices or total operating
cost. Inspect [the paired report](evals/reports/week3-comparison-01.json).

Read [architecture and safety boundaries](docs/architecture.md) before extending
the system. Recovery and idempotency are prototype mechanisms; the fake effect
store is serial and in memory. No production payment-provider integration or
broad deployment claim is made.

This repository is independently cloneable. Curriculum, personal learning notes
and progress trackers are maintained in a separate learning repository and are
not needed to run or test PaymentCopilot. Existing `weekN` dataset/report names
are stable experiment identifiers retained for provenance.
