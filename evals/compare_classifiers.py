"""Compare saved support-classification predictions offline; never invoke either classifier."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from experiments.classification_contract import IssueLabel, SupportMessage

ROOT = Path(__file__).resolve().parents[1]
LABELS = [label.value for label in IssueLabel]
NO_PREDICTION = "__no_prediction__"


def align_predictions(classical, llm, *, message_ids, expected_by_id):
    """Reject duplicate/missing/extra IDs and compare in frozen subset order."""
    if not message_ids or len(set(message_ids)) != len(message_ids):
        raise ValueError("Comparison IDs must be nonempty and unique")
    indexed = []
    for name, rows in (("classical", classical), ("llm", llm)):
        lookup = {row["message_id"]: row for row in rows}
        if len(lookup) != len(rows) or set(lookup) != set(message_ids):
            raise ValueError(f"{name} predictions must exactly cover comparison IDs")
        for message_id, row in lookup.items():
            expected = expected_by_id[message_id]
            if expected not in LABELS or row["expected"] != expected:
                raise ValueError(f"{name} expected label mismatch: {message_id}")
            predicted = row["predicted"]
            if predicted is not None and predicted not in LABELS:
                raise ValueError(f"Invalid predicted label: {predicted}")
            failed = row.get("error") is not None or row.get("skip_reason") is not None
            if predicted is not None and failed:
                raise ValueError("A failed/skipped record cannot contain a prediction")
            if predicted is None and not failed:
                raise ValueError("A missing prediction must have an error or skip reason")
        indexed.append(lookup)
    return [
        {"message_id": key, "expected": expected_by_id[key],
         "classical": indexed[0][key]["predicted"],
         "llm": indexed[1][key]["predicted"],
         "llm_error": indexed[1][key].get("error"),
         "llm_skip_reason": indexed[1][key].get("skip_reason")}
        for key in message_ids
    ]


def metrics(records, *, model):
    """Seven true-label rows; an eighth predicted column retains failures/skips."""
    if not records:
        raise ValueError("Metrics require records")
    columns = LABELS + [NO_PREDICTION]
    matrix = [[0] * len(columns) for _ in LABELS]
    for row in records:
        prediction = row[model] if row[model] is not None else NO_PREDICTION
        matrix[LABELS.index(row["expected"])][columns.index(prediction)] += 1
    per_class = {}
    for index, label in enumerate(LABELS):
        tp = matrix[index][index]
        support = sum(matrix[index])
        fp = sum(row[index] for row in matrix) - tp
        fn = support - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
        per_class[label] = dict(precision=precision, recall=recall, f1=f1,
                                support=support, false_positives=fp, false_negatives=fn)
    correct = sum(matrix[i][i] for i in range(len(LABELS)))
    return {
        "total": len(records), "correct": correct,
        "accuracy": correct / len(records),
        "macro_f1": sum(row["f1"] for row in per_class.values()) / len(LABELS),
        "row_labels": LABELS, "column_labels": columns,
        "confusion_matrix": matrix, "per_class": per_class,
        "no_prediction": sum(row[-1] for row in matrix),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--classical", type=Path, default=ROOT / "evals/reports/week3-classical-01.json")
    parser.add_argument("--llm", type=Path, default=ROOT / "evals/reports/week3-llm-02.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("Output already exists; choose a new report path")
    dataset = ROOT / "data/payment_issues.csv"
    subset_path = ROOT / "data/week3/comparison_subset.json"
    llm_rows_path = args.llm.with_suffix(".rows.jsonl")
    classical = json.loads(args.classical.read_text())
    llm = json.loads(args.llm.read_text())
    subset = json.loads(subset_path.read_text())
    dataset_hash = hashlib.sha256(dataset.read_bytes()).hexdigest()
    subset_hash = hashlib.sha256(subset_path.read_bytes()).hexdigest()
    if any(value != dataset_hash for value in (
        subset["dataset_sha256"], classical["provenance"]["dataset_sha256"],
        llm["metadata"]["dataset_sha256"],
    )):
        raise ValueError("Dataset hashes must match")
    if classical["provenance"]["comparison_subset_sha256"] != subset_hash or llm["metadata"]["artifact_hashes"]["comparison_subset.json"] != subset_hash:
        raise ValueError("Frozen subset hashes must match")
    if llm["status"] != "finished" or llm["metadata"]["message_ids"] != subset["message_ids"]:
        raise ValueError("Use a finished run with the frozen comparison IDs")
    with dataset.open(encoding="utf-8", newline="") as handle:
        messages = [SupportMessage.model_validate(row) for row in csv.DictReader(handle)]
    expected = {row.message_id: row.label.value for row in messages}
    llm_rows = [json.loads(line) for line in llm_rows_path.read_text().splitlines()]
    paired = align_predictions(classical["comparison_subset"]["predictions"], llm_rows,
                               message_ids=subset["message_ids"], expected_by_id=expected)
    report = {
        "version": 1,
        "input_sha256": {str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path):
                         hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (args.classical.resolve(), args.llm.resolve(), llm_rows_path.resolve(), dataset, subset_path)},
        "scorer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "classical": metrics(paired, model="classical"), "llm": metrics(paired, model="llm"),
        "paired_predictions": paired,
        "disagreements": [row for row in paired if row["classical"] != row["llm"]],
        "operational_evidence": {
            "classical": {key: classical["comparison_subset"][key] for key in
                          ("inference_total_ms", "inference_mean_ms", "api_cost_usd")},
            "llm": {"model": llm["metadata"]["model"], "money": llm["metadata"]["money"],
                    "saved_summary": llm["summary"]},
            "latency_caveat": "Classical: one local batch predict; LLM: sequential classifier calls including provider round trips. Means are workload-specific, not a controlled serving benchmark.",
            "cost_caveat": "API fee estimate only; local hardware/training/operations excluded. Rates are copied from the saved run, not newly verified here.",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name in ("classical", "llm"):
        result = report[name]
        print(f"{name}: {result['correct']}/{result['total']}, macro-F1={result['macro_f1']:.4f}")
    print(f"Disagreements: {len(report['disagreements'])}; report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
