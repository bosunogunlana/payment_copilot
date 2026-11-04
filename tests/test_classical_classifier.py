"""Phase 3 acceptance; learner implements experiments.classical_classifier."""

import json
import math
import unittest
from copy import deepcopy
from unittest.mock import patch

from experiments.classification_contract import IssueLabel, SupportMessage
from experiments.classical_classifier import build_pipeline, evaluate, fit_baseline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

WORDS = {
    "provider_timeout": "provider deadline expired waiting confirmation",
    "insufficient_funds": "balance money insufficient available funds",
    "authorization_failure": "credentials permission authorization denied",
    "duplicate_payment": "double duplicate charge repeated purchase",
    "network_error": "network DNS socket connection refused",
    "refund": "refund money return reimbursement progress",
    "unknown": "unclear vague unexplained missing details",
}


def examples(prefix, *, sentinel):
    return [SupportMessage(message_id=f"{prefix}-metadatashouldnotappear-{index}",
                           family_id=f"{prefix}-familymetadata", label=label,
                           text=f"{WORDS[label.value]} {sentinel}")
            for index, label in enumerate(IssueLabel)]


class ClassicalClassifierTest(unittest.TestCase):
    def setUp(self):
        self.train = examples("train", sentinel="trainonlysentinel")
        self.validation = examples("validation", sentinel="validationonlysentinel")
        self.test = examples("test", sentinel="testonlysentinel")

    def fit(self):
        return fit_baseline(self.train, self.validation, c_values=(10.0, 0.1, 1.0))

    def test_builds_sparse_text_pipeline(self):
        pipeline = build_pipeline(C=0.1)
        self.assertIsInstance(pipeline, Pipeline)
        self.assertIsInstance(pipeline.named_steps["tfidf"], TfidfVectorizer)
        self.assertIsInstance(pipeline.named_steps["classifier"], LogisticRegression)
        self.assertEqual(pipeline.named_steps["classifier"].C, 0.1)
        for value in (0, -1, True, float("nan"), float("inf")):
            with self.subTest(C=value), self.assertRaises(ValueError):
                build_pipeline(C=value)

    def test_fit_learns_vocabulary_only_from_training_text(self):
        fitted = self.fit()
        vocabulary = fitted.pipeline.named_steps["tfidf"].vocabulary_
        self.assertIn("trainonlysentinel", vocabulary)
        self.assertNotIn("validationonlysentinel", vocabulary)
        self.assertNotIn("testonlysentinel", vocabulary)
        self.assertFalse(any("metadatashouldnotappear" in word or "familymetadata" in word
                             for word in vocabulary))
        self.assertEqual(set(fitted.pipeline.named_steps["classifier"].classes_),
                         {label.value for label in IssueLabel})

    def test_selection_uses_validation_macro_f1_with_stable_tie_break(self):
        fitted = self.fit()
        self.assertEqual(len(fitted.validation_scores), 3)
        best = min(fitted.validation_scores, key=lambda score: (-score["macro_f1"], score["C"]))
        self.assertEqual(fitted.selected_c, best["C"])
        self.assertEqual(fitted.pipeline.named_steps["classifier"].C, fitted.selected_c)
        for milliseconds in (fitted.training_ms, fitted.validation_ms):
            self.assertTrue(math.isfinite(milliseconds))
            self.assertGreaterEqual(milliseconds, 0)

    def test_evaluate_predicts_without_refitting_or_changing_vocabulary(self):
        fitted = self.fit()
        vectorizer = fitted.pipeline.named_steps["tfidf"]
        vocabulary = deepcopy(vectorizer.vocabulary_)
        idf = vectorizer.idf_.copy()
        with patch.object(fitted.pipeline, "fit", side_effect=AssertionError("Evaluation must not fit")), \
             patch.object(vectorizer, "fit_transform", side_effect=AssertionError("Evaluation must only transform")):
            result = evaluate(fitted.pipeline, self.test)
        self.assertEqual(vectorizer.vocabulary_, vocabulary)
        self.assertTrue((vectorizer.idf_ == idf).all())
        self.assertNotIn("testonlysentinel", vectorizer.vocabulary_)
        self.assertEqual([row["message_id"] for row in result["predictions"]],
                         [row.message_id for row in self.test])

    def test_metrics_keep_all_labels_and_match_saved_predictions(self):
        result = evaluate(self.fit().pipeline, self.test[:2])
        labels = [label.value for label in IssueLabel]
        self.assertEqual(result["labels"], labels)
        self.assertEqual(len(result["confusion_matrix"]), 7)
        self.assertTrue(all(len(row) == 7 for row in result["confusion_matrix"]))
        self.assertEqual(sum(map(sum, result["confusion_matrix"])), 2)
        self.assertEqual(set(result["per_class"]), set(labels))
        predictions = result["predictions"]
        self.assertEqual(result["accuracy"], sum(r["expected"] == r["predicted"] for r in predictions) / 2)
        self.assertGreaterEqual(result["macro_f1"], 0)
        self.assertLessEqual(result["macro_f1"], 1)
        self.assertEqual(result["api_cost_usd"], 0.0)
        self.assertGreaterEqual(result["inference_total_ms"], 0)
        self.assertAlmostEqual(result["inference_mean_ms"], result["inference_total_ms"] / 2)
        json.dumps(result)

    def test_empty_data_and_candidate_grid_fail_explicitly(self):
        for train, validation, candidates in (
            ([], self.validation, (1.0,)), (self.train, [], (1.0,)),
            (self.train, self.validation, ()),
        ):
            with self.subTest(candidates=candidates), self.assertRaises(ValueError):
                fit_baseline(train, validation, c_values=candidates)
        with self.assertRaises(ValueError):
            evaluate(self.fit().pipeline, [])
