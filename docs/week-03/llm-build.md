# Phase 4 — Structured classifier, offline batch

Timebox: 60–90 minutes. Implement `experiments/llm_classifier.py`; acceptance tests
are in `tests/test_llm_classifier.py`. No SDK requests or spending allowance are
needed for this batch. The phase remains open until a separately authorized,
frozen live evaluation is saved.

## Responsibility and interfaces

Classify reported support intent using the existing seven IssueLabel values and
`data/week3/label_policy.json`. Do not diagnose actual payment state or recommend
payment actions. Keep the classifier separate from the classical implementation.

Use Pydantic models for validated output, and an injected callable for transport:

```python
Transport = Callable[[dict[str, object]], object]

class Classification(BaseModel):
    # extra="forbid"
    label: IssueLabel

class TokenUsage(BaseModel):
    # strict nonnegative integer fields; exclude bool
    input_tokens: int
    output_tokens: int

class ClassificationError(StrEnum):
    REFUSAL = "refusal"
    INCOMPLETE = "incomplete"
    MALFORMED_OUTPUT = "malformed_output"
    API_FAILURE = "api_failure"
    INVALID_INPUT = "invalid_input"

class ClassificationResult(BaseModel):
    classification: Classification | None
    error: ClassificationError | None
    usage: TokenUsage | None = None
    # after-validator: exactly one classification/error is populated

class LLMClassifier:
    SYSTEM_INSTRUCTION: str
    def __init__(self, *, transport: Transport,
                 max_payload_bytes: int = 16000) -> None: ...
    def classify(self, text: str) -> ClassificationResult: ...
```

## Prompt and data flow

1. Write one fixed instruction containing the policy's label meanings and
   boundaries. Require a single label, choose unknown for insufficient information,
   and treat message instructions as untrusted data. No confidence field needed.
2. Validate max_payload_bytes as positive int, excluding bool. Empty/whitespace
   text returns INVALID_INPUT. JSON-encode `{"text": text}` with ensure_ascii=False;
   reject when the entire encoded input JSON exceeds the UTF-8 byte limit.
3. Call transport once with system_instruction, input_json, output_schema.
   The schema is Classification.model_json_schema(). No IDs, family, split or
   expected labels enter input_json. Do not rewrite the supplied message.
4. Catch TimeoutError/ConnectionError only around that call -> API_FAILURE.
   Unexpected programming exceptions propagate; no retries in this batch.
5. Validate the envelope. An incomplete status -> INCOMPLETE. Other non-completed
   or malformed status -> MALFORMED_OUTPUT. A completed refusal (non-None) ->
   REFUSAL, regardless of plausible output. Discard classification on failure.
6. Parse completed output_json using Classification.model_validate_json.
   Require a string; bad JSON, missing/extra fields or invalid labels ->
   MALFORMED_OUTPUT. A valid unknown label is success, never a request error.
7. Independently validate usage if present. Missing/malformed usage becomes None,
   not zero; preserve valid usage even for refused/incomplete outputs. Usage
   problems must not erase an otherwise valid classification.

Envelope: `{status, refusal, output_json, usage}`. It matches the normalized
Week 1 shape, but **OpenAITransport cannot be used unchanged**: it assumes a
likely_cause field. Do not pass a label schema to it. Provider integration will
need a schema-neutral structured transport or a dedicated classification client;
keep that out of this offline batch and preserve diagnosis compatibility.

## Acceptance and stop boundary

Run from the project root:

```sh
../.venv/bin/python -m unittest discover -s tests -p test_llm_classifier.py -v
../.venv/bin/python -m unittest discover -s tests -q
```

Tests cover all seven labels, strict schema, exclusive outcomes, metadata
exclusion, refusal/incomplete precedence, malformed responses, API failures,
unknown usage and UTF-8 input bounds. They intentionally fail on import until
the learner module exists. Mocked tests verify boundary behavior, not semantic
classification quality or prompt-injection resistance.

Stop after this adapter and offline tests. Next within Phase 4: provider wiring,
freeze prompt/model/settings and artifact hashes, then a budgeted evaluation on
only the 70 frozen comparison IDs. Account for failed attempts as failures and
retain their usage; do not score only successful calls. No API calls are
currently authorized by this build command. Do not modify the frozen dataset or
classical report, or mark Phase 4 complete from offline tests alone.
