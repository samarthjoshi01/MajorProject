"""The Phase 3 command groups: ``models``, ``decoding`` and ``inference``.

Generation runs read original questions from the approved training partition
only; there is no option to select another partition. ``models fetch`` is the
only command that uses the network, and only for models whose configuration
approves the download. Exit codes: 0 success, 1 a run or check failed or is
incomplete, 2 invalid input, configuration or a missing dependency or resource,
130 interrupted (the run can be resumed).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cqdp.config import ConfigError, load_config, resolve_runtime_paths
from cqdp.data.artifacts import ArtifactError
from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
from cqdp.data.fetch import FetchError
from cqdp.data.leakage import Check
from cqdp.inference.config import (
    DEFAULT_CORE_ACTIONS,
    DEFAULT_EXTENDED_ACTIONS,
    DEFAULT_PROMPT,
    DEFAULT_SMOKE_EXPERIMENT,
    DEFAULT_SMOKE_MODEL,
    ExperimentConfig,
    load_action_space,
    load_experiment,
    load_model_spec,
    load_prompt,
)
from cqdp.inference.decoding import DecodingConfigError, expected_processors, explicit_parameters
from cqdp.inference.prompting import PromptError
from cqdp.interventions.pipeline import HeldOutAccessError
from cqdp.resources.store import ResourceError

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INVALID_INPUT = 2
EXIT_INTERRUPTED = 130
PHASE3_GROUPS = ("models", "decoding", "inference")

Handler = Callable[[argparse.Namespace], int]
_HANDLERS: dict[tuple[str, str], Handler] = {}


def _root() -> Path:
    return Path.cwd()


def _resolve(path: Path | str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else _root() / p


def _data_root(args: argparse.Namespace) -> Path:
    return resolve_runtime_paths(load_config(args.project_config), _root()).data_root


def _print_checks(checks: list[Check]) -> int:
    for check in checks:
        print(f"{'PASS' if check.passed else 'FAIL'} {check.name}: {check.detail}")
    passed = sum(c.passed for c in checks)
    print(f"{passed}/{len(checks)} checks passed")
    return EXIT_OK if passed == len(checks) else EXIT_FAILED


def _versions() -> dict[str, str | None]:
    from cqdp.phase2.context import installed_version

    return {p: installed_version(p) for p in ("torch", "transformers", "tokenizers", "safetensors")}


# --- models ---------------------------------------------------------------------------


def _models_list(args: argparse.Namespace) -> int:
    from cqdp.inference.models import describe_spec

    for path in sorted(_resolve("configs/models").glob("*.yaml")):
        print(
            json.dumps(
                {
                    "config": path.relative_to(_root()).as_posix(),
                    **describe_spec(load_model_spec(path)),
                },
                sort_keys=True,
            )
        )
    return EXIT_OK


def _models_fetch(args: argparse.Namespace) -> int:
    from cqdp.inference.models import fetch_model

    spec = load_model_spec(args.model_spec)
    outcome = fetch_model(spec, _data_root(args))
    print(
        f"{outcome.status}: {outcome.directory.as_posix()} "
        f"({outcome.files} files, {outcome.bytes} bytes)"
    )
    return EXIT_OK


def _models_validate(args: argparse.Namespace) -> int:
    from cqdp.inference.models import validate_model_resources

    spec = load_model_spec(args.model_spec)
    data_root = _data_root(args)
    checks = validate_model_resources(spec, data_root, _versions())
    if args.load and all(c.passed for c in checks):
        from cqdp.inference.transformers_backend import TransformersBackend

        backend = TransformersBackend.from_spec(
            spec, data_root, device=args.device, dtype=args.dtype
        )
        model = backend.model
        frozen = not any(p.requires_grad for p in model.parameters())
        checks.append(
            Check(
                "model_loads_offline", True, f"{spec.facts.architecture} in {backend.load_s:.1f} s"
            )
        )
        checks.append(
            Check("model_frozen_eval", frozen and not model.training, "eval mode, no gradients")
        )
        checks.append(Check("native_chat_template", True, backend.chat_template_sha256[:16]))
    return _print_checks(checks)


def _models_estimate(args: argparse.Namespace) -> int:
    from cqdp.inference.models import estimate_memory

    spec = load_model_spec(args.model_spec)
    for precision in ("float32", "bfloat16", "float16", "int8", "int4"):
        print(json.dumps(estimate_memory(spec, precision, args.context_tokens), sort_keys=True))
    return EXIT_OK


# --- decoding -------------------------------------------------------------------------


def _decoding_list(args: argparse.Namespace) -> int:
    space = load_action_space(args.core_actions, args.extended_actions)
    for action_id in space.ids:
        action = space[action_id]
        base = space.base_of(action_id)
        row: dict[str, Any] = {"space": space.space_of(action_id), **action.model_dump(mode="json")}
        row["explicit_parameters"] = explicit_parameters(base, args.max_new_tokens)
        row["expected_processors"] = expected_processors(row["explicit_parameters"])
        print(json.dumps(row, sort_keys=True))
    return EXIT_OK


def _decoding_validate(args: argparse.Namespace) -> int:
    space = load_action_space(args.core_actions, args.extended_actions)
    checks = [
        Check("action_space_valid", True, f"{len(space.ids)} actions: {', '.join(space.ids)}")
    ]
    if args.model_spec is not None:
        from cqdp.inference.transformers_backend import TransformersBackend

        spec = load_model_spec(args.model_spec)
        backend = TransformersBackend.from_spec(
            spec, _data_root(args), device=args.device, dtype=args.dtype
        )
        for action in space.core.actions:
            params = explicit_parameters(action, args.max_new_tokens)
            try:
                result = backend.verify_decoding(params, 32)
                checks.append(
                    Check(
                        f"effective_{action.action_id}", True, f"processors {result['processors']}"
                    )
                )
            except DecodingConfigError as exc:
                checks.append(Check(f"effective_{action.action_id}", False, str(exc)))
    return _print_checks(checks)


# --- inference ------------------------------------------------------------------------


class _Run:
    """Everything one run command needs, built from the experiment configuration."""

    def __init__(self, args: argparse.Namespace, *, need_backend: bool = True) -> None:
        from cqdp.inference.caching import GenerationCache
        from cqdp.inference.queries import DatasetHandle, select_original_queries
        from cqdp.inference.runner import plan_run, run_dir_for

        self.args = args
        self.experiment: ExperimentConfig = load_experiment(args.experiment)
        exp = self.experiment
        self.spec = load_model_spec(_resolve(exp.model_spec))
        self.template = load_prompt(_resolve(exp.prompt))
        self.space = load_action_space(
            _resolve(exp.core_actions),
            None if exp.extended_actions is None else _resolve(exp.extended_actions),
        )
        self.data_root = _data_root(args)
        handle = DatasetHandle.from_configs(
            args.project_config, args.data_config, args.split_config, _root()
        )
        items = handle.training_items()
        self.training_ids = {i.record.item_id for i in items}
        self.queries = select_original_queries(
            items, exp.selection, handle.global_seed, handle.build_dir.name, handle.split_dir.name
        )
        from cqdp.inference.transformers_backend import TransformersBackend

        self.backend = TransformersBackend.from_spec(
            self.spec,
            self.data_root,
            device=exp.execution.device,
            dtype=exp.execution.dtype,
            num_threads=exp.execution.num_threads,
        )
        self.plan = plan_run(
            exp,
            self.queries,
            self.space,
            self.template,
            self.backend,
            global_seed=handle.global_seed,
            source_checksums=handle.source_checksums(),
        )
        self.cache = GenerationCache(self.data_root / "generations" / "cache")
        self.run_dir = run_dir_for(self.data_root / "runs" / "phase3", self.plan)


def _execute(args: argparse.Namespace, *, resume: bool) -> int:
    from cqdp.inference.runner import execute_plan, finalize_run, run_status, state_dir_for

    run = _Run(args)
    state_dir = state_dir_for(run.run_dir)
    print(json.dumps(run.plan.summary(), sort_keys=True))
    if run.run_dir.exists():
        finalize_run(run.plan, run.cache, run.run_dir, _root())
        print(f"complete (unchanged): {run.run_dir.as_posix()}")
        return EXIT_OK
    if resume and not state_dir.is_dir():
        print("error: no interrupted run to resume; use `cqdp inference run`", file=sys.stderr)
        return EXIT_INVALID_INPUT
    try:
        summary = execute_plan(
            run.plan,
            run.backend,
            run.cache,
            state_dir,
            max_executions=args.max_executions,
            retry_failed=args.retry_failed,
            progress=lambda m: print(m, flush=True),
        )
    except KeyboardInterrupt:
        status = run_status(run.plan, run.cache, state_dir)
        print(
            f"interrupted; state saved. {status}. Resume with `cqdp inference resume`.",
            file=sys.stderr,
        )
        return EXIT_INTERRUPTED
    print(json.dumps({"session": summary.as_dict()}, sort_keys=True))
    status = run_status(run.plan, run.cache, state_dir)
    print(json.dumps({"status": status}, sort_keys=True))
    if status["missing"]:
        print(
            f"partial: {status['missing']} generations remain; resume with `cqdp inference resume`"
        )
        return EXIT_FAILED
    try:
        _, written = finalize_run(
            run.plan, run.cache, run.run_dir, _root(), allow_failures=args.allow_failures
        )
    except ArtifactError as exc:
        print(f"not finalised: {exc}", file=sys.stderr)
        return EXIT_FAILED
    print(f"{written}: {run.run_dir.as_posix()}")
    return EXIT_OK


def _inference_run(args: argparse.Namespace) -> int:
    return _execute(args, resume=False)


def _inference_resume(args: argparse.Namespace) -> int:
    return _execute(args, resume=True)


def _inference_status(args: argparse.Namespace) -> int:
    from cqdp.inference.runner import run_status, state_dir_for

    run = _Run(args)
    status = run_status(run.plan, run.cache, state_dir_for(run.run_dir))
    print(
        json.dumps(
            {
                **run.plan.summary(),
                **status,
                "finalized": run.run_dir.exists(),
                "run_dir": run.run_dir.as_posix(),
            },
            sort_keys=True,
        )
    )
    return EXIT_OK


def _inference_validate(args: argparse.Namespace) -> int:
    from cqdp.inference.validation import validate_run

    run = _Run(args)
    checks = validate_run(run.run_dir, training_item_ids=run.training_ids, space=run.space)
    valid, problems = run.cache.scan()
    checks.append(
        Check(
            "cache_entries_intact",
            not problems,
            f"{valid} entries verified; {len(problems)} problems",
        )
    )
    return _print_checks(checks)


def _inference_report(args: argparse.Namespace) -> int:
    from cqdp.inference.reporting import write_report

    run = _Run(args)
    directory, status, _ = write_report(run.run_dir, run.data_root / "manifests" / "phase3")
    print(f"{status}: {directory.as_posix()}")
    print((directory / "run_report.md").read_text(encoding="utf-8"))
    return EXIT_OK


def _inference_reproduce(args: argparse.Namespace) -> int:
    from cqdp.data.artifacts import write_artifact
    from cqdp.hashing import canonical_json
    from cqdp.inference.runner import load_run, reproduce

    run = _Run(args)
    _, records, _, _ = load_run(run.run_dir)
    result = reproduce(run.plan, records, run.backend, args.count)
    directory = run.run_dir.parent / "reproducibility" / f"{run.plan.run_id}-n{args.count}"
    if directory.exists():
        import shutil

        shutil.rmtree(directory)
    write_artifact(
        directory,
        "generation_reproducibility",
        f"repro_{run.plan.run_id}",
        {"reproducibility.json": canonical_json(result).encode() + b"\n"},
        {"run_id": run.plan.run_id},
        {},
    )
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, sort_keys=True))
    print(f"written: {directory.as_posix()}")
    return EXIT_OK


def _inference_generate(args: argparse.Namespace) -> int:
    from cqdp.inference.engine import InferenceEngine
    from cqdp.inference.transformers_backend import TransformersBackend

    spec = load_model_spec(args.model_spec)
    space = load_action_space(args.core_actions, args.extended_actions)
    backend = TransformersBackend.from_spec(
        spec, _data_root(args), device=args.device, dtype=args.dtype
    )
    engine = InferenceEngine(
        backend,
        space,
        load_prompt(args.prompt),
        global_seed=load_config(args.project_config).seed,
        max_new_tokens=args.max_new_tokens,
    )
    answer = engine.answer(args.question, args.action)
    print(json.dumps(answer.as_dict(), indent=2, sort_keys=True, ensure_ascii=False))
    return EXIT_OK


# --- registration ---------------------------------------------------------------------


def _project(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--project-config", type=Path, default=DEFAULT_PROJECT_CONFIG, help="project configuration"
    )


def _dataset(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data-config",
        type=Path,
        default=DEFAULT_DATA_CONFIG,
        help="Phase 1 dataset configuration",
    )
    parser.add_argument(
        "--split-config",
        type=Path,
        default=DEFAULT_SPLIT_CONFIG,
        help="Phase 1 split configuration",
    )


def _model(
    parser: argparse.ArgumentParser,
    *,
    required: bool = False,
    default: Path | None = DEFAULT_SMOKE_MODEL,
) -> None:
    parser.add_argument(
        "--model-spec",
        type=Path,
        default=None if required else default,
        required=required,
        help=f"pinned model configuration (default: {default.as_posix() if default else 'none'})",
    )


def _execution(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--device", choices=("cpu", "cuda"), default="cpu", help="execution device (default: cpu)"
    )
    parser.add_argument(
        "--dtype",
        choices=("float32", "bfloat16", "float16"),
        default="float32",
        help="numerical precision (default: float32); no quantisation",
    )


def _actions(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--core-actions", type=Path, default=DEFAULT_CORE_ACTIONS, help="core action space"
    )
    parser.add_argument(
        "--extended-actions",
        type=Path,
        default=DEFAULT_EXTENDED_ACTIONS,
        help="extended action space",
    )
    parser.add_argument(
        "--max-new-tokens", type=int, default=128, help="output token budget (default: 128)"
    )


def add_phase3_commands(commands: Any) -> None:
    models = commands.add_parser(
        "models",
        help="Phase 3 pinned generative models",
        description="Phase 3 pinned generative models",
    )
    sub = models.add_subparsers(dest="models_command", metavar="ACTION", required=True)
    p = sub.add_parser("list", help="list the pinned model configurations and their status")
    _project(p)
    _HANDLERS[("models", "list")] = _models_list
    p = sub.add_parser(
        "fetch", help="download a model whose download is approved (size and SHA-256 verified)"
    )
    _project(p)
    _model(p)
    _HANDLERS[("models", "fetch")] = _models_fetch
    p = sub.add_parser(
        "validate", help="offline checksum and configuration check of a fetched model"
    )
    _project(p)
    _model(p)
    _execution(p)
    p.add_argument(
        "--load", action="store_true", help="also load the model offline and check it is frozen"
    )
    _HANDLERS[("models", "validate")] = _models_validate
    p = sub.add_parser(
        "estimate", help="theoretical memory estimates per precision (not measurements)"
    )
    _project(p)
    _model(p)
    p.add_argument(
        "--context-tokens", type=int, default=512, help="prompt plus output tokens (default: 512)"
    )
    _HANDLERS[("models", "estimate")] = _models_estimate

    decoding = commands.add_parser(
        "decoding",
        help="Phase 3 decoding action spaces",
        description="Phase 3 decoding action spaces",
    )
    sub = decoding.add_subparsers(dest="decoding_command", metavar="ACTION", required=True)
    p = sub.add_parser("list", help="list actions with their explicit generation parameters")
    _project(p)
    _actions(p)
    _HANDLERS[("decoding", "list")] = _decoding_list
    p = sub.add_parser(
        "validate",
        help="validate the action spaces; with --model-spec, verify the effective "
        "Transformers processors",
    )
    _project(p)
    _actions(p)
    _model(p, default=None)
    _execution(p)
    _HANDLERS[("decoding", "validate")] = _decoding_validate

    inference = commands.add_parser(
        "inference",
        help="Phase 3 generation runs on original training questions (inference extra)",
        description="Phase 3 generation runs on original training questions only; no evaluation",
    )
    sub = inference.add_subparsers(dest="inference_command", metavar="ACTION", required=True)
    for name, text, handler in (
        (
            "run",
            "plan and execute an experiment (cached draws are skipped), then finalise it",
            _inference_run,
        ),
        ("resume", "continue an interrupted or partial run", _inference_resume),
        ("status", "show planned, completed, failed and missing generations", _inference_status),
        ("validate", "verify a finalised run and the cache", _inference_validate),
        ("report", "write the text-free engineering report of a finalised run", _inference_report),
        (
            "reproduce",
            "re-execute a deterministic subset without the cache and compare outputs",
            _inference_reproduce,
        ),
    ):
        p = sub.add_parser(name, help=text, description=text)
        _project(p)
        _dataset(p)
        p.add_argument(
            "--experiment",
            type=Path,
            default=DEFAULT_SMOKE_EXPERIMENT,
            help=f"experiment configuration (default: {DEFAULT_SMOKE_EXPERIMENT.as_posix()})",
        )
        if name in ("run", "resume"):
            p.add_argument(
                "--max-executions",
                type=int,
                default=None,
                help="stop after this many new generations (controlled partial run)",
            )
            p.add_argument(
                "--retry-failed", action="store_true", help="retry generations recorded as failed"
            )
            p.add_argument(
                "--allow-failures",
                action="store_true",
                help="finalise even if some generations failed",
            )
        if name == "reproduce":
            p.add_argument(
                "--count",
                type=int,
                default=20,
                help="number of stored generations to re-execute (default: 20)",
            )
        _HANDLERS[("inference", name)] = handler
    p = sub.add_parser(
        "generate", help="answer one ad hoc question with one action; not stored, not evaluated"
    )
    _project(p)
    _model(p)
    _execution(p)
    _actions(p)
    p.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT, help="prompt template")
    p.add_argument("--action", default="A01", help="action ID (default: A01)")
    p.add_argument("--question", required=True, help="the question to answer")
    _HANDLERS[("inference", "generate")] = _inference_generate


def run_phase3_command(args: argparse.Namespace) -> int:
    group = args.command
    handler = _HANDLERS[(group, getattr(args, f"{group}_command"))]
    try:
        return handler(args)
    except (
        ConfigError,
        ValueError,
        PromptError,
        ResourceError,
        ImportError,
        HeldOutAccessError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    except (ArtifactError, FetchError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_FAILED
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
