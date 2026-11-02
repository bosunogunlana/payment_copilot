"""Phase 1 policy scaffolding, independent of learner implementation."""

import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/week3"
EXPECTED = {"provider_timeout", "insufficient_funds", "authorization_failure",
            "duplicate_payment", "network_error", "refund", "unknown"}


class Week3PolicyTest(unittest.TestCase):
    def test_seven_labels_have_boundaries_examples_and_costs(self):
        policy = json.loads((ROOT / "label_policy.json").read_text())
        self.assertEqual({row["name"] for row in policy["labels"]}, EXPECTED)
        self.assertEqual(len(policy["labels"]), 7)
        for row in policy["labels"]:
            self.assertTrue(all(row[key].strip() for key in (
                "definition", "positive_example", "boundary", "costly_outcome")))

    def test_manifest_covers_family_slots_without_split_overlap(self):
        families = json.loads((ROOT / "template_families.json").read_text())["families"]
        manifest = json.loads((ROOT / "split_manifest.json").read_text())
        ids = [family["family_id"] for family in families]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(manifest["family_to_split"]))
        self.assertEqual(Counter(manifest["family_to_split"].values()),
                         {"train": 7, "validation": 1, "test": 2})
        for family in families:
            self.assertEqual(set(family["labels"]), EXPECTED)

    def test_frozen_manifest_hashes_match_policy_bytes(self):
        manifest = json.loads((ROOT / "split_manifest.json").read_text())
        for filename, key in (("label_policy.json", "label_policy_sha256"),
                              ("template_families.json", "template_families_sha256")):
            self.assertEqual(hashlib.sha256((ROOT / filename).read_bytes()).hexdigest(), manifest[key])
