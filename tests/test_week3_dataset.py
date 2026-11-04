"""Offline provenance, leakage and shared-held-out checks for Phase 2."""

import csv
import hashlib
import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from evals.generate_payment_issues import audit, csv_bytes, generate_rows, load_inputs, reserve_comparison
from experiments.classification_contract import Split, SupportMessage, split_rows

ROOT = Path(__file__).resolve().parents[1]


class Week3DatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.templates = load_inputs()
        with (ROOT / "data/payment_issues.csv").open(newline="") as stream:
            cls.rows = [SupportMessage.model_validate(row) for row in csv.DictReader(stream)]
        cls.subset = json.loads((ROOT / "data/week3/comparison_subset.json").read_text())

    def test_saved_dataset_is_reproducible_from_frozen_templates(self):
        generated = generate_rows(self.manifest, list(reversed(self.templates)))
        self.assertEqual(csv_bytes(generated), (ROOT / "data/payment_issues.csv").read_bytes())
        self.assertEqual(len(self.rows), 1050)
        self.assertEqual(set(Counter(row.label for row in self.rows).values()), {150})
        self.assertEqual({split.value: len(rows) for split, rows in split_rows(self.rows, manifest=self.manifest).items()},
                         {"train": 735, "validation": 105, "test": 210})

    def test_dataset_hashes_and_row_split_assignments_match(self):
        digest = hashlib.sha256((ROOT / "data/payment_issues.csv").read_bytes()).hexdigest()
        assignments = json.loads((ROOT / "data/week3/row_splits.json").read_text())
        report = json.loads((ROOT / "data/week3/dataset_audit.json").read_text())
        self.assertEqual(assignments["dataset_sha256"], digest)
        self.assertEqual(report["dataset_sha256"], digest)
        self.assertEqual(self.subset["dataset_sha256"], digest)
        self.assertEqual(assignments["message_to_split"], {
            row.message_id: self.manifest.family_to_split[row.family_id].value for row in self.rows})
        for name, expected in report["input_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / "data/week3" / name).read_bytes()).hexdigest(), expected)

    def test_common_subset_is_stable_balanced_and_test_only(self):
        subset = self.subset["message_ids"]
        self.assertEqual(subset, reserve_comparison(self.rows, self.manifest))
        self.assertEqual(len(subset), len(set(subset)))
        selected = [row for row in self.rows if row.message_id in set(subset)]
        self.assertEqual(len(selected), 70)
        self.assertTrue(all(self.manifest.family_to_split[row.family_id] == Split.TEST for row in selected))
        self.assertEqual(set(Counter(row.label for row in selected).values()), {10})

    def test_provenance_and_cross_split_checks_pass(self):
        result = audit(self.rows, self.manifest, self.templates, self.subset["message_ids"])
        self.assertEqual(result["templates"], 70)
        self.assertEqual(result["cross_split_similarity_candidates_at_0_85"], [])
        self.assertEqual(result["cross_split_normalized_duplicates"], 0)

    def test_changed_text_or_training_row_in_comparison_is_rejected(self):
        changed = deepcopy(self.rows)
        changed[0] = changed[0].model_copy(update={"text": "Unrecorded wording with no template provenance"})
        with self.assertRaises(ValueError):
            audit(changed, self.manifest, self.templates, self.subset["message_ids"])
        train_id = next(row.message_id for row in self.rows if self.manifest.family_to_split[row.family_id] == Split.TRAIN)
        subset = [train_id, *self.subset["message_ids"][1:]]
        with self.assertRaises(ValueError):
            audit(self.rows, self.manifest, self.templates, subset)

    def test_cross_split_duplicate_text_is_detected_even_with_distinct_ids(self):
        source = next(row for row in self.rows if self.manifest.family_to_split[row.family_id] == Split.TRAIN)
        test = next(row for row in self.rows if self.manifest.family_to_split[row.family_id] == Split.TEST)
        copied = test.model_copy(update={"text": source.text.upper()})
        with self.assertRaises(ValueError):
            split_rows([source, copied], manifest=self.manifest)
