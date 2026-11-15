"""Offline acceptance for the Week 3 collector; no SDK calls or credentials."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

from evals.collect_classification import collect, main
from experiments.classification_contract import IssueLabel, SupportMessage
from experiments.llm_classifier import (
    Classification,
    ClassificationError,
    ClassificationResult,
    TokenUsage,
)


def success(label=IssueLabel.REFUND, usage=True):
    return ClassificationResult(
        classification=Classification(label=label),
        error=None,
        usage=TokenUsage(input_tokens=100, output_tokens=10) if usage else None,
    )


def cases():
    return [
        SupportMessage(
            message_id=f"row-{i}",
            family_id="fixture",
            label=IssueLabel.REFUND,
            text=f"Refund enquiry {i}",
        )
        for i in range(3)
    ]


class CollectClassificationTest(unittest.TestCase):
    def run_collect(self, model, messages=None, **overrides):
        emitted = []
        kwargs = dict(
            classifier=model,
            budget_usd=Decimal("0.03"),
            reserve_usd=Decimal("0.01"),
            input_usd_per_million=Decimal("1"),
            output_usd_per_million=Decimal("2"),
            emit=emitted.append,
        )
        kwargs.update(overrides)
        summary = collect(messages=cases() if messages is None else messages, **kwargs)
        return summary, emitted

    def test_one_call_per_text_and_complete_json_serializable_evidence(self):
        model = Mock()
        model.classify.return_value = success()
        summary, emitted = self.run_collect(model)
        self.assertEqual(
            [call.args[0] for call in model.classify.call_args_list],
            [row.text for row in cases()],
        )
        self.assertEqual(summary["attempted"], 3)
        self.assertEqual(summary["correct"], 3)
        self.assertEqual(summary["accuracy"], 1.0)
        self.assertEqual(Decimal(summary["reserved_usd"]), Decimal("0.03"))
        self.assertEqual(Decimal(summary["estimated_cost_usd"]), Decimal("0.00036"))
        self.assertEqual(
            [r["message_id"] for r in emitted], [r.message_id for r in cases()]
        )
        for row in emitted:
            self.assertEqual(row["predicted"], "refund")
            self.assertIsNone(row["error"])
            self.assertIsNone(row["skip_reason"])
            self.assertEqual(row["usage"], {"input_tokens": 100, "output_tokens": 10})
            self.assertGreaterEqual(row["latency_ms"], 0)
        json.dumps({"summary": summary, "rows": emitted}, allow_nan=False)

    def test_budget_reservations_are_not_reclaimed(self):
        model = Mock()
        model.classify.return_value = success()
        summary, rows = self.run_collect(model, budget_usd=Decimal("0.015"))
        self.assertEqual(model.classify.call_count, 1)
        self.assertEqual(summary["attempted"], 1)
        self.assertEqual(summary["skipped"], 2)
        self.assertAlmostEqual(summary["accuracy"], 1 / 3)
        self.assertEqual(rows[1]["skip_reason"], "budget")
        self.assertIsNone(rows[1]["latency_ms"])

    def test_refusal_is_counted_as_failure_and_usage_is_charged(self):
        refusal = ClassificationResult(
            classification=None,
            error=ClassificationError.REFUSAL,
            usage=TokenUsage(input_tokens=100, output_tokens=10),
        )
        model = Mock()
        model.classify.side_effect = [success(), refusal, success(IssueLabel.UNKNOWN)]
        summary, rows = self.run_collect(model)
        self.assertEqual(summary["correct"], 1)
        self.assertEqual(summary["schema_valid"], 2)
        self.assertAlmostEqual(summary["accuracy"], 1 / 3)
        self.assertEqual(rows[1]["error"], "refusal")
        self.assertIsNone(rows[1]["predicted"])
        self.assertEqual(Decimal(summary["estimated_cost_usd"]), Decimal("0.00036"))
        self.assertEqual(rows[2]["predicted"], "unknown")

    def test_missing_usage_preserves_prediction_then_stops_further_calls(self):
        model = Mock()
        model.classify.return_value = success(usage=False)
        summary, rows = self.run_collect(model)
        self.assertEqual(model.classify.call_count, 1)
        self.assertEqual(rows[0]["predicted"], "refund")
        self.assertIsNone(rows[0]["estimated_cost_usd"])
        self.assertIsNone(summary["estimated_cost_usd"])
        self.assertEqual(rows[1]["skip_reason"], "missing_usage")
        self.assertEqual(summary["stop_reason"], "missing_usage")

    def test_api_failure_has_no_retry_and_stops_further_calls(self):
        model = Mock()
        model.classify.return_value = ClassificationResult(
            classification=None, error=ClassificationError.API_FAILURE, usage=None
        )
        summary, rows = self.run_collect(model)
        self.assertEqual(model.classify.call_count, 1)
        self.assertEqual(rows[0]["error"], "api_failure")
        self.assertIsNone(rows[0]["estimated_cost_usd"])
        self.assertEqual(rows[1]["skip_reason"], "api_failure")
        self.assertIsNone(summary["estimated_cost_usd"])

    def test_actual_cost_above_reservation_preserves_result_then_stops(self):
        model = Mock()
        model.classify.return_value = success()
        summary, rows = self.run_collect(model, reserve_usd=Decimal("0.00001"))
        self.assertEqual(model.classify.call_count, 1)
        self.assertEqual(rows[0]["predicted"], "refund")
        self.assertEqual(rows[1]["skip_reason"], "reserve_exceeded")

    def test_invalid_configuration_and_duplicate_ids_fail_before_calls(self):
        for field in (
            "budget_usd",
            "reserve_usd",
            "input_usd_per_million",
            "output_usd_per_million",
        ):
            for value in (Decimal("-1"), Decimal("NaN"), Decimal("Infinity")):
                model = Mock()
                with (
                    self.subTest(field=field, value=value),
                    self.assertRaises(ValueError),
                ):
                    self.run_collect(model, **{field: value})
                model.classify.assert_not_called()
        for field in ("budget_usd", "reserve_usd"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_collect(Mock(), **{field: Decimal(0)})
        with self.assertRaises(ValueError):
            self.run_collect(Mock(), messages=[])
        duplicate = cases()[:1] * 2
        model = Mock()
        with self.assertRaises(ValueError):
            self.run_collect(model, messages=duplicate)
        model.classify.assert_not_called()

    def test_cli_dry_run_works_without_key_client_or_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            with (
                patch.dict("os.environ", {}, clear=True),
                patch("evals.collect_classification.create_openai_client") as client,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(main(["--output", str(output)]), 0)
                client.assert_not_called()
            self.assertFalse(output.exists())

    def test_cli_live_without_spend_acknowledgment_never_constructs_client(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("evals.collect_classification.create_openai_client") as client:
                with self.assertRaises(SystemExit) as caught:
                    main(["--live", "--output", str(Path(directory) / "report.json")])
                self.assertEqual(caught.exception.code, 2)
                client.assert_not_called()
