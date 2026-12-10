from __future__ import annotations

import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from cqdp import envinfo
from cqdp.envinfo import collect_environment, parse_nvidia_smi_csv, probe_nvidia_gpus


def _fail_if_called(*args: object, **kwargs: object) -> Any:
    raise AssertionError("subprocess.run must not be called")


def test_report_has_expected_shape_and_is_json_serialisable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(subprocess, "run", _fail_if_called)
    report = collect_environment()
    assert report["report_schema"] == "cqdp-env-v1"
    assert report["python"]["version"].startswith("3.")
    assert set(report["os"]) == {"system", "release", "machine"}
    assert set(report["packages"]) == {"pydantic", "PyYAML"}
    assert report["packages"]["pydantic"] is not None
    assert set(report["heavy_packages_installed"]) == set(envinfo.HEAVY_PACKAGES)
    assert report["gpu"] == {"probed": False}
    json.dumps(report)


def test_heavy_packages_are_detected_without_importing_them() -> None:
    before = set(sys.modules)
    collect_environment()
    newly_imported = set(sys.modules) - before
    assert not newly_imported & {"torch", "transformers", "spacy", "vllm", "accelerate"}


def test_report_contains_no_identifying_machine_details() -> None:
    text = json.dumps(collect_environment())
    assert socket.gethostname() not in text
    assert str(Path.home()) not in text
    assert sys.executable not in text
    try:
        user = getpass.getuser()
    except (KeyError, OSError):  # pragma: no cover - no user database entry
        user = ""
    if len(user) >= 4:
        assert user not in text


def test_memory_is_positive_or_unknown() -> None:
    memory = envinfo.total_memory_bytes()
    assert memory is None or memory > 0


def test_memory_unknown_when_sysconf_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    if sys.platform == "win32":  # pragma: no cover
        pytest.skip("Windows uses GlobalMemoryStatusEx, not sysconf")

    def broken(name: str) -> int:
        raise ValueError(name)

    monkeypatch.setattr(os, "sysconf", broken)
    assert envinfo.total_memory_bytes() is None


def test_parse_nvidia_smi_csv() -> None:
    output = "NVIDIA GeForce RTX 4090, 24564, 550.54.14\nbroken line\nTesla T4, [N/A], 535.1\n"
    assert parse_nvidia_smi_csv(output) == [
        {
            "name": "NVIDIA GeForce RTX 4090",
            "memory_total_mib": 24564,
            "driver_version": "550.54.14",
        },
        {"name": "Tesla T4", "memory_total_mib": None, "driver_version": "535.1"},
    ]


def test_probe_without_nvidia_smi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(subprocess, "run", _fail_if_called)
    assert probe_nvidia_gpus() == {"probed": True, "nvidia_smi_found": False, "devices": []}


def test_probe_with_mocked_nvidia_smi(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        assert kwargs["timeout"] > 0
        assert "shell" not in kwargs
        return subprocess.CompletedProcess(args, 0, stdout="GPU X, 8192, 1.0\n", stderr="")

    monkeypatch.setattr(shutil, "which", lambda name: "nvidia-smi")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result = probe_nvidia_gpus()
    assert result["devices"] == [
        {"name": "GPU X", "memory_total_mib": 8192, "driver_version": "1.0"}
    ]
    assert calls
    assert calls[0][1] == "--query-gpu=name,memory.total,driver_version"
    report = collect_environment(probe_gpu=True)
    assert report["gpu"]["devices"][0]["name"] == "GPU X"


def test_probe_reports_nonzero_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 9, stdout="", stderr="driver missing")

    monkeypatch.setattr(shutil, "which", lambda name: "nvidia-smi")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result = probe_nvidia_gpus()
    assert result["error"] == "nvidia-smi exited with code 9"
    assert result["devices"] == []


def test_probe_reports_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(shutil, "which", lambda name: "nvidia-smi")
    monkeypatch.setattr(subprocess, "run", fake_run)
    assert probe_nvidia_gpus()["error"] == "TimeoutExpired"
