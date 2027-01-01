r"""Collect predictions for the frozen support-classification comparison set.

Run from the payment_copilot project root.

Dry-run (no API key, requests or output files):
    .venv/bin/python -m evals.collect_classification \
        --output evals/reports/week3-llm-01.json

The rates are USD per million tokens for the selected model.

    .venv/bin/python -m evals.collect_classification \
        --live \
        --acknowledge-spend \
        --output evals/reports/week3-llm-01.json \
        --max-output-tokens 512 \
        --budget-usd 5 \
        --reserve-usd 0.01 \
        --input-usd-per-million 0.001 \
        --output-usd-per-million 0.01

Choose a new output path for each run. To permit all 70 requests, the budget
must cover at least 70 times the per-request reservation. Reservations are
local accounting, not a provider billing cap; missing usage or an exceeded
reservation stops subsequent requests. Supplied rates are saved in metadata.
"""

import argparse
import csv
import decimal
import hashlib
import json
import os
from collections.abc import Callable
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from app.clients.base import Models, create_openai_client
from app.clients.openai_transport import OpenAITransport
from evals.generate_payment_issues import audit, load_inputs
from experiments.classification_contract import Split, SupportMessage, split_rows
from experiments.llm_classifier import (
    Classification,
    ClassificationError,
    LLMClassifier,
)

ROOT = Path(__file__).resolve().parent


def collect(
    messages: list[SupportMessage],
    *,
    classifier: LLMClassifier,
    budget_usd: Decimal,
    reserve_usd: Decimal,
    input_usd_per_million: Decimal,
    output_usd_per_million: Decimal,
    emit: Callable[[dict], None],
) -> dict:
    if not messages:
        raise ValueError("messages must be present")

    message_ids = [message.message_id for message in messages]
    if len(set(message_ids)) < len(messages):
        raise ValueError("duplicate support message not allowed")

    for amount in (budget_usd, reserve_usd):
        if not amount.is_finite() or amount <= 0:
            raise ValueError("Budget and reservation must be finite and positive")

    for rate in (input_usd_per_million, output_usd_per_million):
        if not rate.is_finite() or rate < 0:
            raise ValueError("Input and Output rate must be finite and non negative")

    reserved = Decimal(0)
    known_cost = Decimal(0)
    usage_complete = True

    attempted = 0
    schema_valid = 0
    correct = 0
    input_tokens = 0
    output_tokens = 0
    latency_total_ms = 0.0

    stop_reason: str | None = None

    for message in messages:
        record = {
            "message_id": message.message_id,
            "expected": message.label.value,
            "predicted": None,
            "error": None,
            "usage": None,
            "latency_ms": None,
            "skip_reason": None,
            "estimated_cost_usd": None,
        }

        if stop_reason is None and reserved + reserve_usd > budget_usd:
            stop_reason = "budget"

        if stop_reason is not None:
            record["skip_reason"] = stop_reason
            emit(record)
            continue

        reserved += reserve_usd
        attempted += 1
        started = perf_counter()
        result = classifier.classify(message.text)
        latency_ms = (perf_counter() - started) * 1_000

        latency_total_ms += latency_ms
        record["latency_ms"] = latency_ms

        if result.classification is not None:
            schema_valid += 1
            record["predicted"] = result.classification.label.value
            if message.label == result.classification.label:
                correct += 1
        elif result.error is not None:
            record["error"] = result.error.value

        request_cost = Decimal(0)
        if result.usage is not None:
            input_tokens += result.usage.input_tokens
            output_tokens += result.usage.output_tokens
            request_cost = (
                result.usage.input_tokens * input_usd_per_million
                + result.usage.output_tokens * output_usd_per_million
            ) / Decimal(1_000_000)

            record["usage"] = result.usage.model_dump()

            known_cost += request_cost
            record["estimated_cost_usd"] = str(request_cost)

        if result.usage is None:
            usage_complete = False

        if result.error == ClassificationError.API_FAILURE:
            stop_reason = "api_failure"
        elif not usage_complete:
            stop_reason = "missing_usage"
        elif request_cost > reserve_usd:
            stop_reason = "reserve_exceeded"

        emit(record)

    return {
        "total": len(messages),
        "attempted": attempted,
        "schema_valid": schema_valid,
        "correct": correct,
        "skipped": len(messages) - attempted,
        "accuracy": correct / len(messages),
        "reserved_usd": str(reserved),
        "known_cost_usd": str(known_cost),
        "estimated_cost_usd": str(known_cost) if usage_complete else None,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_total_ms": latency_total_ms,
        "latency_mean_ms": latency_total_ms / attempted if attempted else None,
        "stop_reason": stop_reason,
    }


def main(argv: list[str] | None = None) -> int:
    def money(value: str) -> Decimal:
        try:
            return Decimal(value)
        except decimal.InvalidOperation as exc:
            raise argparse.ArgumentTypeError("Expected decimal amount") from exc

    parser = argparse.ArgumentParser(
        description="Run Payment Issues clasifier using LLM Classifier"
    )
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--acknowledge-spend",
        action="store_true",
        help="Confirm you reviewed model pricing and set a personal smoke-run allowance.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENAI_MODEL") or Models.DEFAULT,
        help="Override OPENAI_MODEL or the transport's default model.",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports/week3-llm-classification.json"
    )
    parser.add_argument("--max-output-tokens", default=512, type=int)
    parser.add_argument("--budget-usd", type=money)
    parser.add_argument("--reserve-usd", type=money)
    parser.add_argument("--input-usd-per-million", type=money)
    parser.add_argument("--output-usd-per-million", type=money)

    args = parser.parse_args(argv)

    if not args.model.strip():
        parser.error("--model is required")
    if args.max_output_tokens <= 0:
        parser.error("--max-output-tokens must be positive")

    amounts = {
        "budget_usd": args.budget_usd,
        "reserve_usd": args.reserve_usd,
        "input_usd_per_million": args.input_usd_per_million,
        "output_usd_per_million": args.output_usd_per_million,
    }

    for name, amount in amounts.items():
        if amount is None:
            continue
        positive = name in ("budget_usd", "reserve_usd")
        if not amount.is_finite() or amount < 0 or (positive and amount == 0):
            parser.error(f"Invalid {name}")

    if args.live:
        if not args.acknowledge_spend:
            parser.error("--live requires --acknowledge-spend")
        if any(amount is None for amount in amounts.values()):
            parser.error("--live requires budget, reservation and both token rates")

    output = args.output
    rows_output = output.with_suffix(".rows.jsonl")
    if output.exists() or rows_output.exists():
        parser.error("Report or prediction file already exist")

    root = Path(__file__).resolve().parents[1]
    dataset_path = root / "data/payment_issues.csv"
    policy_dir = root / "data/week3"

    def file_hash(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    manifest, templates = load_inputs()
    with dataset_path.open(encoding="utf-8", newline="") as handle:
        messages = [
            SupportMessage.model_validate(row) for row in csv.DictReader(handle)
        ]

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

    partitions = split_rows(messages, manifest=manifest)
    actual_assignments = {
        message.message_id: split.value
        for split, partition in partitions.items()
        for message in partition
    }
    if actual_assignments != assignments["message_to_split"]:
        raise ValueError("Row assignments do not match frozen splits")

    comparison_ids = subset["message_ids"]
    audit(messages, manifest, templates, comparison_ids)

    test_by_id = {message.message_id: message for message in partitions[Split.TEST]}
    selected = [test_by_id[message_id] for message_id in comparison_ids]

    prompt = LLMClassifier.SYSTEM_INSTRUCTION
    schema = Classification.model_json_schema()
    schema_json = json.dumps(schema, sort_keys=True)

    metadata = {
        "model": str(args.model),
        "max_output_tokens": args.max_output_tokens,
        "timeout_s": 20,
        "max_retries": 0,
        "max_payload_bytes": 16000,
        "prompt": prompt,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "schema": schema,
        "schema_sha256": hashlib.sha256(schema_json.encode("utf-8")).hexdigest(),
        "dataset_sha256": dataset_hash,
        "artifact_hashes": {
            name: file_hash(policy_dir / name)
            for name in (
                "label_policy.json",
                "template_families.json",
                "split_manifest.json",
                "row_splits.json",
                "comparison_subset.json",
            )
        },
        "source_hashes": {
            name: file_hash(root / name)
            for name in (
                "evals/collect_classification.py",
                "experiments/llm_classifier.py",
                "app/clients/openai_transport.py",
                "app/clients/base.py",
            )
        },
        "dependency_versions": {
            package: version(package) for package in ("openai", "pydantic")
        },
        "message_ids": comparison_ids,
        "money": {
            name: str(amount) if amount is not None else None
            for name, amount in amounts.items()
        },
    }

    if not args.live:
        print(json.dumps({
            "mode": "dry-run",
            "requests": 0,
            "planned_requests": len(selected),
            "output": str(output),
            "metadata": metadata,
        }, indent=2))
        return 0

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key or not api_key.strip():
        parser.error("--live requires LLM provider API key")

    output.parent.mkdir(parents=True, exist_ok=True)

    with (
        output.open("x+", encoding="utf-8") as report_file,
        rows_output.open("x", encoding="utf-8") as predictions_file,
    ):
        report = {
            "version": 1,
            "status": "running",
            "metadata": metadata
        }

        json.dump(report, report_file, indent=2, allow_nan=False)
        report_file.flush()

        completed = 0

        def emit(record: dict) -> None:
            nonlocal completed
            predictions_file.write(
                json.dumps(record, allow_nan=False) + "\n"
            )
            predictions_file.flush()
            completed += 1
            outcome = (
                record["skip_reason"]
                or record["error"]
                or record["predicted"]
            )
            print(
                f"[{completed}/{len(selected)}] "
                f"{record['message_id']}: {outcome}",
                flush=True,
            )

        with create_openai_client(api_key=api_key) as client:
            transport = OpenAITransport(
                client=client,
                model=args.model,
                max_output_tokens=args.max_output_tokens,
            )

            classifier = LLMClassifier(
                transport=transport,
                max_payload_bytes=16000
            )

            summary = collect(
                messages=selected,
                classifier=classifier,
                budget_usd=args.budget_usd,
                reserve_usd=args.reserve_usd,
                input_usd_per_million=args.input_usd_per_million,
                output_usd_per_million=args.output_usd_per_million,
                emit=emit,
            )

        report.update(status="finished", summary=summary)
        content = json.dumps(report, indent=2, allow_nan=False) + "\n"
        report_file.seek(0)
        report_file.write(content)
        report_file.truncate()
        report_file.flush()

    print(json.dumps(summary, indent=2))
    return 0 if summary["skipped"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
