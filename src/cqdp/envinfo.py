"""Privacy-safe environment report for reproducibility records.

The report deliberately excludes the hostname, user name, home directory,
interpreter path, environment variables, network addresses and GPU serial
numbers or UUIDs. Heavy ML packages are detected from installed package
metadata only; they are never imported.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from importlib import metadata
from typing import Any

from cqdp import __version__

REPORT_SCHEMA = "cqdp-env-v1"
CORE_PACKAGES = ("pydantic", "PyYAML")
HEAVY_PACKAGES = ("torch", "transformers", "spacy", "vllm", "accelerate", "sentence-transformers")
NVIDIA_SMI_QUERY = "--query-gpu=name,memory.total,driver_version"


def _package_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _windows_total_memory_bytes() -> int | None:  # pragma: no cover - exercised on Windows CI
    if sys.platform != "win32":
        return None
    import ctypes

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatusEx()
    status.dwLength = ctypes.sizeof(MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.ullTotalPhys)


def total_memory_bytes() -> int | None:
    """Total physical memory in bytes, or ``None`` when it cannot be determined."""
    if sys.platform == "win32":  # pragma: no cover - exercised on Windows CI
        return _windows_total_memory_bytes()
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, ValueError, OSError):
        return None
    if pages <= 0 or page_size <= 0:
        return None
    return int(pages * page_size)


def parse_nvidia_smi_csv(output: str) -> list[dict[str, Any]]:
    """Parse ``name, memory.total [MiB], driver_version`` rows; skip malformed rows."""
    devices: list[dict[str, Any]] = []
    for line in output.splitlines():
        fields = [field.strip() for field in line.split(",")]
        if len(fields) != 3 or not fields[0]:
            continue
        name, memory, driver = fields
        try:
            memory_mib: int | None = int(float(memory))
        except ValueError:
            memory_mib = None
        devices.append({"name": name, "memory_total_mib": memory_mib, "driver_version": driver})
    return devices


def probe_nvidia_gpus(timeout_s: float = 10.0) -> dict[str, Any]:
    """Query ``nvidia-smi`` for GPU name, memory and driver version only."""
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return {"probed": True, "nvidia_smi_found": False, "devices": []}
    try:
        completed = subprocess.run(  # fixed arguments, no shell
            [executable, NVIDIA_SMI_QUERY, "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "probed": True,
            "nvidia_smi_found": True,
            "error": type(exc).__name__,
            "devices": [],
        }
    if completed.returncode != 0:
        return {
            "probed": True,
            "nvidia_smi_found": True,
            "error": f"nvidia-smi exited with code {completed.returncode}",
            "devices": [],
        }
    return {
        "probed": True,
        "nvidia_smi_found": True,
        "devices": parse_nvidia_smi_csv(completed.stdout),
    }


def collect_environment(probe_gpu: bool = False) -> dict[str, Any]:
    """Return a JSON-serialisable, privacy-safe description of the runtime environment."""
    return {
        "report_schema": REPORT_SCHEMA,
        "cqdp_version": __version__,
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
        },
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "cpu_logical_count": os.cpu_count(),
        "memory_total_bytes": total_memory_bytes(),
        "packages": {name: _package_version(name) for name in CORE_PACKAGES},
        "heavy_packages_installed": {name: _package_version(name) for name in HEAVY_PACKAGES},
        "gpu": probe_nvidia_gpus() if probe_gpu else {"probed": False},
    }
