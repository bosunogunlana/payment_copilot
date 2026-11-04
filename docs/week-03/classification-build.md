# Week 3 Phase 1 — Label and split contract

Objective: define the seven-label task and family-level split boundary before
producing training data. Timebox: 45–60 minutes. Required reading completion
remains unverified; review Week 3 classification/generalization and metric resources.

## Ownership and files

- `data/week3/label_policy.json`: proposed seven labels, examples, ambiguity policy
  and costly mistakes. Assistant-owned starting policy; review its boundaries.
- `data/week3/template_families.json`: ten proposed family design slots. Each will
  cover all seven labels. Actual template wording belongs to Phase 2.
- `data/week3/split_manifest.json`: explicit family assignments and policy hashes.
  Seven families train, one validation, two test. This is a family ratio, not a
  guarantee of row counts; balance label/row counts during Phase 2 generation.
- `experiments/classification_contract.py`: learner-owned models and validation.
- `tests/test_classification_contract.py`: executable acceptance, including leakage
  and mutation cases. No sklearn, provider calls or classifier training required.

No application classifier is implemented in this build. Do not reuse Diagnosis
as the support-label output model: this task classifies a reported issue/intent,
not a verified payment outcome. Classification never authorizes retries or refunds.

## Class and function structure

Use StrEnum for IssueLabel and Split; Pydantic models for external row/manifest
validation; plain module functions for cross-row/split consistency.

```python
class IssueLabel(StrEnum):
    # provider_timeout, insufficient_funds, authorization_failure,
    # duplicate_payment, network_error, refund, unknown
    ...

class Split(StrEnum):
    # train, validation, test
    ...

class SupportMessage(BaseModel):
    message_id: str
    text: str
    label: IssueLabel
    family_id: str

class SplitManifest(BaseModel):
    version: int
    label_policy_sha256: str
    template_families_sha256: str
    assignment_method: str
    family_to_split: dict[str, Split]


def validate_manifest(
    manifest: SplitManifest, *, family_ids: set[str],
) -> None: ...


def split_rows(
    rows: list[SupportMessage], *, manifest: SplitManifest,
) -> dict[Split, list[SupportMessage]]: ...
```

Models forbid extra fields. Row text/IDs must be nonblank after stripping;
reject nonstrings. Accept enum wire strings through normal enum parsing (do not
apply blanket strict mode that rejects JSON enum strings). Manifest version is
strict int 1 (exclude bool); hashes are lowercase 64-character hex strings.
Family mapping keys and assignment_method must be nonblank. No mutable defaults.

## Data flow and invariants

Read policies -> parse frozen manifest -> validate mapping coverage -> parse
individual rows -> validate IDs/duplicate text -> derive split from family only.

`validate_manifest` requires exact equality between manifest family keys and
family_ids, with at least one family in every split. Reject unknown or missing
families; never silently assign a default split. Hash verification for the supplied
policy artifacts is covered by the scaffold tests; preserve byte hashes when
freezing the reviewed policy. Version and refresh the hashes for deliberate edits.

`split_rows` returns all three Split keys, preserving input order inside each.
Reject duplicate message IDs, unknown families and identical normalized text
across DIFFERENT splits. Normalize with casefold plus whitespace collapse only;
keep the original row text intact. Same-split duplicate text is allowed at this
contract boundary and can be counted/deduplicated in Phase 2.

Return lists of the supplied rows without changing the input order or mutating
rows. Assigning at the family level prevents variants of the same template from
being randomized into both training and evaluation. Exact-text checks cannot
prove that paraphrases are independent: manual template review still matters.

Stable IDs: family-label-variant index, assigned before shuffling. A revision to
base wording/family policy must be versioned; do not recycle IDs for new meaning.
Train is for fitting TF-IDF/classifier; validation for selection and prompt tuning;
test stays untouched until the comparison is frozen. No test examples in few-shot
prompts. Later compare both models on the SAME held-out rows within the allowance.

## Acceptance and stop boundary

```sh
../.venv/bin/python -m unittest discover -s tests -p test_classification_contract.py -v
```

Artifact tests pass immediately. Core acceptance intentionally fails to import
until experiments/classification_contract.py exists. Implement the models, then
manifest coverage, then row splitting/duplicate checks as one related batch.
Evidence for review: passing tests, your label-boundary decisions and the frozen
manifest. Scaffolding does not establish phase completion.

Stop before generating ~1,000 messages, fitting features or calling an LLM.
Those belong to subsequent phases. No new dependencies are needed here.

## Phase 2 result and next boundary

The offline dataset is generated: 1,050 rows across seven labels, with 70 base
templates and frozen 735/105/210 train/validation/test partitions. Both classifiers
share the reserved 70 test IDs. Dataset generation, validation and subset
reservation require no spending allowance; paid execution controls belong to
Phase 4. The earlier Phase 2 budget-planning gate and helper were removed.

Review `data/week3/README.md` and run the dataset tests to reproduce this evidence.
Phase 3 owns TF-IDF/logistic-regression implementation; no classifier is added by
this cleanup. Keep the synthetic-template independence limitations visible.
