"""Learner-owned Phase 1 contract; import is red until implementation exists."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from pydantic import ValidationError

from experiments.classification_contract import (
    IssueLabel,
    Split,
    SplitManifest,
    SupportMessage,
    split_rows,
    validate_manifest,
)

ROOT = Path(__file__).resolve().parents[1] / "data/week3"


def row(
    message_id="id-001",
    *,
    text="Provider response timed out.",
    family_id="checkout_notice",
):
    return SupportMessage(
        message_id=message_id, text=text, label="provider_timeout", family_id=family_id
    )


class ClassificationContractTest(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads((ROOT / "split_manifest.json").read_text())
        self.manifest = SplitManifest.model_validate(self.raw)
        self.family_ids = set(self.raw["family_to_split"])

    def test_enums_match_the_frozen_policy(self):
        policy = json.loads((ROOT / "label_policy.json").read_text())
        self.assertEqual(
            {label.value for label in IssueLabel}, {r["name"] for r in policy["labels"]}
        )
        self.assertEqual(
            {split.value for split in Split}, {"train", "validation", "test"}
        )

    def test_rows_reject_blank_wrong_type_unknown_label_and_extra_fields(self):
        valid = row().model_dump(mode="json")
        invalid = [
            {**valid, "message_id": " "},
            {**valid, "family_id": ""},
            {**valid, "text": "\n\t"},
            {**valid, "text": 123},
            {**valid, "text": b"Provider timeout"},
            {**valid, "message_id": 123},
            {**valid, "family_id": True},
            {**valid, "label": "successful_payment"},
            {**valid, "split": "test"},
        ]
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValidationError):
                SupportMessage.model_validate(values)

    def test_manifest_rejects_invalid_version_hashes_splits_and_extras(self):
        for changes in (
            {"version": True},
            {"version": "1"},
            {"version": 0},
            {"version": 1.0},
            {"version": 2},
            {"label_policy_sha256": "bad"},
            {"label_policy_sha256": "A" * 64},
            {"template_families_sha256": "g" * 64},
            {"template_families_sha256": "a" * 63},
            {"template_families_sha256": "a" * 64 + "\n"},
            {"assignment_method": " "},
            {"assignment_method": 123},
            {"seed": 42},
            {"family_to_split": {" ": "train"}},
            {"family_to_split": {"known": "holdout"}},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                SplitManifest.model_validate({**self.raw, **changes})

    def test_manifest_requires_exact_family_coverage_and_every_split(self):
        validate_manifest(self.manifest, family_ids=self.family_ids)
        for ids in (
            self.family_ids - {"checkout_notice"},
            self.family_ids | {"new-family"},
        ):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                validate_manifest(self.manifest, family_ids=ids)
        raw = deepcopy(self.raw)
        raw["family_to_split"] = {key: "train" for key in self.family_ids}
        with self.assertRaises(ValueError):
            validate_manifest(
                SplitManifest.model_validate(raw), family_ids=self.family_ids
            )

    def test_split_is_derived_from_family_and_preserves_row_order(self):
        rows = [
            row("test", family_id="reconciliation_note", text="DNS lookup failed."),
            row("train-1"),
            row("val", family_id="call_transcript", text="Balance is too low."),
            row("train-2", text="Provider took too long."),
        ]
        before = [r.model_dump() for r in rows]
        parts = split_rows(rows, manifest=self.manifest)
        self.assertEqual(set(parts), set(Split))
        self.assertEqual(
            [r.message_id for r in parts[Split.TRAIN]], ["train-1", "train-2"]
        )
        self.assertEqual([r.message_id for r in parts[Split.VALIDATION]], ["val"])
        self.assertEqual([r.message_id for r in parts[Split.TEST]], ["test"])
        self.assertEqual([r.model_dump() for r in rows], before)

    def test_unknown_family_and_duplicate_ids_are_rejected(self):
        for rows in (
            [row(family_id="unmapped")],
            [row(), row(text="Different message")],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                split_rows(rows, manifest=self.manifest)

    def test_normalized_exact_text_cannot_cross_splits(self):
        rows = [
            row(text="Provider response timed out."),
            row(
                "other",
                text="PROVIDER  RESPONSE\nTIMED OUT.",
                family_id="followup_request",
            ),
        ]
        with self.assertRaises(ValueError):
            split_rows(rows, manifest=self.manifest)

    def test_same_family_variants_stay_in_one_split(self):
        rows = [
            row(str(i), text=f"Provider timeout for payment {i}.") for i in range(4)
        ]
        parts = split_rows(rows, manifest=self.manifest)
        self.assertEqual(len(parts[Split.TRAIN]), 4)
        self.assertEqual(parts[Split.VALIDATION], [])
        self.assertEqual(parts[Split.TEST], [])

    def test_same_split_duplicate_text_is_allowed_without_changing_text(self):
        rows = [row(), row("other", text="PROVIDER response timed out.")]
        self.assertEqual(len(split_rows(rows, manifest=self.manifest)[Split.TRAIN]), 2)

    def test_empty_rows_return_all_three_empty_partitions(self):
        self.assertEqual(
            split_rows([], manifest=self.manifest), {split: [] for split in Split}
        )
