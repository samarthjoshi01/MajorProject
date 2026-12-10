from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from cqdp import __version__
from cqdp.cli import EXIT_INVALID_INPUT, EXIT_OK, main

BASE_CONFIG_HASH = "c7e5ba3c47e142bc620ce3f9c835b64d372629f6ad568d75fa9537449976ce8f"


@pytest.mark.parametrize(
    "argv",
    [
        ["--help"],
        ["version", "--help"],
        ["env", "--help"],
        ["config", "--help"],
        ["config", "validate", "--help"],
        ["config", "hash", "--help"],
        ["data", "--help"],
        ["data", "fetch", "--help"],
        ["data", "build", "--help"],
        ["data", "split", "--help"],
        ["data", "validate", "--help"],
        ["data", "report", "--help"],
    ],
)
def test_help_exits_zero(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(argv)
    assert excinfo.value.code == 0
    assert "usage: cqdp" in capsys.readouterr().out


def test_top_level_help_lists_only_implemented_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    # Phase 2 legitimately adds resources, features, interventions, embeddings and audit.
    for command in (
        "version",
        "env",
        "config",
        "data",
        "resources",
        "features",
        "interventions",
        "embeddings",
        "audit",
    ):
        assert command in out
    for future in ("evaluate", "variants", "policy", "decode", "sweep", "surrogate", "controller"):
        assert future not in out


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["unknown"],
        ["config"],
        ["config", "validate"],
        ["data"],
        ["data", "variants"],
        ["interventions"],
        ["audit", "approve"],
        ["features", "extract", "--sample", "test"],
        ["interventions", "generate", "--allow-final-test"],
    ],
)
def test_usage_errors_exit_two(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(argv)
    assert excinfo.value.code == 2
    assert "usage: cqdp" in capsys.readouterr().err


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == EXIT_OK
    assert capsys.readouterr().out.strip() == __version__


def test_env_prints_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["env"]) == EXIT_OK
    report = json.loads(capsys.readouterr().out)
    assert report["report_schema"] == "cqdp-env-v1"
    assert report["gpu"] == {"probed": False}


def test_config_validate_and_hash(project_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = project_root / "configs" / "base.yaml"
    assert main(["config", "validate", str(config)]) == EXIT_OK
    out = capsys.readouterr().out
    assert out.startswith("valid: ")
    assert f"config_hash: {BASE_CONFIG_HASH}" in out
    assert main(["config", "hash", str(config)]) == EXIT_OK
    assert capsys.readouterr().out.strip() == BASE_CONFIG_HASH


@pytest.mark.parametrize("action", ["validate", "hash"])
def test_invalid_config_exits_two(
    action: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: 1\nproject_name: cqdp\nseed: -5\n", encoding="utf-8")
    assert main(["config", action, str(bad)]) == EXIT_INVALID_INPUT
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "seed" in captured.err


def test_missing_config_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["config", "validate", str(tmp_path / "absent.yaml")]) == EXIT_INVALID_INPUT
    assert "file not found" in capsys.readouterr().err


def test_python_dash_m_entry_point(project_root: Path) -> None:
    env = {**os.environ, "HF_HUB_OFFLINE": "1"}
    completed = subprocess.run(
        [sys.executable, "-m", "cqdp", "config", "hash", "configs/base.yaml"],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == BASE_CONFIG_HASH
