"""Generate the frozen synthetic support-classification dataset offline; no model calls."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from experiments.classification_contract import (
    IssueLabel,
    Split,
    SplitManifest,
    SupportMessage,
    split_rows,
    validate_manifest,
)

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "data/week3"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_inputs():
    manifest = SplitManifest.model_validate_json(
        (POLICY / "split_manifest.json").read_text()
    )
    for name, expected in (
        ("label_policy.json", manifest.label_policy_sha256),
        ("template_families.json", manifest.template_families_sha256),
    ):
        if sha256((POLICY / name).read_bytes()) != expected:
            raise ValueError(f"Frozen policy hash mismatch: {name}")
    families = json.loads((POLICY / "template_families.json").read_text())["families"]
    validate_manifest(manifest, family_ids={f["family_id"] for f in families})
    templates = json.loads((POLICY / "message_templates.json").read_text())["templates"]
    return manifest, templates


def generate_rows(
    manifest: SplitManifest, templates: list[dict]
) -> list[SupportMessage]:
    expected = {
        (family, label.value)
        for family in manifest.family_to_split
        for label in IssueLabel
    }
    actual = {(t["family_id"], t["label"]) for t in templates}
    if actual != expected or len(actual) != len(templates):
        raise ValueError("Require exactly one base template per family and label")
    if len({t["template_id"] for t in templates}) != len(templates):
        raise ValueError("Template IDs must be unique")
    rows = []
    for template in templates:
        if "{payment_id}" not in template["text"]:
            raise ValueError(
                "Each template must include a synthetic payment identifier"
            )
        for variant in range(1, 16):
            message_id = f"{template['family_id']}-{template['label']}-{variant:04d}"
            # Text identifiers do not expose the label or family encoded in row IDs.
            payment_id = "pay-" + sha256(message_id.encode())[:12]
            rows.append(
                SupportMessage(
                    message_id=message_id,
                    label=template["label"],
                    family_id=template["family_id"],
                    text=template["text"].format(payment_id=payment_id),
                )
            )
    # Stable mixing, independent of interpreter hash seed or mutable RNG state.
    rows.sort(key=lambda row: sha256(row.message_id.encode()))
    split_rows(rows, manifest=manifest)
    return rows


def reserve_comparison(
    rows: list[SupportMessage], manifest: SplitManifest
) -> list[str]:
    test = split_rows(rows, manifest=manifest)[Split.TEST]
    groups = {}
    for row in test:
        groups.setdefault((row.family_id, row.label), []).append(row)
    selected = []
    for key in sorted(groups):
        ordered = sorted(groups[key], key=lambda row: sha256(row.message_id.encode()))
        if len(ordered) < 5:
            raise ValueError("Need at least five held-out rows per family/label")
        selected.extend(row.message_id for row in ordered[:5])
    return sorted(selected)


def audit(
    rows: list[SupportMessage],
    manifest: SplitManifest,
    templates: list[dict],
    subset: list[str],
) -> dict:
    partitions = split_rows(rows, manifest=manifest)
    expected_rows = {row.message_id: row for row in generate_rows(manifest, templates)}
    if len(rows) != len(expected_rows) or any(
        expected_rows.get(row.message_id) != row for row in rows
    ):
        raise ValueError("Dataset rows must match recorded template provenance")
    by_id = {row.message_id: row for row in rows}
    if len(subset) != len(set(subset)) or set(subset) - set(by_id):
        raise ValueError("Comparison IDs must be unique known rows")
    if any(
        manifest.family_to_split[by_id[key].family_id] != Split.TEST for key in subset
    ):
        raise ValueError("Comparison subset must contain test rows only")
    if len(subset) != 70 or Counter(by_id[key].label.value for key in subset) != {
        label.value: 10 for label in IssueLabel
    }:
        raise ValueError("Comparison requires 70 rows, ten per label")
    skeletons = {}
    near_pairs = []
    for index, left in enumerate(templates):
        skeleton = " ".join(left["text"].casefold().split())
        split = manifest.family_to_split[left["family_id"]]
        if skeleton in skeletons and skeletons[skeleton] != split:
            raise ValueError("Base template reused across splits")
        skeletons[skeleton] = split
        for right in templates[index + 1 :]:
            if split == manifest.family_to_split[right["family_id"]]:
                continue
            similarity = SequenceMatcher(
                None, skeleton, " ".join(right["text"].casefold().split())
            ).ratio()
            if similarity >= 0.85:
                near_pairs.append(
                    {
                        "left": left["template_id"],
                        "right": right["template_id"],
                        "similarity": similarity,
                    }
                )
    return {
        "rows": len(rows),
        "templates": len(templates),
        "families": len(manifest.family_to_split),
        "label_counts": dict(Counter(row.label.value for row in rows)),
        "split_counts": {
            split.value: len(items) for split, items in partitions.items()
        },
        "split_label_counts": {
            split.value: dict(Counter(row.label.value for row in items))
            for split, items in partitions.items()
        },
        "duplicate_ids": 0,
        "cross_split_normalized_duplicates": 0,
        "cross_split_exact_template_duplicates": 0,
        "cross_split_similarity_candidates_at_0_85": near_pairs,
        "comparison_rows": len(subset),
        "limitations": [
            "15 identifier substitutions per template are not 15 independent linguistic examples.",
            "Family lineage is isolated; semantic issue concepts necessarily recur across labels/splits.",
            "Character similarity is only a review aid, not a semantic leakage guarantee.",
            "Comparison IDs reserve the same 70 test cases for both models; paid execution controls belong to the later LLM experiment.",
        ],
    }


def csv_bytes(rows: list[SupportMessage]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(
        stream,
        fieldnames=["message_id", "text", "label", "family_id"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(row.model_dump(mode="json") for row in rows)
    return stream.getvalue().encode()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    manifest, templates = load_inputs()
    rows = generate_rows(manifest, templates)
    subset = reserve_comparison(rows, manifest)
    report = audit(rows, manifest, templates, subset)
    if report["cross_split_similarity_candidates_at_0_85"]:
        raise ValueError(
            "Review potential near-duplicate base templates before freezing dataset"
        )
    content = csv_bytes(rows)
    dataset_sha = sha256(content)
    outputs = {
        Path("payment_issues.csv"): content,
        Path("week3/row_splits.json"): json.dumps(
            {
                "version": 1,
                "dataset_sha256": dataset_sha,
                "message_to_split": {
                    row.message_id: manifest.family_to_split[row.family_id].value
                    for row in rows
                },
            },
            indent=2,
        ).encode()
        + b"\n",
        Path("week3/comparison_subset.json"): json.dumps(
            {
                "version": 1,
                "dataset_sha256": dataset_sha,
                "selection": "Five stable hash-ranked rows per test family and label; identical IDs for both classifiers",
                "evaluation_scope": "Frozen common test subset; live execution belongs to Phase 4",
                "message_ids": subset,
            },
            indent=2,
        ).encode()
        + b"\n",
    }
    report.update(
        version=1,
        synthetic=True,
        dataset_sha256=dataset_sha,
        input_sha256={
            name: sha256((POLICY / name).read_bytes())
            for name in (
                "label_policy.json",
                "template_families.json",
                "split_manifest.json",
                "message_templates.json",
            )
        },
        generator_sha256=sha256(Path(__file__).read_bytes()),
    )
    outputs[Path("week3/dataset_audit.json")] = (
        json.dumps(report, indent=2).encode() + b"\n"
    )
    if any((args.output_dir / name).exists() for name in outputs):
        parser.error("Generated output exists; choose a new --output-dir")
    for name, data in outputs.items():
        path = args.output_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "rows",
                    "templates",
                    "split_counts",
                    "comparison_rows",
                    "dataset_sha256",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
