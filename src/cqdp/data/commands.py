"""Implementation of the ``cqdp data`` commands.

Paths in configuration files are logical and project-relative; the project root
is the current working directory. The data root comes from ``paths.data_dir`` in
the project configuration or from the ``CQDP_DATA_ROOT`` environment variable.
Output never includes question text or reference answers.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cqdp.config import ConfigError, load_config, resolve_runtime_paths
from cqdp.data.adapters import SourceFormatError
from cqdp.data.artifacts import (
    ArtifactError,
    file_sha256,
    git_state,
    package_versions,
    read_jsonl,
    utc_now,
)
from cqdp.data.build import build_dataset, build_directory, item_id_for
from cqdp.data.config import DataConfig, load_data_config, load_reviews, load_split_config
from cqdp.data.dedup import DeduplicationError
from cqdp.data.fetch import FETCH_MANIFEST, FetchError, fetch_source, raw_file_path
from cqdp.data.leakage import Check, LeakageError, check_split
from cqdp.data.loading import load_build, load_candidate_pairs, load_split
from cqdp.data.references import ReferenceAdjudicationError, has_unresolved_references
from cqdp.data.report import build_report, write_report_bundle
from cqdp.data.schema import PARTITIONS
from cqdp.data.split import (
    SplitInfeasibleError,
    assign_partitions,
    run_split,
    split_directory,
    split_id_for,
)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID_INPUT = 2

DEFAULT_PROJECT_CONFIG = Path("configs/base.yaml")
DEFAULT_DATA_CONFIG = Path("configs/data/truthfulqa_generation.yaml")
DEFAULT_SPLIT_CONFIG = Path("configs/data/split_grouped_60_20_20.yaml")

_FAILURES = (
    ArtifactError,
    FetchError,
    SourceFormatError,
    DeduplicationError,
    ReferenceAdjudicationError,
    SplitInfeasibleError,
    LeakageError,
)


def add_data_commands(commands: Any) -> None:
    """Register ``cqdp data ...`` on the top-level subparser collection."""
    data = commands.add_parser(
        "data",
        help="Phase 1 dataset pipeline: fetch, build, split, validate, report",
        description=(
            "Dataset pipeline. Run the actions in order: fetch (network), build, split, "
            "validate, report. Exit codes: 0 success, 1 pipeline or validation failure, "
            "2 invalid input."
        ),
    )
    actions = data.add_subparsers(dest="data_command", metavar="ACTION", required=True)
    specs = [
        ("fetch", "download the pinned source file and verify its checksum (uses the network)"),
        ("build", "validate, normalise, identify and deduplicate records (offline)"),
        ("split", "assign leakage groups to train, calibration and test (offline)"),
        ("validate", "verify checksums, determinism and every leakage constraint (offline)"),
        ("report", "write the descriptive dataset report and the tracked manifest bundle"),
    ]
    for name, text in specs:
        action = actions.add_parser(name, help=text, description=text)
        action.add_argument(
            "--config",
            type=Path,
            default=DEFAULT_DATA_CONFIG,
            help=f"dataset build configuration (default: {DEFAULT_DATA_CONFIG.as_posix()})",
        )
        if name in ("split", "validate", "report"):
            action.add_argument(
                "--split-config",
                type=Path,
                default=DEFAULT_SPLIT_CONFIG,
                help=f"split protocol configuration (default: {DEFAULT_SPLIT_CONFIG.as_posix()})",
            )
        action.add_argument(
            "--project-config",
            type=Path,
            default=DEFAULT_PROJECT_CONFIG,
            help=f"project configuration (default: {DEFAULT_PROJECT_CONFIG.as_posix()})",
        )


def _show(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


class _Context:
    def __init__(self, args: argparse.Namespace) -> None:
        self.root = Path.cwd()
        project = load_config(args.project_config)
        self.data_root = resolve_runtime_paths(project, self.root).data_root
        self.config: DataConfig = load_data_config(args.config)
        self.reviews = load_reviews(self.config, self.root)
        self.split_config = (
            load_split_config(args.split_config) if hasattr(args, "split_config") else None
        )

    @property
    def build_dir(self) -> Path:
        return build_directory(self.config, self.reviews, self.data_root)

    def split_dir(self) -> Path:
        assert self.split_config is not None
        manifest, _ = load_build(self.build_dir)
        split_id = split_id_for(self.split_config, manifest["content_hash"])
        return split_directory(self.build_dir, self.data_root, split_id)


def _fetch(ctx: _Context) -> int:
    result = fetch_source(ctx.config, ctx.data_root)
    print(f"{result.status}: {_show(result.path, ctx.root)}")
    print(f"sha256: {result.sha256} ({result.size_bytes} bytes)")
    return EXIT_OK


def _build(ctx: _Context) -> int:
    result = build_dataset(ctx.config, ctx.reviews, ctx.data_root, ctx.root)
    counts = result.manifest["deterministic"]["counts"]
    print(f"{result.status}: {_show(result.directory, ctx.root)}")
    print(f"content_hash: {result.manifest['content_hash']}")
    print(
        f"records: {counts['raw_records']} raw, {counts['validated_records']} validated, "
        f"{counts['quarantined_records']} quarantined"
    )
    print(
        f"duplicates: {counts['exact_duplicates']['groups']} exact groups, "
        f"{counts['near_duplicates']['candidate_pairs']} near-duplicate candidate pairs"
    )
    print(f"families: {counts['families']}; leakage groups: {counts['leakage_groups']}")
    return EXIT_OK


def _split(ctx: _Context) -> int:
    assert ctx.split_config is not None
    result = run_split(ctx.build_dir, ctx.split_config, ctx.data_root, ctx.root)
    summary = result.manifest["deterministic"]["summary"]
    print(f"{result.status}: {_show(result.directory, ctx.root)}")
    print(f"content_hash: {result.manifest['content_hash']}")
    for level in ("items", "families", "groups"):
        parts = ", ".join(
            f"{p} {summary['counts'][level][p]} ({summary['proportions'][level][p]:.1%})"
            for p in PARTITIONS
        )
        print(f"{level}: {parts}")
    return EXIT_OK


def _all_checks(ctx: _Context) -> tuple[list[Check], dict[str, Any]]:
    """Every check, including those that need the configs; returns checks and loaded data."""
    assert ctx.split_config is not None
    build_manifest, records = load_build(ctx.build_dir)
    split_dir = ctx.split_dir()
    split_manifest, assignments = load_split(split_dir)
    checks = [
        Check(
            "build_checksums_verified",
            True,
            f"{len(build_manifest['deterministic']['files'])} files",
        ),
        Check(
            "split_checksums_verified",
            True,
            f"{len(split_manifest['deterministic']['files'])} files",
        ),
    ]
    linked = (
        split_manifest["deterministic"]["dataset_build"]["content_hash"]
        == build_manifest["content_hash"]
    )
    checks.append(
        Check("split_belongs_to_build", linked, "split references this build's content hash")
    )
    raw = raw_file_path(ctx.config, ctx.data_root)
    if raw.is_file():
        ok = file_sha256(raw) == ctx.config.dataset.file.sha256
        checks.append(Check("raw_file_checksum", ok, "raw file matches the pinned SHA-256"))
    else:
        checks.append(Check("raw_file_checksum", False, "raw file not found"))
    rebuilt_ids = [item_id_for(ctx.config, r.source_record_id) for r in records]
    ids_ok = rebuilt_ids == [r.item_id for r in records]
    checks.append(Check("item_ids_reconstructed", ids_ok, "item IDs recomputed from provenance"))
    recomputed = assign_partitions(records, ctx.split_config)
    same = [a.model_dump() for a in recomputed] == [a.model_dump() for a in assignments]
    checks.append(
        Check("split_reproducible", same, "re-running the split gives identical assignments")
    )
    checks.append(_reference_check(ctx.build_dir, records))
    checks.extend(check_split(records, assignments, load_candidate_pairs(ctx.build_dir)))
    loaded = {
        "build_manifest": build_manifest,
        "split_manifest": split_manifest,
        "records": records,
        "assignments": assignments,
        "split_dir": split_dir,
    }
    return checks, loaded


def _reference_check(build_dir: Path, records: list[Any]) -> Check:
    """Every record with contradictory references has an explicit adjudication record."""
    rows = read_jsonl(build_dir / "reference_adjudications.jsonl")
    flagged = sorted(r.item_id for r in records if has_unresolved_references(r))
    listed = sorted(row["item_id"] for row in rows)
    missing = [row["item_id"] for row in rows if not row["explicitly_recorded"]]
    passed = flagged == listed and not missing
    if passed:
        detail = f"{len(rows)} conflict(s), each with an explicit unresolved record"
    elif flagged != listed:
        detail = "flagged records and adjudication rows differ"
    else:
        detail = f"{len(missing)} conflict(s) without an explicit record in the review file"
    return Check("reference_conflicts_recorded", passed, detail)


def _validate(ctx: _Context) -> int:
    checks, _ = _all_checks(ctx)
    width = max(len(c.name) for c in checks)
    for c in checks:
        print(f"{'PASS' if c.passed else 'FAIL'}  {c.name:<{width}}  {c.detail}")
    failed = sum(1 for c in checks if not c.passed)
    print(f"{len(checks) - failed}/{len(checks)} checks passed")
    return EXIT_OK if failed == 0 else EXIT_FAILED


def _report(ctx: _Context) -> int:
    checks, loaded = _all_checks(ctx)
    if not all(c.passed for c in checks):
        print("error: validation failed; run `cqdp data validate` for details", file=sys.stderr)
        return EXIT_FAILED
    fetch_path = raw_file_path(ctx.config, ctx.data_root).parent / FETCH_MANIFEST
    fetch_manifest = json.loads(fetch_path.read_bytes()) if fetch_path.is_file() else None
    report = build_report(
        fetch_manifest,
        loaded["build_manifest"],
        loaded["split_manifest"],
        loaded["records"],
        loaded["assignments"],
        checks,
    )
    manifests = {"build": loaded["build_manifest"], "split": loaded["split_manifest"]}
    if fetch_manifest is not None:
        manifests["fetch"] = fetch_manifest
    split_dir: Path = loaded["split_dir"]
    directory = ctx.data_root / "manifests" / ctx.build_dir.parent.name / split_dir.name
    volatile = {
        "created_at": utc_now(),
        "git": git_state(ctx.root),
        "packages": package_versions(),
        "python": platform.python_version(),
    }
    _, status = write_report_bundle(directory, report, manifests, volatile)
    print(f"{status}: {_show(directory, ctx.root)}")
    print(f"report: {_show(directory / 'dataset_report.md', ctx.root)}")
    return EXIT_OK


_HANDLERS: dict[str, Callable[[_Context], int]] = {
    "fetch": _fetch,
    "build": _build,
    "split": _split,
    "validate": _validate,
    "report": _report,
}


def run_data_command(args: argparse.Namespace) -> int:
    try:
        ctx = _Context(args)
        return _HANDLERS[args.data_command](ctx)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except _FAILURES as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAILED
