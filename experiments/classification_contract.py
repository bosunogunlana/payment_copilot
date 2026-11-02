from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class IssueLabel(StrEnum):
    PROVIDER_TIMEOUT = "provider_timeout"
    INSUFFICIENT_FUNDS = "insufficient_funds"
    AUTHORIZATION_FAILURE = "authorization_failure"
    DUPLICATE_PAYMENT = "duplicate_payment"
    NETWORK_ERROR = "network_error"
    REFUND = "refund"
    UNKNOWN = "unknown"


class Split(StrEnum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


type NonblankString = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)
]

type Sha256Digest = Annotated[
    str,
    StringConstraints(
        strict=True, min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"
    ),
]


class SupportMessage(BaseModel):
    """Validate a labelled support message before family-based splitting."""

    model_config = ConfigDict(extra="forbid")

    message_id: NonblankString
    text: NonblankString
    label: IssueLabel
    family_id: NonblankString


class SplitManifest(BaseModel):
    """Validate manifest fields; cross-family coverage is checked separately."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(strict=True, ge=1, le=1)
    label_policy_sha256: Sha256Digest
    template_families_sha256: Sha256Digest
    assignment_method: NonblankString
    family_to_split: dict[NonblankString, Split]


def validate_manifest(manifest: SplitManifest, *, family_ids: set[str]) -> None:
    assigned_families = set(manifest.family_to_split)
    missing_families = family_ids - assigned_families
    unexpected_families = assigned_families - family_ids

    if missing_families:
        raise ValueError(f"Missing families {sorted(missing_families)}")

    if unexpected_families:
        raise ValueError(f"Unexpected families {sorted(unexpected_families)}")

    represented_splits = set(manifest.family_to_split.values())
    required_splits = set(Split)

    missing_splits = required_splits - represented_splits
    if missing_splits:
        raise ValueError(f"Missing splits {missing_splits}")


def split_rows(
    rows: list[SupportMessage],
    *,
    manifest: SplitManifest,
) -> dict[Split, list[SupportMessage]]:
    """Partition rows by family, rejecting duplicate IDs and exact-text leakage.

    Case and whitespace normalization is used only for leakage checks. Original
    rows and their order within each partition are preserved. Call
    validate_manifest against the authoritative family list before splitting.
    """
    partitions: dict[Split, list[SupportMessage]] = {split: [] for split in Split}
    seen_ids: set[str] = set()
    text_splits: dict[str, Split] = {}

    for row in rows:
        if row.message_id in seen_ids:
            raise ValueError(f"Duplicate message ID: {row.message_id}")
        seen_ids.add(row.message_id)

        split = manifest.family_to_split.get(row.family_id)
        if split is None:
            raise ValueError(f"Unknown family: {row.family_id}")

        normalized_text = " ".join(row.text.casefold().split())
        previous_split = text_splits.get(normalized_text)
        if previous_split is not None and previous_split != split:
            raise ValueError(
                f"Message {row.message_id} repeats normalized text across "
                f"{previous_split.value} and {split.value}"
            )

        text_splits[normalized_text] = split
        partitions[split].append(row)

    return partitions
