# Week 3 Build / Ship Tracker — Practical machine-learning foundations

[All weeks](../BUILD-SHIP-INDEX.md) · [Week 3 plan](build-ship.md) · [Previous week](../week-02/build-ship-tracker.md) · [Next week](../week-04/build-ship-tracker.md)

Check boxes only when reviewed artifacts, tests, traces, metrics or notes support them. New phases start unchecked; this is a planning baseline, not a claim about browser progress or existing code. The browser tracker remains the authority for curriculum completion.

## Current status

- Overall status: Done — local implementation; browser curriculum completion not inferred
- Current phase: Phase 6 — Done
- Last evidence update: 2026-12-01
- Main blocker: None. Fresh dependency installation remains unverified and is documented as a limitation.
- Next action: Review supported browser checkpoints and Required readings, then Week 4 orientation. All Week 3 files committed locally.

Status values: `Not started` · `In progress` · `Blocked` · `Done`

## Phase overview

| Phase | Focus | Status | Evidence |
| --- | --- | --- | --- |
| 1 | [Label and split contract](#phase-1) | Done | 189 tests pass; seven-label policy and hashed 7/1/2 family manifest verified |
| 2 | [Synthetic dataset and leakage checks](#phase-2) | Done | 1,050 rows; 70 templates; 195 tests pass; 70 shared test IDs frozen; no live calls required |
| 3 | [Classical baseline](#phase-3) | Done | 201 tests pass; reproduced 180/210 and 60/70 correct; macro-F1 0.8571; report source hash matches |
| 4 | [Structured LLM classifier](#phase-4) | Done | 224 tests; run 02 scores 70/70 with corrected rates, USD 0.0049045 estimate and 1.193s mean latency |
| 5 | [Error analysis and recommendation](#phase-5) | Done | Both matrices and 14 per-class rows verified; learning and bounded deployment recommendation reviewed |
| 6 | [Local ship and learning handoff](#phase-6) | Done | Local guide + Phase 5 analysis reused; packaged commit 1c1bb84 verified offline, 230 tests and nine checks |

## Phase checklist

<a id="phase-1"></a>

### Phase 1 — Label and split contract

- [x] Define seven payment-support labels and costly false-positive outcomes.
- [x] Design varied synthetic template families and stable row IDs.
- [x] Specify train, validation and test splits grouped by template family.
- [x] Freeze the split manifest before fitting features or prompts.

Evidence / notes:

```text
Status: Done
Files or links: experiments/classification_contract.py; data/week3/label_policy.json; data/week3/template_families.json; data/week3/split_manifest.json; tests/test_classification_contract.py; tests/test_week3_policy.py; docs/week-03/classification-build.md
Command / review procedure: ../.venv/bin/python -m unittest discover -s tests -q; source/policy review; git diff --check
Dataset / prompt / model / policy versions (where relevant): Label/family/manifest v1; seven labels; ten family design slots mapped 7 train / 1 validation / 2 test; policy byte hashes match
Observed result / metrics: 189 tests pass, including ten classification contract methods and three policy checks; no model requests or training
What this proves: Strict row/manifest validation; exact family coverage and split coverage; duplicate-ID and normalized-text leakage rejection; stable partition ordering
Limitations / unverified behavior: Actual template wording, semantic near-duplicate review and generated row balance belong to Phase 2; exact-text checks alone do not prove independence; Required readings/browser completion not inferred
Open question / blocker: None for Phase 1
Next action: Phase 2 synthetic dataset, leakage validation and common held-out subset
```

<a id="phase-2"></a>

### Phase 2 — Synthetic dataset and leakage checks

- [x] Generate roughly 1,000 labelled synthetic messages into payment_issues.csv.
- [x] Validate counts, labels and template-family provenance.
- [x] Assert related templates never span train and test.
- [x] Reserve one common held-out subset for both classifiers.

Evidence / notes:

```text
Status: Done
Files or links: data/payment_issues.csv; data/week3/message_templates.json; row_splits.json; comparison_subset.json; dataset_audit.json; data/week3/README.md; evals/generate_payment_issues.py; tests/test_week3_dataset.py
Command / review procedure: ../.venv/bin/python -m evals.generate_payment_issues; ../.venv/bin/python -m unittest discover -s tests -q; base-wording and source review
Dataset / prompt / model / policy versions (where relevant): Dataset/template v1; unchanged Phase 1 policy and split manifest; deterministic IDs and byte hashes
Observed result / metrics: 1,050 rows, 150 per label, 70 base templates; train 735 / validation 105 / test 210; 70 shared test IDs; 195 tests pass; zero cross-split exact-text/base-template duplicates and zero character-similarity candidates >=0.85
What this proves: Reproducible generation with family provenance, isolated template lineage and stable shared comparison IDs; no classifier training or API requests
Limitations / unverified behavior: Only 70 independent base wordings; identifier variants do not add linguistic independence; character similarity does not prove semantic isolation; no paid model behavior measured
Open question / blocker: None for Phase 2; premature budget gate removed because data validation makes no API requests
Next action: Phase 3 classical baseline; Phase 4 sets the live LLM allowance and limits
```

<a id="phase-3"></a>

### Phase 3 — Classical baseline

- [x] Fit TF-IDF on the training split only.
- [x] Train logistic regression and tune using validation data.
- [x] Evaluate frozen predictions on held-out test messages.
- [x] Record inference cost and latency separately from training work.

Evidence / notes:

```text
Status: Done
Files or links: experiments/classical_classifier.py; tests/test_classical_classifier.py; evals/reports/week3-classical-01.json
Command / review procedure: ../.venv/bin/python -m unittest discover -s tests -q; CLI rerun to /private/tmp/week3-classical-review-20261106.json; exact prediction/confusion comparison; overwrite refusal check
Dataset / prompt / model / policy versions (where relevant): Frozen Phase 2 dataset; scikit-learn 1.9.1; TF-IDF unigrams/bigrams; C candidates 0.1/1/10; seed 42; saved classifier source hash matches reviewed file
Observed result / metrics: 201 tests pass. Validation macro-F1 1.0 for all candidates; tie-break selects C=0.1. Full test 180/210 correct, accuracy and macro-F1 0.8571428571; shared subset 60/70 correct, same metrics. Saved candidate fitting 94.19ms, validation 11.17ms; full-test prediction 4.71ms total, 0.02244ms/row batch average; subset 1.53ms total. API fee USD 0, excluding local compute.
What this proves: Train-only vocabulary/weights, validation-only selection, inference-only evaluation, source-linked saved predictions and no report overwrite. CLI rerun reproduced every prediction and confusion entry.
Limitations / unverified behavior: Synthetic template variants are correlated; 70 shared examples overlap full test. All 30 test misses predict refund: 15 duplicate_payment and 15 insufficient_funds. Batch mean is not isolated-request latency. No production-quality or browser completion claim.
Open question / blocker: No Phase 3 blockers. Minor annotations/formatting remain optional cleanup; no Pylance diagnostics collected.
Next action: Phase 4 structured LLM classification; preserve frozen comparison IDs and establish live spending controls before API calls.
```

<a id="phase-4"></a>

### Phase 4 — Structured LLM classifier

- [x] Request and validate the seven-label structured output.
- [x] Handle refusals, invalid outputs and unavailable responses explicitly.
- [x] Freeze prompt and settings before held-out evaluation.
- [x] Set a spending allowance and use the same held-out subset as the classical baseline.

Evidence / notes:

```text
Status: Done
Files or links: experiments/llm_classifier.py; app/clients/openai_transport.py; evals/collect_classification.py; tests/test_classification_transport.py; tests/test_collect_classification.py; evals/reports/week3-llm-02.json; evals/reports/week3-llm-02.rows.jsonl; original run 01 preserved
Command / review procedure: ../.venv/bin/python -m unittest discover -s tests -q; saved row/summary arithmetic and ID/hash checks; mocked no-key dry-run; official pricing verification
Dataset / prompt / model / policy versions (where relevant): Frozen Phase 2 70-ID subset; model gpt-6-luna; saved classifier/collector/base hashes match current code; transport hash matches committed HEAD, with only a docstring difference in working copy; saved budget USD 5, reserve USD 0.01; no new requests made during review
Observed result / metrics: 224 tests pass. Saved run: 70 attempted, 70 schema-valid/correct, zero failures/skips; input 38,375 tokens, output 2,134; mean end-to-end classification 1,193.38ms. All 70 unique IDs match frozen subset order. Dry-run plans 70 with no client or files.
What this proves: Provider composition, held-out prediction capture, progress/evidence persistence and current-source provenance. Saved counts, tokens, latency and supplied-rate cost arithmetic agree with records.
Limitations / unverified behavior: Run 02 uses USD 0.10 input/0.50 output per million; estimated cost USD 0.0049045 verified from token counts. Use run 02 for comparison; original run 01 used incorrect rates and is retained as historical evidence. Estimates exclude cache discounts/account premiums, not invoices. Collector docstring still lists old rates; nonblocking cleanup. Synthetic variants limit generalization claims.
Open question / blocker: None for Phase 4. Correct stale command example without rerunning the API.
Next action: Phase 5 error analysis and deployment recommendation using classical report and LLM run 02.
```

<a id="phase-5"></a>

### Phase 5 — Error analysis and recommendation

- [x] Report confusion matrices, accuracy, precision, recall and F1 for both classifiers.
- [x] Inspect the class where false positives are most costly.
- [x] Explain training versus inference, overfitting and split roles.
- [x] Write classifier-comparison.md with a deployment recommendation and a task where a $0 deterministic classifier wins.

Evidence / notes:

```text
Status: Done
Files or links: docs/learning-notes/classifier-comparison.md; evals/reports/week3-comparison-01.json; interview explanations from 2026-11-30
Command / review procedure: Read whole note against Phase 5 checklist; verify reported counts/per-class metrics against saved paired JSON; resolve Markdown links; git diff --check
Dataset / prompt / model / policy versions (where relevant): Frozen 70-ID comparison; classical run 01 and LLM run 02
Observed result / metrics: Note accurately reports 60/70 vs 70/70, macro-F1 0.8571 vs 1.0, classical refund precision 0.5/recall 1.0; learning and shadow-mode recommendation supported by interview refinements. Both confusion matrices (98 cells) and all 14 per-class rows match saved results; all four evidence links resolve.
What this proves: Learner understands training/inference, split roles, leakage, metric consequences, repeated-wording limits, prompt tuning vs fine-tuning and bounded pilot safeguards.
Limitations / unverified behavior: Synthetic wording diversity limits generalization; shadow-mode pilot is a recommendation, not an executed production experiment. No code tests rerun for this documentation-only review; Phase 6 clean-source checks remain pending.
Open question / blocker: None for Phase 5.
Next action: Phase 6 local ship and learning handoff.
```

<a id="phase-6"></a>

### Phase 6 — Local ship and learning handoff

- [x] Document setup and exact offline/test/eval commands from the project root.
- [x] Verify the slice from a clean source checkout and record dependency/environment limitations.
- [x] Complete the deliverable inventory and curriculum exit-criteria evidence below.
- [x] Reuse the Phase 5 comparison note; link tested failure behavior, environment limitations and next action from the local guide.

Evidence / notes:

```text
Status: Done
Files or links: docs/week-03/local-guide.md; docs/learning-notes/classifier-comparison.md; evals/verify_week3.py; evals/reports/week3-local-verification-02.json (final); evals/reports/week3-local-verification-01.json (historical); README.md
Command / review procedure: ../.venv/bin/python -m evals.verify_week3 --output evals/reports/week3-local-verification-02.json; JSON result review; relative Markdown link checks; git diff --check
Dataset / prompt / model / policy versions (where relevant): Packaged source commit 1c1bb847795e9d0a43b1c66991603c06c024750a exported using git archive; Python 3.13 existing environment; saved classical run 01/LLM run 02/comparison 01
Observed result / metrics: Nine verification checks pass, including 230 tests, byte-identical CSV/row splits/subset, reproduced classical predictions/metrics, reproduced paired comparison and zero-request dry-run. Final report 02 verifies the packaged commit including the local guide and verifier; report 01 retains earlier implementation-only evidence.
What this proves: Committed implementation is reproducible using installed dependencies; local commands and evidence inventory are documented. Existing missing-usage tests exercise a deliberate failure. Phase 5 already supplies tradeoff/limitations/recommendation; no second essay required.
Limitations / unverified behavior: No fresh dependency installation; direct pins do not lock transitive dependencies. Final evidence/tracker additions follow the verified packaged commit; no implementation changes afterward. No live provider rerun, deployment or browser-state claim.
Open question / blocker: None for the local slice. Retain environment/source-scope limitations.
Next action: Orient to Week 4; closeout files are committed locally. User controls browser Required readings and checkpoint completion.
```

## Deliverable inventory

Paths below are relative to the project root; they are target artifacts, not claims that files already exist.

| Curriculum deliverable | Primary phase | Status | Evidence |
| --- | --- | --- | --- |
| `experiments/classical_classifier.py` | 3 | Done | 201 tests; CLI and saved report reproduced |
| `experiments/llm_classifier.py` | 4 | Done | 224 tests; frozen live run 02 records 70/70 correct |
| `data/payment_issues.csv` | 2 | Done | 1,050 validated rows; dataset hash and template/row provenance saved |
| `docs/learning-notes/classifier-comparison.md` | 5 | Done | Matrices/per-class metrics verified; interpretation, limitations and pilot recommendation reviewed |

## Failure and experiment coverage

Curriculum failure pass: Inspect the confusion matrix. Find the class where a false positive is most costly, then decide whether accuracy or recall should lead your deployment recommendation.

Use the plan’s phase checks to enumerate individual cases. Add one row per failure/experiment; separate represented inputs from executed and reviewed results.

| Case / experiment | Dataset or fixture ID | Test / eval command | Expected outcome | Observed outcome / evidence | Status |
| --- | --- | --- | --- | --- | --- |
| Template-family train/test leakage | Frozen family manifest + dataset | Archived-source suite and dataset regeneration | No cross-split template lineage or exact-text overlap | Phase 2 checks and byte reproduction pass; semantic independence remains limited | Done |
| Invalid or refused LLM classification | Mocked classifier/provider cases | Full unittest suite | Explicit errors; retain usage; no fabricated unknown | Tests pass; no errors in live run 02 | Done |
| Costly false positive by class | Paired 70-ID report | Note + metric review | Explain operational consequences | Classical refund precision 0.5; ten misroutes; no action authorization | Done |
| Validation versus held-out performance | Frozen family splits | Classical CLI + 201 tests | Select on validation; report held-out results | Validation macro-F1 1.0; test 0.8571; 30 refund false positives | Done |

## Curriculum exit criteria evidence

These retain the curriculum’s exact exit checks. Link each checked item to phase evidence; thresholds require actual measurements with denominators, not intended targets.

- [x] Explain training vs inference
- [x] Explain train, validation, and test data
- [x] Explain overfitting
- [x] Explain precision vs recall and when F1 helps
- [x] Name a task where a $0 deterministic classifier wins
- [x] Write a deployment recommendation

| Criterion or metric | Supporting phase / evidence | Result / denominator | Remaining gap |
| --- | --- | --- | --- |
| Training/inference, split roles, leakage and overfitting | Phase 5 note Learning + interview | Explanations reviewed | Explained; committed-source verification completed with existing dependencies |
| Precision/recall/F1 and operational cost | Phase 5 note Error analysis + tables | Both matrices and 14 per-class rows verified | None for Phase 5 |
| Deterministic task and deployment recommendation | Phase 5 note Recommendation | Trusted-code mapping; bounded shadow pilot with fallback and monitoring | Pilot is proposed, not executed |

## Session log

Append verified work without rewriting earlier evidence.

| Date | Phase | Timebox | Completed / reviewed | Evidence | Next action |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — |

| 2026-11-01 | Phase 1 | Review | Label and split contract verified; Phase 1 Done | 189 tests pass; policy hashes and family coverage verified; no model requests | Phase 2 dataset generation and leakage checks |

| 2026-11-01 | Phase 2 | Data generation | Synthetic dataset and leakage evidence generated; phase remains In progress | 1,050 rows, 70 templates, 195 tests; reserved 70 test IDs | Confirm comparison budget fit before closing Phase 2 |

| 2026-11-03 | Phase 2 | Cleanup / verification | Phase 2 Done; removed premature budget planner and funding gate | 195 tests pass; CSV bytes, split assignments and 70 comparison IDs unchanged; hashes refreshed | Phase 3 classical baseline; live spending controls deferred to Phase 4 |

| 2026-11-06 | Phase 3 | Review / verification | Classical baseline Done; no core code modified | 201 tests; saved source hash matches; CLI predictions reproduced; overwrite refused; full test 180/210 and common subset 60/70 | Phase 4 structured classifier and spending controls |

| 2026-11-10 | Phase 4 | Offline review | Adapter and prompt reviewed; phase In progress | 211 tests initially pass; expanded malformed-output test exposes bytes/bytearray acceptance | Add string guard, then provider wiring and live controls |

| 2026-11-10 | Phase 4 | Follow-up review | Offline adapter passes; phase remains In progress | 211 tests pass including non-string output subcases; git diff --check clean | Provider wiring, frozen settings and spending controls |

| 2026-11-11 | Phase 4 | Collector-only review | Reviewed collect(); CLI explicitly excluded | Original seven collector tests pass; added per-record unknown-cost assertions expose two failures: missing usage emits cost "0" instead of null | Set record cost only when usage exists; CLI remains separate unfinished work |

| 2026-11-11 | Phase 4 | CLI / saved-run review | Provider/collector behavior verified; pricing evidence needs correction | 224 tests; 70/70 correct, no skips/errors; hashes and arithmetic verified; standard uncached estimate USD 0.004903 | Correct cost evidence offline; preserve original run |

| 2026-11-11 | Phase 4 | Follow-up review | Phase 4 Done; corrected-price live run 02 verified | 224 tests; 70 unique frozen IDs, 70/70 correct; USD 0.0049045 estimated; 1.193s mean; transport source matches HEAD plus docstring-only working edit | Phase 5 comparison; stale command rates are nonblocking cleanup |

| 2026-12-01 | Phase 5 | Note review | Learning and recommendation accepted; phase remains In progress | Counts/metrics verified; LLM matrix/table absent; manifest link broken | Add LLM metrics and repair link, then closeout review |

| 2026-12-01 | Phase 5 | Closeout review | Phase 5 Done; no blocking findings | 98 matrix cells, 14 per-class rows and four links verified; interview-backed learning and recommendation accepted | Phase 6 setup, clean-source verification and handoff |

| 2026-12-01 | Phase 6 | Packaging cleanup / verification | Local Week 3 slice Done; removed duplicate essay requirement and redundant handoff brief | 230 tests + nine archived-source checks pass for 1232883; local guide links resolve; Phase 5 analysis reused | User commit/browser checks, then Week 4 orientation |

| 2026-12-01 | Phase 6 | Final commit / verification | Week 3 closed locally; packaged source and closeout docs committed | Commit 1c1bb84 passes 230 tests and all nine checks; final verification report 02 | Browser checks remain user-controlled; Week 4 orientation |

## Definition of done

- [x] All six phase checklists and exit gates have reviewed evidence.
- [x] Every curriculum deliverable is present and its purpose verified.
- [x] Every curriculum exit criterion above is supported by evidence.
- [x] Required failure cases and experiments have saved results, including misses and limitations.
- [x] Setup, commands and environment assumptions are documented and verified from clean source.
- [x] Phase 5 analysis explains the primitive, measurements and tradeoff; local guide links the deliberate failure test.
- [x] The next smallest action and remaining gaps are recorded.
- [x] Supported browser checkpoints are identified; no browser completion or production readiness is inferred.
