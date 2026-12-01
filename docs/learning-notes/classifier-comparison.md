# Week 3 — Classifier comparison

The goal for Week 3 was to compare a classical ML classifier (TF-IDF with
logistic regression) against an LLM classifier for payment-support issues.
Both classifiers evaluated the same 70 messages, with ten messages per label,
and assigned each message to one of seven predefined categories.

The classical pipeline learned its vocabulary, IDF weights and classifier
weights from training data partitioned using the
[split manifest](../../data/week3/split_manifest.json). Validation macro-F1
selected C=0.1 through the smaller-C tie-break. The LLM used a fixed prompt and
structured label schema.

Evidence: [paired comparison](../../evals/reports/week3-comparison-01.json),
[classical run](../../evals/reports/week3-classical-01.json),
[LLM run 02](../../evals/reports/week3-llm-02.json).

## Results

| Metric | Classical | LLM |
| --- | ---: | ---: |
| Correct | 60/70 | 70/70 |
| Accuracy | 85.7% | 100% |
| Macro-F1 | 0.8571 | 1.0000 |
| Refund precision | 0.50 | 1.00 |
| Refund recall | 1.00 | 1.00 |
| API fee estimate, all 70 | $0 | $0.0049045 |
| Mean measured inference time per message | 0.02184 ms | 1,193.38 ms |

Classical timing is a local batch prediction divided by 70, while LLM timing
measures sequential classification requests, including provider round trips.
These are different workloads, not a controlled serving-latency comparison.

In both confusion matrices, rows are actual labels and columns are predicted
labels. Diagonal cells are correct predictions. The all-zero
`__no_prediction__` column is omitted because neither run had failures or skips.

## Classical confusion matrix

| Actual ↓ / Predicted → | Duplicate payment | Insufficient funds | Refund | Provider timeout | Authorization failure | Network error | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Duplicate payment | 5 | 0 | 5 | 0 | 0 | 0 | 0 |
| Insufficient funds | 0 | 5 | 5 | 0 | 0 | 0 | 0 |
| Refund | 0 | 0 | 10 | 0 | 0 | 0 | 0 |
| Provider timeout | 0 | 0 | 0 | 10 | 0 | 0 | 0 |
| Authorization failure | 0 | 0 | 0 | 0 | 10 | 0 | 0 |
| Network error | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
| Unknown | 0 | 0 | 0 | 0 | 0 | 0 | 10 |

## Classical per-class metrics

| Label | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| Duplicate payment | 1.00 | 0.50 | 0.667 | 10 |
| Insufficient funds | 1.00 | 0.50 | 0.667 | 10 |
| Refund | 0.50 | 1.00 | 0.667 | 10 |
| Provider timeout | 1.00 | 1.00 | 1.000 | 10 |
| Authorization failure | 1.00 | 1.00 | 1.000 | 10 |
| Network error | 1.00 | 1.00 | 1.000 | 10 |
| Unknown | 1.00 | 1.00 | 1.000 | 10 |

## LLM confusion matrix

| Actual ↓ / Predicted → | Duplicate payment | Insufficient funds | Refund | Provider timeout | Authorization failure | Network error | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Duplicate payment | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Insufficient funds | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| Refund | 0 | 0 | 10 | 0 | 0 | 0 | 0 |
| Provider timeout | 0 | 0 | 0 | 10 | 0 | 0 | 0 |
| Authorization failure | 0 | 0 | 0 | 0 | 10 | 0 | 0 |
| Network error | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
| Unknown | 0 | 0 | 0 | 0 | 0 | 0 | 10 |

## LLM per-class metrics

| Label | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| Duplicate payment | 1.00 | 1.00 | 1.000 | 10 |
| Insufficient funds | 1.00 | 1.00 | 1.000 | 10 |
| Refund | 1.00 | 1.00 | 1.000 | 10 |
| Provider timeout | 1.00 | 1.00 | 1.000 | 10 |
| Authorization failure | 1.00 | 1.00 | 1.000 | 10 |
| Network error | 1.00 | 1.00 | 1.000 | 10 |
| Unknown | 1.00 | 1.00 | 1.000 | 10 |

## Error analysis

The classical classifier correctly classified every message except five
duplicate-payment and five insufficient-funds messages, which it classified as
refund. For example, the duplicate-payment row and refund column contain five:
five actual duplicate-payment messages were incorrectly assigned to refund.
Therefore:

- Refund recall = 10 / 10 = 100%: it missed no actual refund messages.
- Refund precision = 10 / 20 = 50%: half its refund predictions were incorrect.

The ten errors represent two repeated wording patterns, rather than ten
independent failures. The classical model generalized to some unseen
formulations of duplicate payments and insufficient funds, but failed on the
follow-up formulations.

For a refund support queue, I would prioritize precision because incorrect
routing creates unnecessary investigation and can delay duplicate-payment or
insufficient-funds cases. I would still monitor recall and keep a general-support
fallback for missed refund requests. These are routing consequences: a refund
label does not authorize a refund, retry or other payment action.

## Learning

Training and inference have different responsibilities. During training, TF-IDF
learns the vocabulary and IDF weights, while logistic regression learns the
weights connecting those features to labels. During inference, the frozen
pipeline applies that learned state to a new message without changing it.

I used 70% of the data for training, 10% for validation and 20% for testing.
Training learns the pipeline's state, validation selects settings such as C,
and testing measures the frozen choice. Fitting TF-IDF on all messages would
leak vocabulary and document-frequency information from validation and test,
even if logistic regression only used training labels. Splitting by template
family keeps identifier variants of related wording in the same partition.

Perfect validation performance followed by 85.7% test accuracy does not alone
prove overfitting. It can also indicate that validation wording is easier or
less representative of unseen families. Labels were balanced in this experiment;
the gap concerned wording coverage rather than an underrepresented category.
I would inspect class-level errors and language patterns before drawing a
conclusion about overfitting.

Precision measures how often predictions for a label are correct; recall
measures how many actual examples of that label are found. The classical model
found all ten refunds, but predicted refund twenty times. Its refund recall was
100% and precision was 50%. F1 combines precision and recall, but the operational
consequences determine which metric deserves more weight.

The dataset contains 1,050 rows but only 70 base wordings. Changing payment IDs
does not create independent linguistic examples. The LLM's 70/70 result shows
that it handled this frozen synthetic subset; it does not establish production
reliability, calibrated confidence or resistance to embedded instructions.

Changing the prompt is prompt tuning, not model fine-tuning: model weights do
not change. If I repeatedly adjust the prompt after inspecting test errors, that
set becomes development data. Even if it resembles production, I need a fresh,
untouched test set to independently evaluate the frozen revised prompt.

## Recommendation

I would choose the LLM classifier for a limited support-routing pilot because
it classified all 70 evaluation messages correctly, compared with 60 for the
classical pipeline. This supports a pilot, not a claim that the LLM will always
be more accurate. Changing categories would require an updated label contract,
prompt and evaluation; prompt tuning does not guarantee a correct result.

The saved LLM run cost an estimated $0.0049045 in API fees and averaged about
1.193 seconds per classification. The classical pipeline had no API fee and was
much faster in its local batch measurement. The LLM avoids hosting model
inference, but still requires credential management, timeouts, spending controls,
monitoring and provider-outage handling. The small classical pipeline is also
operationally simple. Neither approach has zero total operating cost.

I would begin in shadow mode on an authorized sample of real support messages,
leaving existing routing unchanged. Independent reviewers would label the
messages so I can measure per-class precision and recall, including ambiguous
messages, unseen wording, realistic class imbalance and embedded instructions.
Human review and independent authorization checks would remain required before
any payment action. Incorrect routing can still cause delays, so a general
support fallback and routing audits are necessary.

Before the pilot, I would define acceptable per-class quality, failure-rate,
latency and cost thresholds. I would monitor timeouts, refusals, malformed
responses, fallback rates and p95 latency, alongside accuracy and per-class
precision/recall from reviewed examples. Traces would record model/prompt
versions, outcomes, latency and usage, with sensitive content redacted and
retention limited. I would compare total operating cost against human handling
time saved, including the extra work caused by misrouting.

If those thresholds fail, I would pause the pilot or restore existing routing,
inspect the recorded evidence and evaluate changes offline before resuming.
Broader deployment would require representative real-message evaluation and
evidence that quality and reliability hold under the expected workload.

A deterministic rules classifier would be preferable when a trusted simulator
emits a documented code such as `DNS_RESOLUTION_FAILED`, which maps directly to
`network_error`. That mapping is fast, cheap and auditable, with unknown codes
falling back to `unknown`. HTTP 500 alone would not establish a network failure;
it indicates a server error. A language model adds little when the structured
input already identifies the condition unambiguously.
