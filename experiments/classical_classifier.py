"""Classical Classifier (without LLM): A supervised text classifier such that given a
support message, predict one of the seven issue labels
"""

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from time import perf_counter
from typing import TypedDict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import Pipeline

from evals.generate_payment_issues import audit, load_inputs
from experiments.classification_contract import (
    IssueLabel,
    Split,
    SupportMessage,
    split_rows,
)


@dataclass
class FitResult:
    pipeline: Pipeline
    selected_c: float
    validation_scores: list[dict[str, float]]
    training_ms: float
    validation_ms: float


def build_pipeline(*, C: float = 1.0, random_state: int = 42) -> Pipeline:
    if isinstance(C, bool):
        raise ValueError("C cannot be boolean")
    if not isinstance(C, (float, int)):
        raise ValueError("C must be float/int")
    if not isfinite(C) or C <= 0:
        raise ValueError("C must be finite and greater than 0")

    vectorizer = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=1)
    classifier = LogisticRegression(C=C, max_iter=1000, random_state=random_state)

    pipeline_steps = [("tfidf", vectorizer), ("classifier", classifier)]

    return Pipeline(steps=pipeline_steps)


def fit_baseline(
    train_rows: list[SupportMessage],
    validation_rows: list[SupportMessage],
    *,
    c_values: tuple[float, ...] = (0.1, 1.0, 10.0),
    random_state: int = 42,
) -> FitResult:
    if not train_rows:
        raise ValueError("train data cannot be empty")
    if not validation_rows:
        raise ValueError("validation data cannot be empty")

    train_texts = [row.text for row in train_rows]
    train_labels = [row.label.value for row in train_rows]
    if len(set(train_labels)) < 2:
        raise ValueError("need at least 2 training labels")

    validation_texts = [row.text for row in validation_rows]
    validation_labels = [row.label.value for row in validation_rows]

    labels = [label.value for label in IssueLabel]

    best_pipeline: Pipeline | None = None
    best_score = float("-inf")
    best_c = float("inf")

    validation_scores: list[dict[str, float]] = []
    training_ms = 0.0
    validation_ms = 0.0

    for C in c_values:
        candidate = build_pipeline(C=C, random_state=random_state)

        started = perf_counter()
        candidate.fit(train_texts, train_labels)
        training_ms += (perf_counter() - started) * 1000

        started = perf_counter()
        predicted = candidate.predict(validation_texts)
        score = float(
            f1_score(
                validation_labels,
                predicted,
                labels=labels,
                average="macro",
                zero_division=0,
            )
        )
        validation_ms += (perf_counter() - started) * 1_000

        validation_scores.append({"C": float(C), "macro_f1": score})

        if score > best_score or (score == best_score and C < best_c):
            best_pipeline = candidate
            best_score = score
            best_c = float(C)

    if best_pipeline is None:
        raise ValueError("At least one candidate is required")

    return FitResult(
        pipeline=best_pipeline,
        selected_c=best_c,
        validation_scores=validation_scores,
        training_ms=training_ms,
        validation_ms=validation_ms,
    )


class EvaluationReport(TypedDict):
    accuracy: float
    macro_f1: float
    labels: list[str]  # IssueLabel declaration order
    confusion_matrix: list[list[int]]  # true rows / predicted columns
    per_class: dict[str, dict]  # precision, recall, f1-score, support
    predictions: list[dict]  # message_id, expected, predicted
    inference_total_ms: float  # measured predict call only
    inference_mean_ms: float  # total / rows
    api_cost_usd: float


def evaluate(pipeline: Pipeline, rows: list[SupportMessage]) -> EvaluationReport:
    if not rows:
        raise ValueError("rows cannot be empty")

    texts = [row.text for row in rows]
    expected_labels = [row.label.value for row in rows]
    labels = [label.value for label in IssueLabel]

    started = perf_counter()
    predicted_labels = pipeline.predict(texts)
    inference_total_ms = (perf_counter() - started) * 1000

    report = classification_report(
        expected_labels,
        predicted_labels,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )
    if not isinstance(report, dict):
        raise TypeError("Expected a dictionary classification report")

    score = float(
        f1_score(
            expected_labels,
            predicted_labels,
            labels=labels,
            average="macro",
            zero_division=0,
        )
    )

    return {
        "accuracy": float(accuracy_score(expected_labels, predicted_labels)),
        "macro_f1": score,
        "labels": labels,
        "confusion_matrix": confusion_matrix(
            expected_labels, predicted_labels, labels=labels
        ).tolist(),
        "per_class": {label: report[label] for label in labels},
        "predictions": [
            {
                "message_id": row.message_id,
                "expected": row.label.value,
                "predicted": prediction,
            }
            for row, prediction in zip(rows, predicted_labels, strict=True)
        ],
        "inference_total_ms": inference_total_ms,
        "inference_mean_ms": inference_total_ms / len(rows),
        "api_cost_usd": 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train and evaluate the classical payment-issue classifier."
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    output = args.output
    if output.exists():
        parser.error("Output already exists; choose a new report path")

    # Resolve input path
    root = Path(__file__).resolve().parents[1]
    dataset_path = root / "data/payment_issues.csv"
    policy_dir = root / "data/week3"

    def file_hash(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    # Load and validate the frozen data set
    manifest, templates = load_inputs()

    with dataset_path.open(encoding="utf-8", newline="") as handle:
        rows = [SupportMessage.model_validate(row) for row in csv.DictReader(handle)]

    assignments = json.loads(
        (policy_dir / "row_splits.json").read_text(encoding="utf-8")
    )
    subset = json.loads(
        (policy_dir / "comparison_subset.json").read_text(encoding="utf-8")
    )

    dataset_hash = file_hash(dataset_path)
    for artifact in (assignments, subset):
        if artifact["dataset_sha256"] != dataset_hash:
            raise ValueError("Dataset hash does not match frozen artifacts")

    partitions = split_rows(rows, manifest=manifest)
    actual_assignments = {
        row.message_id: split.value
        for split, partition in partitions.items()
        for row in partition
    }
    if actual_assignments != assignments["message_to_split"]:
        raise ValueError("Row assignments do not match frozen splits")

    comparison_ids = subset["message_ids"]

    audit(rows=rows, manifest=manifest, templates=templates, subset=comparison_ids)

    test_by_id = {row.message_id: row for row in partitions[Split.TEST]}
    comparison_rows = [test_by_id[message_id] for message_id in comparison_ids]

    c_values = (0.1, 1.0, 10.0)
    random_state = 42

    fitted = fit_baseline(
        train_rows=partitions[Split.TRAIN],
        validation_rows=partitions[Split.VALIDATION],
        c_values=c_values,
        random_state=random_state,
    )

    report = {
        "version": 1,
        "provenance": {
            "dataset_sha256": dataset_hash,
            "split_manifest_sha256": file_hash(policy_dir / "split_manifest.json"),
            "row_splits_sha256": file_hash(policy_dir / "row_splits.json"),
            "comparison_subset_sha256": file_hash(
                policy_dir / "comparison_subset.json"
            ),
            "classifier_source_sha256": file_hash(Path(__file__)),
            "dependency_versions": {
                package: version(package)
                for package in ("scikit-learn", "numpy", "scipy")
            },
        },
        "configuration": {
            "random_state": random_state,
            "c_values": list(c_values),
            "vectorizer": {
                "lowercase": True,
                "ngram_range": [1, 2],
                "min_df": 1,
            },
            "max_iter": 1000,
        },
        "selection": {
            "selected_c": fitted.selected_c,
            "validation_scores": fitted.validation_scores,
            "training_ms": fitted.training_ms,
            "validation_ms": fitted.validation_ms,
        },
        "full_test": evaluate(fitted.pipeline, partitions[Split.TEST]),
        "comparison_subset": evaluate(fitted.pipeline, comparison_rows),
    }

    content = json.dumps(report, indent=2, allow_nan=False) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        handle.write(content)

    print(f"Selected C: {fitted.selected_c}")
    print(f"Test accuracy: {report['full_test']['accuracy']:.3f}")
    print(f"Test macro-F1: {report['full_test']['macro_f1']:.3f}")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
