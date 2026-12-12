"""Command-line interface.

Only implemented commands are registered. Exit codes: 0 success, 1 a data
pipeline step or validation failed, 2 invalid input (bad arguments or an
invalid configuration).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from cqdp import __version__
from cqdp.api.commands import STUDIO_GROUPS, add_studio_commands, run_studio_command
from cqdp.config import ConfigError, config_hash, load_config
from cqdp.data.commands import add_data_commands, run_data_command
from cqdp.envinfo import collect_environment
from cqdp.evaluation.commands import PHASE4_GROUPS, add_phase4_commands, run_phase4_command
from cqdp.inference.commands import PHASE3_GROUPS, add_phase3_commands, run_phase3_command
from cqdp.phase2.commands import PHASE2_GROUPS, add_phase2_commands, run_phase2_command

EXIT_OK = 0
EXIT_INVALID_INPUT = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cqdp",
        description=(
            "CQDP research pipeline: configuration validation, environment reporting, "
            "the Phase 1 dataset pipeline, the Phase 2 training-only intervention "
            "and feature pipeline, the Phase 3 frozen-LLM inference engine and the Phase 4 "
            "evaluation."
        ),
    )
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    commands.add_parser("version", help="print the installed cqdp version")

    env = commands.add_parser("env", help="print a privacy-safe environment report as JSON")
    env.add_argument(
        "--probe-gpu",
        action="store_true",
        help="also query nvidia-smi for GPU name, memory and driver version",
    )

    config = commands.add_parser("config", help="validate or hash a configuration file")
    actions = config.add_subparsers(dest="config_command", metavar="ACTION", required=True)
    validate = actions.add_parser(
        "validate", help="validate a YAML configuration and print its hash"
    )
    validate.add_argument("path", type=Path, help="path to a YAML configuration file")
    hash_ = actions.add_parser("hash", help="print only the canonical SHA-256 configuration hash")
    hash_.add_argument("path", type=Path, help="path to a YAML configuration file")

    add_data_commands(commands)
    add_phase2_commands(commands)
    add_phase3_commands(commands)
    add_phase4_commands(commands)
    add_studio_commands(commands)
    return parser


def _run_config(args: argparse.Namespace) -> int:
    path: Path = args.path
    try:
        config = load_config(path)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INVALID_INPUT
    digest = config_hash(config)
    if args.config_command == "validate":
        print(f"valid: {path.as_posix()}")
        print(f"config_hash: {digest}")
    else:
        print(digest)
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    if args.command == "version":
        print(__version__)
        return EXIT_OK
    if args.command == "env":
        report = collect_environment(probe_gpu=args.probe_gpu)
        print(json.dumps(report, indent=2, sort_keys=True))
        return EXIT_OK
    if args.command == "data":
        return run_data_command(args)
    if args.command in PHASE2_GROUPS:
        return run_phase2_command(args)
    if args.command in PHASE3_GROUPS:
        return run_phase3_command(args)
    if args.command in PHASE4_GROUPS:
        return run_phase4_command(args)
    if args.command in STUDIO_GROUPS:
        return run_studio_command(args)
    return _run_config(args)
