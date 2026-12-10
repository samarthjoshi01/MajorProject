"""The Phase 2 command groups: ``resources``, ``features``, ``interventions``,
``embeddings`` and ``audit``.

All research processing reads the training partition only; there is no option
to select another partition. ``resources fetch`` is the only command that uses
the network. Exit codes: 0 success, 1 a stage or check failed, 2 invalid input,
configuration or a missing optional dependency or resource.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cqdp.audit.core import DEFAULT_AUDIT_CONFIG, AuditImportError
from cqdp.config import ConfigError
from cqdp.data.artifacts import ArtifactError
from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
from cqdp.data.fetch import FetchError
from cqdp.data.leakage import Check, LeakageError
from cqdp.embeddings.encoder import EncoderUnavailableError
from cqdp.features.extract import InvalidQueryError
from cqdp.features.frequency import FrequencyUnavailableError
from cqdp.interventions.config import DEFAULT_OPERATORS_CONFIG
from cqdp.interventions.governance import DEFAULT_GOVERNANCE_CONFIG
from cqdp.interventions.pipeline import HeldOutAccessError, VariantIdCollisionError
from cqdp.nlp.analysis import AnalysisUnavailableError
from cqdp.resources.config import DEFAULT_RESOURCES_CONFIG
from cqdp.resources.store import RESOURCE_NAMES, ResourceError

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID_INPUT = 2

_UNAVAILABLE = (
    AnalysisUnavailableError,
    FrequencyUnavailableError,
    ResourceError,
    EncoderUnavailableError,
    ImportError,
    AuditImportError,
)
_FAILURES = (
    ArtifactError,
    FetchError,
    LeakageError,
    HeldOutAccessError,
    VariantIdCollisionError,
    InvalidQueryError,
)

Handler = Callable[[argparse.Namespace], int]
_HANDLERS: dict[tuple[str, str], Handler] = {}


def _common(
    parser: argparse.ArgumentParser, *, sample: bool = True, default_sample: str = "pilot"
) -> None:
    parser.add_argument(
        "--project-config",
        type=Path,
        default=DEFAULT_PROJECT_CONFIG,
        help=f"project configuration (default: {DEFAULT_PROJECT_CONFIG.as_posix()})",
    )
    parser.add_argument(
        "--data-config",
        type=Path,
        default=DEFAULT_DATA_CONFIG,
        help=f"Phase 1 dataset configuration (default: {DEFAULT_DATA_CONFIG.as_posix()})",
    )
    parser.add_argument(
        "--split-config",
        type=Path,
        default=DEFAULT_SPLIT_CONFIG,
        help=f"Phase 1 split configuration (default: {DEFAULT_SPLIT_CONFIG.as_posix()})",
    )
    parser.add_argument(
        "--resources-config",
        type=Path,
        default=DEFAULT_RESOURCES_CONFIG,
        help=f"pinned resources (default: {DEFAULT_RESOURCES_CONFIG.as_posix()})",
    )
    parser.add_argument(
        "--operators-config",
        type=Path,
        default=DEFAULT_OPERATORS_CONFIG,
        help=f"operator set (default: {DEFAULT_OPERATORS_CONFIG.as_posix()})",
    )
    parser.add_argument(
        "--governance-config",
        type=Path,
        default=DEFAULT_GOVERNANCE_CONFIG,
        help="operator analysis roles and quarantined variants (default: "
        f"{DEFAULT_GOVERNANCE_CONFIG.as_posix()}); not part of any generation ID",
    )
    if sample:
        parser.add_argument(
            "--sample",
            choices=("pilot", "train"),
            default=default_sample,
            help=f"training-only sample: the 40-item pilot or the whole training partition "
            f"(default: {default_sample}); no other partition can be selected",
        )


def _register(
    commands: Any, group: str, help_text: str, actions: list[tuple[str, str, Handler, bool]]
) -> None:
    parser = commands.add_parser(group, help=help_text, description=help_text)
    sub = parser.add_subparsers(dest=f"{group}_command", metavar="ACTION", required=True)
    for name, text, handler, sample in actions:
        action = sub.add_parser(name, help=text, description=text)
        _common(action, sample=sample, default_sample="train" if group == "audit" else "pilot")
        if group == "audit":
            action.add_argument(
                "--audit-config",
                type=Path,
                default=DEFAULT_AUDIT_CONFIG,
                help=f"audit sampling plan (default: {DEFAULT_AUDIT_CONFIG.as_posix()})",
            )
        if group == "resources" and name == "fetch":
            action.add_argument(
                "--only",
                choices=RESOURCE_NAMES,
                action="append",
                help="fetch only this resource (repeatable)",
            )
        if group == "audit" and name == "import":
            action.add_argument("sheet", type=Path, help="completed audit sheet (CSV)")
            action.add_argument(
                "--reviewer-id",
                required=True,
                help="pseudonymous reviewer code (for example R1); not a name",
            )
            action.add_argument(
                "--attest-human-review",
                action="store_true",
                help="confirm that a person, not a program, made every decision",
            )
            action.add_argument(
                "--role",
                choices=("review", "adjudication", "leakage"),
                default="review",
                help="review sheet, adjudication of a review sheet, or the "
                "reference-assisted leakage sheet (default: review)",
            )
        _HANDLERS[(group, name)] = handler


def _context(args: argparse.Namespace) -> Any:
    from cqdp.phase2.context import Phase2Args, Phase2Context

    return Phase2Context(
        Phase2Args(
            project_config=args.project_config,
            data_config=args.data_config,
            split_config=args.split_config,
            resources_config=args.resources_config,
            operators_config=args.operators_config,
            governance_config=args.governance_config,
        )
    )


def print_checks(checks: list[Check]) -> int:
    width = max(len(c.name) for c in checks)
    for c in checks:
        print(f"{'PASS' if c.passed else 'FAIL'}  {c.name:<{width}}  {c.detail}")
    failed = sum(1 for c in checks if not c.passed)
    print(f"{len(checks) - failed}/{len(checks)} checks passed")
    return EXIT_OK if failed == 0 else EXIT_FAILED


# --- resources ----------------------------------------------------------------------


def _resources_fetch(args: argparse.Namespace) -> int:
    from cqdp.resources.store import fetch_resources

    ctx = _context(args)
    names = tuple(args.only) if args.only else RESOURCE_NAMES
    for outcome in fetch_resources(ctx.resources, ctx.data_root, names):
        size = f", {outcome.files} files, {outcome.bytes} bytes" if outcome.files else ""
        print(f"{outcome.status}: {outcome.name} ({outcome.directory.name}{size})")
    return EXIT_OK


def _resources_validate(args: argparse.Namespace) -> int:
    from cqdp.phase2.context import installed_version
    from cqdp.resources.store import validate_resources

    ctx = _context(args)
    versions = {p: installed_version(p) for p in ("spacy", "sentence-transformers", "torch")}
    return print_checks(validate_resources(ctx.resources, ctx.data_root, versions))


# --- interventions and features -----------------------------------------------------


def _show(result: Any, root: Path) -> None:
    try:
        shown = result.directory.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        shown = result.directory.as_posix()
    print(f"{result.status}: {shown}")
    print(f"content_hash: {result.manifest['content_hash']}")


def _interventions_generate(args: argparse.Namespace) -> int:
    from cqdp.phase2.stages import run_generate

    ctx = _context(args)
    result = run_generate(ctx, args.sample)
    _show(result, ctx.root)
    for op, c in result.manifest["deterministic"]["counts"]["by_operator"].items():
        print(
            f"{op}: {c['eligible']}/{c['source_items']} eligible, "
            f"{c['semantic_checks_passed']} passed semantic checks"
        )
    return EXIT_OK


def _features_extract(args: argparse.Namespace) -> int:
    from cqdp.phase2.stages import run_features

    ctx = _context(args)
    result = run_features(ctx, args.sample)
    _show(result, ctx.root)
    counts = result.manifest["deterministic"]["counts"]
    print(f"queries: {counts['queries']}; lineage rows: {counts['lineage_rows']}")
    return EXIT_OK


def _interventions_validate(args: argparse.Namespace) -> int:
    from cqdp.phase2.stages import run_validate

    ctx = _context(args)
    result = run_validate(ctx, args.sample)
    _show(result, ctx.root)
    for op, c in result.manifest["deterministic"]["counts"].items():
        print(
            f"{op}: {c['automated_checks_passed']} automated-pass, "
            f"{c['automated_checks_failed']} automated-fail, 0 human-validated"
        )
    return EXIT_OK


def _features_validate(args: argparse.Namespace) -> int:
    from cqdp.phase2.verify import verify_features

    ctx = _context(args)
    return print_checks(verify_features(ctx, args.sample))


def _interventions_report(args: argparse.Namespace) -> int:
    from cqdp.phase2.report import write_reports

    ctx = _context(args)
    directory, status = write_reports(ctx, args.sample)
    print(f"{status}: {directory.as_posix()}")
    return EXIT_OK


def _interventions_usable(args: argparse.Namespace) -> int:
    import json

    from cqdp.phase2.usable import ANALYSIS_ROLES, describe, load_usable

    ctx = _context(args)
    summary = {name: describe(load_usable(ctx, args.sample, name)) for name in ANALYSIS_ROLES}  # type: ignore[arg-type]
    print(json.dumps(summary, indent=2, sort_keys=True))
    return EXIT_OK


# --- embeddings ---------------------------------------------------------------------


def _encoder(ctx: Any) -> Any:
    from cqdp.embeddings.encoder import SentenceTransformerEncoder
    from cqdp.phase2.context import installed_version
    from cqdp.resources.store import verify_sentence_encoder

    model_dir = verify_sentence_encoder(ctx.resources.sentence_encoder, ctx.data_root)
    versions = {
        p: installed_version(p)
        for p in ("torch", "transformers", "sentence-transformers", "tokenizers")
    }
    return SentenceTransformerEncoder(model_dir, ctx.resources.sentence_encoder, versions)


def _embeddings_encode(args: argparse.Namespace) -> int:
    from cqdp.phase2.embed import run_encode

    ctx = _context(args)
    directory, manifest, status = run_encode(ctx, args.sample, _encoder(ctx))
    print(f"{status}: {directory.as_posix()}")
    counts = manifest["deterministic"]["counts"]
    print(f"queries: {counts['queries']}; truncated: {counts['truncated']}")
    return EXIT_OK


def _embeddings_validate(args: argparse.Namespace) -> int:
    from cqdp.phase2.embed import validate_embeddings

    ctx = _context(args)
    return print_checks(validate_embeddings(ctx, args.sample, _encoder(ctx)))


# --- audit --------------------------------------------------------------------------


def _plan(args: argparse.Namespace) -> Any:
    from cqdp.audit.core import load_audit_plan

    return load_audit_plan(args.audit_config)


def _audit_export(args: argparse.Namespace) -> int:
    from cqdp.phase2.audit_stage import run_export

    ctx = _context(args)
    directory, manifest, status = run_export(ctx, args.sample, _plan(args))
    print(f"{status}: {directory.as_posix()}")
    for name, s in manifest["deterministic"]["strata"].items():
        print(
            f"{name}: {s['sampled']}/{s['available']} sampled, {s['dual']} dual, "
            f"{s['leakage_groups']} leakage groups"
        )
    print(f"leakage adjudication rows: {manifest['deterministic']['leakage_sheet_rows']}")
    print("decision columns are empty; no human decision exists until a sheet is imported")
    return EXIT_OK


def _audit_import(args: argparse.Namespace) -> int:
    from cqdp.phase2.audit_stage import run_import

    ctx = _context(args)
    directory, imported, blank, status = run_import(
        ctx,
        args.sample,
        _plan(args),
        args.sheet,
        args.reviewer_id,
        args.role,
        args.attest_human_review,
    )
    print(f"{status}: {directory.as_posix()}")
    print(f"rows imported: {imported}; blank rows skipped: {blank}")
    return EXIT_OK


def _audit_report(args: argparse.Namespace) -> int:
    from cqdp.phase2.audit_stage import write_audit_report

    ctx = _context(args)
    directory, report, status = write_audit_report(ctx, args.sample, _plan(args))
    print(f"{status}: {directory.as_posix()}")
    print(
        f"annotated rows: {report['annotated_rows']}; reviewers: {report['reviewers']}; "
        f"adjudication queue: {report['adjudication_queue']}"
    )
    print(f"human states: {report['human_states']}")
    return EXIT_OK


def add_phase2_commands(commands: Any) -> None:
    _register(
        commands,
        "resources",
        "Phase 2 model resources: fetch (network) and validate",
        [
            (
                "fetch",
                "download and verify the pinned spaCy model and sentence encoder (network)",
                _resources_fetch,
                False,
            ),
            (
                "validate",
                "re-verify every resource checksum and the installed libraries (offline)",
                _resources_validate,
                False,
            ),
        ],
    )
    _register(
        commands,
        "features",
        "Phase 2A explicit query features (needs the nlp extra)",
        [
            (
                "extract",
                "extract registry features for the sample's original and variant queries",
                _features_extract,
                True,
            ),
            (
                "validate",
                "verify the feature artifact, recompute a sample and check separation",
                _features_validate,
                True,
            ),
            (
                "report",
                "write the text-free Phase 2 report bundle (same as interventions report)",
                _interventions_report,
                True,
            ),
        ],
    )
    _register(
        commands,
        "interventions",
        "Phase 2B controlled query interventions (nlp extra)",
        [
            (
                "generate",
                "apply every approved operator once per training item, with semantic checks",
                _interventions_generate,
                True,
            ),
            (
                "validate",
                "manipulation checks and answer-leakage audit; final automated status",
                _interventions_validate,
                True,
            ),
            ("report", "write the text-free Phase 2 report bundle", _interventions_report, True),
            (
                "usable",
                "print the governed, usable variant counts per analysis (writes nothing)",
                _interventions_usable,
                True,
            ),
        ],
    )
    _register(
        commands,
        "embeddings",
        "Phase 2C frozen sentence embeddings (needs CPU torch and sentence-transformers)",
        [
            (
                "encode",
                "encode the sample's queries with the pinned frozen encoder (offline, CPU)",
                _embeddings_encode,
                True,
            ),
            (
                "validate",
                "verify shape, finiteness, normalisation and repeatability",
                _embeddings_validate,
                True,
            ),
        ],
    )
    _register(
        commands,
        "audit",
        "Phase 2 human audit: export sheets, import decisions, report",
        [
            (
                "export",
                "draw the deterministic audit sample and write blind review sheets",
                _audit_export,
                True,
            ),
            (
                "import",
                "validate and import one completed sheet (human decisions only)",
                _audit_import,
                True,
            ),
            (
                "report",
                "resolve imported decisions; agreement and acceptance estimates",
                _audit_report,
                True,
            ),
        ],
    )


def run_phase2_command(args: argparse.Namespace) -> int:
    action = getattr(args, f"{args.command}_command")
    try:
        return _HANDLERS[(args.command, action)](args)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except _UNAVAILABLE as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except _FAILURES as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAILED


PHASE2_GROUPS = ("resources", "features", "interventions", "embeddings", "audit")
