"""Mocked provider integration; preserve the existing diagnosis transport API."""

from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from app.clients.openai_transport import OpenAITransport
from experiments.classification_contract import IssueLabel
from experiments.llm_classifier import Classification, ClassificationError, LLMClassifier


class ClassificationTransportTest(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.responses.create.return_value = SimpleNamespace(
            status="completed",
            output=[SimpleNamespace(type="message", content=[
                SimpleNamespace(type="output_text", text='{"label":"refund"}')
            ])],
            usage=SimpleNamespace(input_tokens=20, output_tokens=5),
        )

    def transport(self):
        return OpenAITransport(client=self.client, model="test-model", max_output_tokens=128)

    def test_label_schema_is_accepted_without_mutation_or_diagnosis_fields(self):
        schema = Classification.model_json_schema()
        original = deepcopy(schema)
        output = self.transport()({
            "system_instruction": "Classify reported intent.",
            "input_json": '{"text":"Please refund my purchase"}',
            "output_schema": schema,
        })
        self.assertEqual(schema, original)
        request = self.client.responses.create.call_args.kwargs
        fmt = request["text"]["format"]
        self.assertIs(fmt["strict"], True)
        self.assertIs(fmt["schema"]["additionalProperties"], False)
        self.assertEqual(fmt["schema"]["required"], ["label"])
        self.assertNotIn("likely_cause", fmt["schema"]["properties"])
        self.assertIs(request["store"], False)
        self.assertEqual(json.loads(output["output_json"]), {"label": "refund"})
        self.assertEqual(output["usage"], {"input_tokens": 20, "output_tokens": 5})

    def test_transport_composes_with_classifier(self):
        result = LLMClassifier(transport=self.transport()).classify("Please refund my purchase")
        self.assertEqual(result.classification.label, IssueLabel.REFUND)
        self.assertEqual(result.usage.input_tokens, 20)
        self.client.responses.create.assert_called_once()

    def test_refusal_and_incomplete_discard_text_but_keep_usage(self):
        for refusal in (True, False):
            with self.subTest(refusal=refusal):
                response = self.client.responses.create.return_value
                response.status = "completed" if refusal else "incomplete"
                response.output[0].content = [
                    SimpleNamespace(type="output_text", text='{"label":"refund"}')
                ]
                if refusal:
                    response.output[0].content.append(SimpleNamespace(type="refusal", refusal="Declined"))
                result = LLMClassifier(transport=self.transport()).classify("Refund enquiry")
                self.assertIsNone(result.classification)
                self.assertEqual(result.error, ClassificationError.REFUSAL if refusal else ClassificationError.INCOMPLETE)
                self.assertEqual(result.usage.output_tokens, 5)

    def test_nonpositive_bool_and_noninteger_output_limits_are_rejected(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                OpenAITransport(client=self.client, max_output_tokens=value)
