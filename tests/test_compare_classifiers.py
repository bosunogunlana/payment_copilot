"""Offline comparison guards and independently checkable metric examples."""

import unittest
from copy import deepcopy

from evals.compare_classifiers import LABELS, NO_PREDICTION, align_predictions, metrics


class CompareClassifiersTest(unittest.TestCase):
    def setUp(self):
        self.ids = ["a", "b"]
        self.expected = {"a": "refund", "b": "duplicate_payment"}
        self.classical = [
            {"message_id": key, "expected": value, "predicted": "refund"}
            for key, value in self.expected.items()
        ]
        self.llm = [
            dict(row, predicted=row["expected"], error=None, skip_reason=None)
            for row in reversed(self.classical)
        ]

    def align(self, classical=None, llm=None):
        return align_predictions(
            self.classical if classical is None else classical,
            self.llm if llm is None else llm,
            message_ids=self.ids,
            expected_by_id=self.expected,
        )

    def test_alignment_uses_frozen_id_order_not_file_position(self):
        paired = self.align()
        self.assertEqual([row["message_id"] for row in paired], self.ids)
        self.assertEqual(paired[1]["llm"], "duplicate_payment")

    def test_duplicate_missing_extra_and_wrong_expected_labels_rejected(self):
        bad_expected = deepcopy(self.llm)
        bad_expected[0]["expected"] = "unknown"
        for invalid in (
            self.llm[:1],
            self.llm + self.llm[:1],
            bad_expected,
            self.llm
            + [{"message_id": "extra", "expected": "refund", "predicted": "refund"}],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.align(llm=invalid)

    def test_invalid_prediction_and_conflicting_success_failure_rejected(self):
        for change in (
            {"predicted": "successful_payment"},
            {"error": "refusal"},
            {"predicted": None},
        ):
            rows = deepcopy(self.llm)
            rows[0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.align(llm=rows)

    def test_precision_recall_f1_and_confusion_orientation(self):
        result = metrics(self.align(), model="classical")
        refund = result["per_class"]["refund"]
        self.assertEqual(refund["precision"], 0.5)
        self.assertEqual(refund["recall"], 1.0)
        self.assertAlmostEqual(refund["f1"], 2 / 3)
        self.assertEqual(refund["false_positives"], 1)
        self.assertEqual(result["accuracy"], 0.5)
        self.assertAlmostEqual(result["macro_f1"], (2 / 3) / 7)
        self.assertEqual(
            result["confusion_matrix"][LABELS.index("duplicate_payment")][
                LABELS.index("refund")
            ],
            1,
        )

    def test_failed_prediction_is_false_negative_not_unknown_or_dropped(self):
        rows = deepcopy(self.llm)
        rows[0].update(predicted=None, error="refusal")
        result = metrics(self.align(llm=rows), model="llm")
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["no_prediction"], 1)
        self.assertEqual(result["column_labels"][-1], NO_PREDICTION)
        self.assertEqual(sum(map(sum, result["confusion_matrix"])), 2)
        self.assertEqual(result["per_class"]["duplicate_payment"]["false_negatives"], 1)
        self.assertEqual(result["per_class"]["unknown"]["false_positives"], 0)

    def test_empty_metrics_rejected(self):
        with self.assertRaises(ValueError):
            metrics([], model="llm")
