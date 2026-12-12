"""The Phase 4 command group ``evaluation``: run, validate, report, compare.

Evaluation reads finalised Phase 3 runs and training references only; it
never generates and never modifies a run. Everything runs offline. Exit codes:
0 success, 1 a check failed or an artifact is missing, 2 invalid input or a
missing dependency or resource.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cqdp.config import ConfigError
from cqdp.data.artifacts import ArtifactError
from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
from cqdp.evaluation.config import DEFAULT_EVALUATION_CONFIG, load_judge_set
from cqdp.resources.config import DEFAULT_RESOURCES_CONFIG

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID_INPUT = 2
PHASE4_GROUPS = ("evaluation",)

Handler = Callable[[argparse.Namespace], int]
_HANDLERS: dict[str, Handler] = {}


def _context(args: argparse.Namespace) -> Any:
    from cqdp.evaluation.api import EvaluationContext

    return EvaluationContext.from_configs(
        Path.cwd(),
        project_config=args.project_config,
        data_config=args.data_config,
        split_config=args.split_config,
        evaluation_config=args.evaluation_config,
    )


def _encoder(args: argparse.Namespace, ctx: Any) -> Any:
    if ctx.config.semantic is None and not ctx.config.aggregation_variants:
        return None
    from cqdp.embeddings.encoder import SentenceTransformerEncoder
    from cqdp.phase2.context import installed_version
    from cqdp.resources.config import load_resources_config
    from cqdp.resources.store import verify_sentence_encoder

    resources = load_resources_config(args.resources_config)
    model_dir = verify_sentence_encoder(resources.sentence_encoder, ctx.data_root)
    versions = {
        p: installed_version(p)
        for p in ("torch", "transformers", "sentence-transformers", "tokenizers")
    }
    return SentenceTransformerEncoder(model_dir, resources.sentence_encoder, versions)


def _print_checks(checks: list[Any]) -> int:
    for check in checks:
        print(f"{'PASS' if check.passed else 'FAIL'} {check.name}: {check.detail}")
    passed = sum(c.passed for c in checks)
    print(f"{passed}/{len(checks)} checks passed")
    return EXIT_OK if passed == len(checks) else EXIT_FAILED


def _run(args: argparse.Namespace) -> int:
    import time

    from cqdp.evaluation.pipeline import evaluate_run, find_run

    ctx = _context(args)
    if ctx.config.judge.enabled:
        load_judge_set(Path(ctx.config.judge.config))
        print(
            "error: the configuration enables a judge; no judge is approved or implemented "
            "for execution in Phase 4",
            file=sys.stderr,
        )
        return EXIT_INVALID_INPUT
    run_dir = find_run(ctx.data_root, args.run)
    start = time.perf_counter()
    encoder = _encoder(args, ctx)
    load_s = time.perf_counter() - start
    result = evaluate_run(
        run_dir,
        ctx.references,
        ctx.config,
        ctx.rubric,
        data_root=ctx.data_root,
        project_root=Path.cwd(),
        encoder=encoder,
        training_item_ids=ctx.training_item_ids,
    )
    print(
        json.dumps(
            {
                "evaluation_id": result.evaluation_id,
                "run_id": result.run_id,
                "records": len(result.records),
                "variants": len(result.variants),
                "encoder_load_s": round(load_s, 3),
                "status": result.status,
            },
            sort_keys=True,
        )
    )
    print(f"{result.status}: {result.directory}")
    return EXIT_OK


def _validate(args: argparse.Namespace) -> int:
    from cqdp.evaluation.pipeline import find_evaluation, find_run
    from cqdp.evaluation.validation import validate_evaluation

    ctx = _context(args)
    directory = find_evaluation(ctx.data_root, args.evaluation)
    run_dir = find_run(ctx.data_root, directory.parent.name)
    checks = validate_evaluation(
        directory,
        run_dir,
        ctx.references,
        ctx.config,
        ctx.rubric,
        training_item_ids=ctx.training_item_ids,
    )
    judges = load_judge_set(Path(ctx.config.judge.config))
    from cqdp.data.leakage import Check

    checks.append(
        Check(
            "judge_configuration",
            not ctx.config.judge.enabled or judges.download_approved,
            f"{judges.judge_set_id} v{judges.version}: download approved "
            f"{judges.download_approved}, enabled {ctx.config.judge.enabled}",
        )
    )
    return _print_checks(checks)


def _report(args: argparse.Namespace) -> int:
    from cqdp.evaluation.api import action_summary
    from cqdp.evaluation.reporting import write_report

    ctx = _context(args)
    report = action_summary(ctx, args.evaluation, args.baseline)
    out_root = args.out if args.out is not None else ctx.data_root / "manifests" / "phase4"
    directory, status = write_report(report, out_root)
    print(f"{status}: {directory}")
    return EXIT_OK


def _compare(args: argparse.Namespace) -> int:
    from cqdp.evaluation.metrics import compare
    from cqdp.evaluation.pipeline import find_evaluation, load_evaluation

    ctx = _context(args)
    _, records, _ = load_evaluation(find_evaluation(ctx.data_root, args.evaluation))
    if args.actions:
        keep = set(args.actions) | {args.baseline}
        records = [r for r in records if r.subject.action_key in keep]
    result = compare(records, args.baseline, ctx.config.uncertainty, ctx.global_seed)
    print(json.dumps(result, indent=1, sort_keys=True))
    return EXIT_OK


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project-config", type=Path, default=DEFAULT_PROJECT_CONFIG)
    parser.add_argument("--data-config", type=Path, default=DEFAULT_DATA_CONFIG)
    parser.add_argument("--split-config", type=Path, default=DEFAULT_SPLIT_CONFIG)
    parser.add_argument(
        "--evaluation-config",
        type=Path,
        default=DEFAULT_EVALUATION_CONFIG,
        help=f"evaluation configuration (default: {DEFAULT_EVALUATION_CONFIG.as_posix()})",
    )


def add_phase4_commands(commands: Any) -> None:
    group = commands.add_parser(
        "evaluation",
        help="Phase 4 evaluation of finalised generation runs (training references only)",
        description="Phase 4 evaluation of finalised generation runs (training references only)",
    )
    sub = group.add_subparsers(dest="evaluation_command", metavar="ACTION", required=True)
    p = sub.add_parser("run", help="evaluate a finalised run (never reruns inference)")
    _common(p)
    p.add_argument("--run", required=True, help="run ID (run_...) under the data root")
    p.add_argument("--resources-config", type=Path, default=DEFAULT_RESOURCES_CONFIG)
    _HANDLERS["run"] = _run
    p = sub.add_parser("validate", help="integrity, join, O19, denominator and provenance checks")
    _common(p)
    p.add_argument("--evaluation", required=True, help="evaluation ID (eva_...)")
    _HANDLERS["validate"] = _validate
    p = sub.add_parser("report", help="write the text-free action-wise report bundle")
    _common(p)
    p.add_argument("--evaluation", required=True, help="evaluation ID (eva_...)")
    p.add_argument("--baseline", default="A01", help="paired-comparison baseline (default A01)")
    p.add_argument("--out", type=Path, default=None, help="output root (default: data root)")
    _HANDLERS["report"] = _report
    p = sub.add_parser(
        "compare", help="paired action differences on identical cluster resamples (descriptive)"
    )
    _common(p)
    p.add_argument("--evaluation", required=True, help="evaluation ID (eva_...)")
    p.add_argument("--baseline", default="A01", help="baseline action key (default A01)")
    p.add_argument("--actions", nargs="*", default=None, help="restrict to these action keys")
    _HANDLERS["compare"] = _compare


def run_phase4_command(args: argparse.Namespace) -> int:
    handler = _HANDLERS[args.evaluation_command]
    try:
        return handler(args)
    except (ConfigError, ValueError, ImportError, PermissionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except ArtifactError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_FAILED
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
