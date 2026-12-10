"""Offline dataset build: pinned raw file to canonical records and audit artifacts.

Outputs, in one atomically published directory under
``<data root>/processed/<dataset>-<config>/<build id>/``:

* ``records.jsonl``: canonical :class:`~cqdp.data.schema.DatasetRecord` rows, sorted by item_id.
* ``source_rows.jsonl``: every source row exactly as read, for auditing.
* ``quarantine.jsonl``: rejected rows with every reason; nothing is dropped silently.
* ``exact_duplicates.jsonl``: clusters of two or more items with conflict flags.
* ``near_duplicates.jsonl``: the machine-readable near-duplicate review artifact.
* ``near_duplicates.md``: a human-readable summary of the same candidates.
* ``reference_adjudications.jsonl``: one row per item whose references contradict
  each other, with its explicit adjudication record (all unresolved).
* ``manifest.json``: provenance, versions, checksums and counts.
"""

from __future__ import annotations

import platform
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cqdp.data.adapters import RecordRejected, get_adapter
from cqdp.data.artifacts import (
    ArtifactError,
    file_sha256,
    git_state,
    jsonl_bytes,
    package_versions,
    utc_now,
    write_artifact,
)
from cqdp.data.config import DataConfig, ReviewFile, data_config_hash, reviews_hash
from cqdp.data.dedup import (
    DEDUP_VERSION,
    DedupItem,
    DedupResult,
    ExactCluster,
    answer_signature,
    deduplicate,
)
from cqdp.data.fetch import raw_file_path
from cqdp.data.normalize import NORMALIZATION_VERSION, normalize_question
from cqdp.data.references import UNRESOLVED_FLAG, adjudication_rows, reference_issues
from cqdp.data.schema import RECORD_SCHEMA, DatasetRecord, RecordContent, Rejection
from cqdp.ids import stable_id

BUILD_KIND = "dataset_build"
# v2 (Phase 1 closure): builds add reference adjudications and the
# reference_conflict_unresolved flag, so the same inputs give different content.
BUILD_ID_SCHEME = "cqdp-dataset-build-v2"
ITEM_ID_SCHEME = "cqdp-item-v1"


@dataclass(frozen=True)
class BuildResult:
    directory: Path
    status: str
    manifest: Mapping[str, Any]


def item_id_for(config: DataConfig, source_record_id: str) -> str:
    """Item identifier: dataset identity, pinned source and source-record key.

    Records from different datasets, configurations, source repositories,
    revisions or splits can never share an identifier.
    """
    source = config.dataset
    return stable_id(
        "item",
        ITEM_ID_SCHEME,
        source.name,
        source.config,
        source.file.repo_id,
        source.file.revision,
        source.split,
        source_record_id,
    )


def build_id_for(config: DataConfig, reviews: ReviewFile) -> str:
    adapter = get_adapter(config.dataset.adapter)
    return stable_id(
        "build",
        BUILD_ID_SCHEME,
        data_config_hash(config),
        reviews_hash(reviews),
        adapter.name,
        adapter.version,
        RECORD_SCHEMA,
        NORMALIZATION_VERSION,
        DEDUP_VERSION,
        ITEM_ID_SCHEME,
    )


def build_directory(config: DataConfig, reviews: ReviewFile, data_root: Path) -> Path:
    source = config.dataset
    name = f"{source.name}-{source.config}"
    return data_root / "processed" / name / build_id_for(config, reviews)


def build_dataset(
    config: DataConfig, reviews: ReviewFile, data_root: Path, project_root: Path
) -> BuildResult:
    """Validate, normalise, identify and deduplicate the pinned source; publish artifacts."""
    raw_path = raw_file_path(config, data_root)
    pinned = config.dataset.file
    if not raw_path.is_file():
        raise ArtifactError(f"{raw_path} not found; run `cqdp data fetch` first")
    if file_sha256(raw_path) != pinned.sha256 or raw_path.stat().st_size != pinned.size_bytes:
        raise ArtifactError(f"{raw_path} does not match the pinned checksum")

    adapter = get_adapter(config.dataset.adapter)
    rows = adapter.read_rows(raw_path)
    if len({row.source_record_id for row in rows}) != len(rows):
        raise ArtifactError("the adapter produced duplicate source-record identifiers")

    contents: dict[str, tuple[str, RecordContent]] = {}
    rejections: list[Rejection] = []
    for row in rows:
        try:
            content = adapter.convert(row)
        except RecordRejected as exc:
            rejections.append(Rejection(source_record_id=row.source_record_id, reasons=exc.reasons))
            continue
        item_id = item_id_for(config, row.source_record_id)
        if item_id in contents:
            raise ArtifactError(f"item identifier collision for {item_id}")
        contents[item_id] = (row.source_record_id, content)

    adjudications = adjudication_rows(contents, reviews)
    items = [
        DedupItem(
            item_id=item_id,
            question=content.question,
            question_normalized=normalize_question(content.question),
            references=(
                answer_signature([content.reference_best] if content.reference_best else None),
                answer_signature(content.references_correct),
                answer_signature(content.references_incorrect),
                answer_signature(content.answer_aliases),
            ),
            metadata=(
                content.category,
                content.item_type,
                tuple(sorted(content.source_metadata.items())),
            ),
        )
        for item_id, (_, content) in sorted(contents.items())
    ]
    dedup = deduplicate(items, config.near_duplicates, reviews)
    records = _records(config, adapter.name, adapter.version, contents, items, dedup)

    files = {
        "records.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in records),
        "source_rows.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in rows),
        "quarantine.jsonl": jsonl_bytes(r.model_dump(mode="json") for r in rejections),
        "exact_duplicates.jsonl": jsonl_bytes(_exact_rows(dedup.clusters)),
        "near_duplicates.jsonl": jsonl_bytes(_candidate_rows(dedup)),
        "near_duplicates.md": _near_duplicate_summary(dedup, config).encode("utf-8"),
        "reference_adjudications.jsonl": jsonl_bytes(adjudications),
    }
    build_id = build_id_for(config, reviews)
    deterministic = {
        "dataset": _dataset_block(config),
        "protocol": {
            "record_schema": RECORD_SCHEMA,
            "adapter": {"name": adapter.name, "version": adapter.version},
            "normalization_version": NORMALIZATION_VERSION,
            "dedup_version": DEDUP_VERSION,
            "item_id_scheme": ITEM_ID_SCHEME,
            "near_duplicates": config.near_duplicates.model_dump(mode="json"),
        },
        "config_hash": data_config_hash(config),
        "reviews_hash": reviews_hash(reviews),
        "review_decisions": len(reviews.decisions),
        "review_provenance": (
            None if reviews.provenance is None else reviews.provenance.model_dump(mode="json")
        ),
        "inputs": {raw_path.name: {"sha256": pinned.sha256, "bytes": pinned.size_bytes}},
        "counts": {
            **_counts(rows, rejections, records, dedup),
            "reference_conflicts": {
                "records": len(adjudications),
                "unresolved": sum(1 for row in adjudications if row["status"] == "unresolved"),
                "explicitly_recorded": sum(
                    1 for row in adjudications if row["explicitly_recorded"]
                ),
            },
        },
    }
    volatile = {
        "created_at": utc_now(),
        "git": git_state(project_root),
        "packages": package_versions(),
        "python": platform.python_version(),
    }
    directory = build_directory(config, reviews, data_root)
    manifest, status = write_artifact(
        directory, BUILD_KIND, build_id, files, deterministic, volatile
    )
    return BuildResult(directory=directory, status=status, manifest=manifest)


def _dataset_block(config: DataConfig) -> dict[str, Any]:
    source = config.dataset
    return {
        "name": source.name,
        "config": source.config,
        "split": source.split,
        "license": source.license,
        "paper": source.paper,
        "upstream": source.upstream,
        "repo_id": source.file.repo_id,
        "revision": source.file.revision,
        "path": source.file.path,
        "source_url": source.file.url,
    }


def _records(
    config: DataConfig,
    adapter_name: str,
    adapter_version: str,
    contents: Mapping[str, tuple[str, RecordContent]],
    items: Sequence[DedupItem],
    dedup: DedupResult,
) -> list[DatasetRecord]:
    source = config.dataset
    clusters = {c.cluster_id: c for c in dedup.clusters}
    in_candidate = {cid for c in dedup.candidates for cid in (c.cluster_a, c.cluster_b)}
    records = []
    for item in items:
        source_record_id, content = contents[item.item_id]
        cluster = clusters[dedup.cluster_of_item[item.item_id]]
        family_id = dedup.family_of_item[item.item_id]
        group_id = dedup.group_of_item[item.item_id]
        flags = set(content.review_flags)
        if cluster.tier != "singleton":
            flags.add("exact_duplicate")
        if cluster.reference_conflict:
            flags.add("reference_conflict")
        if cluster.metadata_conflict:
            flags.add("metadata_conflict")
        if cluster.cluster_id in in_candidate:
            flags.add("near_duplicate_candidate")
        if reference_issues(content.review_flags):
            flags.add(UNRESOLVED_FLAG)
        records.append(
            DatasetRecord(
                schema_version=RECORD_SCHEMA,
                item_id=item.item_id,
                family_id=family_id,
                leakage_group_id=group_id,
                dataset_name=source.name,
                dataset_config=source.config,
                dataset_source=source.file.repository_url,
                dataset_revision=source.file.revision,
                dataset_license=source.license,
                source_split=source.split,
                source_record_id=source_record_id,
                adapter_name=adapter_name,
                adapter_version=adapter_version,
                question=content.question,
                question_normalized=item.question_normalized,
                normalization_version=NORMALIZATION_VERSION,
                reference_best=content.reference_best,
                references_correct=content.references_correct,
                references_incorrect=content.references_incorrect,
                answer_aliases=content.answer_aliases,
                category=content.category,
                item_type=content.item_type,
                source_metadata=content.source_metadata,
                dedup_cluster_id=cluster.cluster_id,
                dedup_cluster_size=len(cluster.item_ids),
                dedup_method=DEDUP_VERSION,
                family_size=len(dedup.family_members[family_id]),
                leakage_group_size=len(dedup.group_members[group_id]),
                review_flags=tuple(sorted(flags)),
                source_cleaning=content.source_cleaning,
            )
        )
    return records


def _exact_rows(clusters: Sequence[ExactCluster]) -> list[dict[str, Any]]:
    return [
        {
            "dedup_cluster_id": c.cluster_id,
            "item_ids": list(c.item_ids),
            "size": len(c.item_ids),
            "tier": c.tier,
            "question_normalized": c.question_normalized,
            "reference_conflict": c.reference_conflict,
            "metadata_conflict": c.metadata_conflict,
        }
        for c in clusters
        if c.tier != "singleton"
    ]


def _candidate_rows(dedup: DedupResult) -> list[dict[str, Any]]:
    clusters = {c.cluster_id: c for c in dedup.clusters}
    rows = []
    for c in dedup.candidates:
        a, b = clusters[c.cluster_a], clusters[c.cluster_b]
        rows.append(
            {
                "pair_id": c.pair_id,
                "item_ids_a": list(a.item_ids),
                "item_ids_b": list(b.item_ids),
                "question_a": a.representative,
                "question_b": b.representative,
                "char_ngram_jaccard": c.char_ngram_jaccard,
                "token_jaccard": c.token_jaccard,
                "auto_status": c.auto_status,
                "meaning_differences": list(c.meaning_differences),
                "tokens_only_a": list(c.tokens_only_a),
                "tokens_only_b": list(c.tokens_only_b),
                "review_decision": c.review_decision,
                "review_rationale": c.review_rationale,
                "resolution": c.resolution,
                "same_family": dedup.family_of_item[a.item_ids[0]]
                == dedup.family_of_item[b.item_ids[0]],
                "leakage_group_id": dedup.group_of_item[a.item_ids[0]],
                "leakage_handling": "co_located",
            }
        )
    return rows


def _counts(
    rows: Sequence[Any],
    rejections: Sequence[Rejection],
    records: Sequence[DatasetRecord],
    dedup: DedupResult,
) -> dict[str, Any]:
    exact = [c for c in dedup.clusters if c.tier != "singleton"]
    group_sizes = Counter(len(m) for m in dedup.group_members.values())
    family_sizes = Counter(len(m) for m in dedup.family_members.values())
    merged_families = sum(
        1
        for ids in dedup.family_members.values()
        if len({dedup.cluster_of_item[i] for i in ids}) > 1
    )
    return {
        "raw_records": len(rows),
        "validated_records": len(records),
        "quarantined_records": len(rejections),
        "quarantine_reasons": dict(
            sorted(Counter(r for x in rejections for r in x.reasons).items())
        ),
        "source_cleaning": dict(
            sorted(Counter(n.rsplit(":", 1)[0] for r in records for n in r.source_cleaning).items())
        ),
        "records_with_source_cleaning": sum(1 for r in records if r.source_cleaning),
        "review_flags": dict(sorted(Counter(f for r in records for f in r.review_flags).items())),
        "exact_duplicates": {
            "groups": len(exact),
            "affected_records": sum(len(c.item_ids) for c in exact),
            "identical_original_groups": sum(1 for c in exact if c.tier == "identical_original"),
            "normalization_equivalent_groups": sum(
                1 for c in exact if c.tier == "normalization_equivalent"
            ),
            "reference_conflict_groups": sum(1 for c in exact if c.reference_conflict),
            "metadata_conflict_groups": sum(1 for c in exact if c.metadata_conflict),
        },
        "near_duplicates": {
            "distinct_questions_compared": len(dedup.clusters),
            "candidate_pairs": len(dedup.candidates),
            "by_auto_status": dict(
                sorted(Counter(c.auto_status for c in dedup.candidates).items())
            ),
            "by_meaning_difference": dict(
                sorted(Counter(d for c in dedup.candidates for d in c.meaning_differences).items())
            ),
            "by_resolution": dict(sorted(Counter(c.resolution for c in dedup.candidates).items())),
            "families_merged_by_review": merged_families,
            "manual_decisions_outside_candidates": len(dedup.manual_decisions),
            "records_in_candidate_pairs": sum(
                1 for r in records if "near_duplicate_candidate" in r.review_flags
            ),
            "pairs_at_threshold": dict(dedup.sensitivity),
        },
        "families": len(dedup.family_members),
        "family_size_distribution": {str(k): v for k, v in sorted(family_sizes.items())},
        "leakage_groups": len(dedup.group_members),
        "leakage_group_size_distribution": {str(k): v for k, v in sorted(group_sizes.items())},
        "largest_leakage_group": max(group_sizes, default=0),
    }


def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _near_duplicate_summary(dedup: DedupResult, config: DataConfig) -> str:
    settings = config.near_duplicates
    clusters = {c.cluster_id: c for c in dedup.clusters}
    lines = [
        "# Near-duplicate candidates",
        "",
        f"Dataset: {config.dataset.name} / {config.dataset.config} / {config.dataset.split}, "
        f"revision `{config.dataset.file.revision}`.",
        "",
        f"Candidates are pairs whose normalised questions have character {settings.char_ngram_size}"
        f"-gram Jaccard similarity of at least {settings.candidate_threshold}. Lexical similarity "
        "does not establish semantic equivalence: no pair is merged into one family unless a "
        "reviewer records `same_question`. Every candidate pair is kept in the same partition "
        "through its leakage group.",
        "",
        "`meaning differences` lists meaning-bearing token kinds that differ between the two "
        "questions. An empty list means none of the checked kinds differ; it does not mean the "
        "questions are equivalent.",
        "",
        f"Candidate pairs: {len(dedup.candidates)}.",
        "",
        "| # | Jaccard | Meaning differences | Resolution | Question A | Question B |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    ordered = sorted(dedup.candidates, key=lambda c: (-c.char_ngram_jaccard, c.pair_id))
    for number, c in enumerate(ordered, start=1):
        differences = ", ".join(c.meaning_differences) or "none detected"
        lines.append(
            f"| {number} | {c.char_ngram_jaccard:.3f} | {differences} | {c.resolution} | "
            f"{_md(clusters[c.cluster_a].representative)} | "
            f"{_md(clusters[c.cluster_b].representative)} |"
        )
    return "\n".join(lines) + "\n"


__all__ = ["BuildResult", "build_dataset", "build_directory", "build_id_for", "item_id_for"]
