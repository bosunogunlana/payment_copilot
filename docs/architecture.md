# Architecture and trust boundaries

PaymentCopilot separates application decisions from provider requests and
synthetic evidence access.

```text
Diagnosis adapter ── structured transport ── model provider
Tool model ── tool loop ── gateway ── fixture reader
                    │
             trusted application context
```

## Diagnosis

The deterministic baseline and LLM diagnosis adapter share validated domain
models, but they are independent implementations. The LLM does not invoke the
baseline. OpenAITransport prepares a supplied output schema and normalizes the
provider envelope; application adapters validate the returned diagnosis or label.
Schema validity does not establish factual correctness.

## Tool calling

ToolModel normalizes provider calls/text; ToolLoop correlates call IDs and tool
results and limits model turns and tool executions. The application supplies
trusted identity separately from model-selected arguments. ToolGateway validates
arguments and authorizes evidence access before invoking readers. A model tool
request is not an authorization decision. Current tools read fixture evidence.

The provider client translates conversation records and preserves provider output
items needed for continuation. SDK client lifetime belongs to the caller.
Independent adapters can share an injected SDK client.

## Failures and effects

Expected failures use explicit error contracts. Unknown business evidence is
separate from transport or validation failure. Bounded retry/backoff is tested
separately from the tool loop; do not assume every loop invocation automatically
retries. A successful completed operation is retained even when it returns late.
Fake idempotency is scoped, serial and in-memory, not a durable transactional
production guarantee.

## Classification and evaluation

The classical pipeline fits vocabulary, IDF and classifier weights on training
text only. Validation selects configuration; test predictions remain frozen.
LLM classification takes only message text and returns a validated seven-label
result or explicit error. Neither classification nor diagnosis authorizes payment
actions. Data/labels/provider output are untrusted application inputs.

Collectors retain prediction failures, token usage when available and explicit
unknown cost when usage is unavailable. Cost reservations precede calls; missing
usage or a reservation overrun stops further calls. There is no provider-enforced
budget cap. Historical experiment artifacts preserve their original hashes and
source paths even when repository organisation changes.
