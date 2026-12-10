"""Repository hygiene: no heavy imports, no network, no machine-specific paths."""

from __future__ import annotations

import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

HEAVY_MODULES = ("torch", "transformers", "spacy", "vllm", "accelerate", "numpy", "sklearn")

# Built from pieces so this file does not match its own patterns.
_ABSOLUTE_PATH_PATTERNS = [
    re.compile("/" + "home/[A-Za-z0-9_.-]+"),
    re.compile("/" + "Users/[A-Za-z0-9_.-]+"),
    re.compile("/" + "root/"),
    re.compile(r"\b[A-Za-z]:" + r"\\{1,2}(Users|Documents|Projects)", re.IGNORECASE),
]
_SCANNED = ("src", "tests", "configs", ".github")
_SCANNED_FILES = ("pyproject.toml", "README.md", ".gitignore", ".gitattributes")


def test_importing_cqdp_loads_no_heavy_libraries(project_root: Path) -> None:
    code = (
        "import sys\n"
        "import cqdp, cqdp.cli, cqdp.config, cqdp.envinfo, cqdp.hashing, cqdp.ids, cqdp.seeding\n"
        "import pkgutil, importlib, cqdp.data\n"
        "for m in pkgutil.iter_modules(cqdp.data.__path__):\n"
        "    importlib.import_module(f'cqdp.data.{m.name}')\n"
        "cqdp.envinfo.collect_environment()\n"
        f"print(sorted(m for m in {HEAVY_MODULES!r} if m in sys.modules))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "[]"


def test_network_is_blocked_during_tests() -> None:
    with pytest.raises(RuntimeError, match="network access is disabled"):
        socket.create_connection(("127.0.0.1", 9), timeout=1)
    with pytest.raises(RuntimeError, match="network access is disabled"):
        socket.getaddrinfo("example.org", 443)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(RuntimeError, match="network access is disabled"):
            sock.connect(("127.0.0.1", 9))
    finally:
        sock.close()


def _scanned_files(root: Path) -> list[Path]:
    files = [root / name for name in _SCANNED_FILES if (root / name).is_file()]
    for directory in _SCANNED:
        base = root / directory
        if base.is_dir():
            files.extend(
                path
                for path in base.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            )
    return files


def test_no_machine_specific_absolute_paths(project_root: Path) -> None:
    offenders = []
    for path in _scanned_files(project_root):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in _ABSOLUTE_PATH_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{path.relative_to(project_root)}: {pattern.pattern}")
    assert offenders == []


def test_text_files_use_lf_line_endings(project_root: Path) -> None:
    crlf = [
        str(path.relative_to(project_root))
        for path in _scanned_files(project_root)
        if b"\r\n" in path.read_bytes()
    ]
    assert crlf == []
