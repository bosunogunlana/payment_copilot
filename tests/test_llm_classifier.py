"""Week 3 Phase 4 offline contract; learner owns the classifier implementation."""

import json
import unittest
from unittest.mock import Mock

from pydantic import ValidationError

from experiments.classification_contract import IssueLabel, SupportMessage
from experiments.llm_classifier import (
    Classification,
    ClassificationError,
    ClassificationResult,
    LLMClassifier,
)


def envelope(output=None, **overrides):
    result = {
        "status": "completed",
        "refusal": None,
        "output_json": json.dumps(output or {"label": "refund"}),
        "usage": {"input_tokens": 20, "output_tokens": 5},
    }
    result.update(overrides)
    return result


class LLMClassifierTest(unittest.TestCase):
    def setUp(self):
        self.row = SupportMessage(
            message_id="metadata-must-stay-out",
            family_id="private-family",
            label=IssueLabel.REFUND,
            text="Please return the money for my purchase.",
        )

    def classify(self, response):
        transport = Mock(return_value=response)
        result = LLMClassifier(transport=transport).classify(self.row.text)
        transport.assert_called_once()
        return result

    def test_request_contains_text_only_and_seven_label_schema(self):
        transport = Mock(return_value=envelope())
        result = LLMClassifier(transport=transport).classify(self.row.text)
        self.assertEqual(result.classification.label, IssueLabel.REFUND)
        self.assertIsNone(result.error)
        request = transport.call_args.args[0]
        self.assertEqual(json.loads(request["input_json"]), {"text": self.row.text})
        self.assertEqual(request["output_schema"], Classification.model_json_schema())
        self.assertTrue(request["system_instruction"].strip())
        serialized = json.dumps(request)
        self.assertNotIn(self.row.message_id, serialized)
        self.assertNotIn(self.row.family_id, serialized)
        for label in IssueLabel:
            self.assertIn(label.value, serialized)

    def test_every_label_including_unknown_is_a_success(self):
        for label in IssueLabel:
            with self.subTest(label=label):
                result = self.classify(envelope({"label": label.value}))
                self.assertEqual(result.classification.label, label)
                self.assertIsNone(result.error)

    def test_schema_rejects_extra_fields_and_invalid_labels(self):
        for value in (
            {},
            {"label": "successful_payment"},
            {"label": None},
            {"label": "refund", "confidence": 1},
        ):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Classification.model_validate(value)

    def test_refusal_and_incomplete_discard_valid_looking_text(self):
        for response, error in (
            (envelope(refusal="Cannot comply"), ClassificationError.REFUSAL),
            (envelope(status="incomplete"), ClassificationError.INCOMPLETE),
        ):
            with self.subTest(error=error):
                result = self.classify(response)
                self.assertIsNone(result.classification)
                self.assertEqual(result.error, error)
                self.assertEqual(result.usage.input_tokens, 20)

    def test_malformed_envelopes_and_outputs_fail_without_fabricating_unknown(self):
        for response in (
            None,
            [],
            {},
            envelope(status="failed"),
            envelope(output_json=None),
            envelope(output_json=""),
            envelope(output_json="not json"),
            envelope(output_json=b'{"label":"refund"}'),
            envelope(output_json=bytearray(b'{"label":"refund"}')),
            envelope(output_json='{"label":"not-a-label"}'),
            envelope(output_json='{"label":"refund","extra":1}'),
        ):
            with self.subTest(response=response):
                result = self.classify(response)
                self.assertIsNone(result.classification)
                self.assertEqual(result.error, ClassificationError.MALFORMED_OUTPUT)

    def test_transport_failures_are_explicit_but_programming_errors_propagate(self):
        for exception in (TimeoutError, ConnectionError):
            transport = Mock(side_effect=exception("unavailable"))
            result = LLMClassifier(transport=transport).classify(self.row.text)
            self.assertEqual(result.error, ClassificationError.API_FAILURE)
            self.assertIsNone(result.classification)
            self.assertIsNone(result.usage)
        with self.assertRaises(RuntimeError):
            LLMClassifier(transport=Mock(side_effect=RuntimeError("bug"))).classify(
                self.row.text
            )

    def test_usage_is_optional_and_never_fabricated_as_zero(self):
        for usage in (
            None,
            {"input_tokens": -1, "output_tokens": 5},
            {"input_tokens": True, "output_tokens": 5},
            {"input_tokens": 20},
            "bad",
        ):
            with self.subTest(usage=usage):
                result = self.classify(envelope(usage=usage))
                self.assertIsNone(result.usage)
                self.assertEqual(result.classification.label, IssueLabel.REFUND)
        result = self.classify(envelope())
        self.assertEqual(result.usage.input_tokens, 20)
        self.assertEqual(result.usage.output_tokens, 5)

    def test_result_requires_exactly_one_classification_or_error(self):
        for classification, error in (
            (None, None),
            (Classification(label=IssueLabel.REFUND), ClassificationError.REFUSAL),
        ):
            with self.subTest(error=error), self.assertRaises(ValidationError):
                ClassificationResult(
                    classification=classification, error=error, usage=None
                )

    def test_empty_or_oversized_input_makes_no_transport_call(self):
        transport = Mock()
        classifier = LLMClassifier(transport=transport, max_payload_bytes=20)
        for text in ("", "   ", "x" * 30, "é" * 11):
            with self.subTest(text=text):
                result = classifier.classify(text)
                self.assertEqual(result.error, ClassificationError.INVALID_INPUT)
                self.assertIsNone(result.classification)
        transport.assert_not_called()

    def test_payload_limit_configuration_is_positive_integer(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                LLMClassifier(transport=Mock(), max_payload_bytes=value)
