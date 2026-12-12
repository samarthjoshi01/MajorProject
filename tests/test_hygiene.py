"""Repository hygiene: no heavy imports, no network, no machine-specific paths."""

from __future__ import annotations

import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

HEAVY_MODULES = (
    "torch",
    "transformers",
    "spacy",
    "vllm",
    "accelerate",
    "numpy",
    "sklearn",
    "sentence_transformers",
    "wordfreq",
    "thinc",
    "scipy",
)
# Packages that must never appear in the lockfile (GPU stacks, generative serving,
# agent frameworks, vector databases).
FORBIDDEN_LOCKED = (
    "nvidia-",
    "triton",
    "vllm",
    "langchain",
    "langgraph",
    "chromadb",
    "faiss",
    "pinecone",
    "weaviate",
    "qdrant",
    "openai",
    "anthropic",
    "accelerate",
    "bitsandbytes",
    "xformers",
)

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
    # Phase 2 scope change: every cqdp module (including the Phase 2 packages) is
    # imported. PyArrow, a Phase 1 core dependency, imports NumPy by itself when NumPy
    # is installed (it is, with the nlp extra), so modules PyArrow loads are the
    # baseline; cqdp itself must load nothing heavy on top of it.
    code = (
        "import sys\n"
        "import pyarrow, pyarrow.parquet\n"
        "baseline = set(sys.modules)\n"
        "import pkgutil, importlib, cqdp\n"
        "import importlib.util\n"
        "studio = importlib.util.find_spec('fastapi') is not None\n"
        "for m in pkgutil.walk_packages(cqdp.__path__, 'cqdp.'):\n"
        "    if m.name.startswith('cqdp.api.') and not studio:\n"
        "        continue  # Phase 4.5 web API: needs the optional studio extra\n"
        "    importlib.import_module(m.name)\n"
        "import cqdp.envinfo\n"
        "cqdp.envinfo.collect_environment()\n"
        f"print(sorted(m for m in {HEAVY_MODULES!r} if m in sys.modules and m not in baseline))\n"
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


def test_socketpair_loopback_plumbing_is_allowed_but_connect_stays_blocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """asyncio's self-pipe needs ``socket.socketpair``; on Windows that is a loopback connect."""
    import conftest

    def _emulated_windows_socketpair(*args: object, **kwargs: object) -> tuple[socket.socket, ...]:
        # The same steps CPython's Windows ``socketpair`` emulation performs.
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.connect(listener.getsockname())
            server, _ = listener.accept()
            return server, client
        finally:
            listener.close()

    monkeypatch.setattr(conftest, "_REAL_SOCKETPAIR", _emulated_windows_socketpair)
    left, right = socket.socketpair()
    try:
        left.sendall(b"x")
        assert right.recv(1) == b"x"
    finally:
        left.close()
        right.close()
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


def test_lockfile_has_no_gpu_generative_or_agent_packages(project_root: Path) -> None:
    names = re.findall(
        r'^name = "([^"]+)"', (project_root / "uv.lock").read_text(encoding="utf-8"), re.M
    )
    offenders = [n for n in names if n.startswith(FORBIDDEN_LOCKED)]
    assert offenders == []


def test_core_dependencies_stay_lightweight(project_root: Path) -> None:
    import tomllib

    project = tomllib.loads((project_root / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    core = sorted(re.split(r"[<>=!~ ]", d, maxsplit=1)[0].lower() for d in project["dependencies"])
    assert core == ["pyarrow", "pydantic", "pyyaml"]
    extras = project.get("optional-dependencies", {})
    assert set(extras) <= {"nlp", "embeddings", "inference", "studio"}
    # Phase 4.5: the Research Studio web stack is optional and never part of the core install.
    assert sorted(
        re.split(r"[<>=!~ ]", d, maxsplit=1)[0].lower() for d in extras.get("studio", [])
    ) == ["fastapi", "uvicorn"]
    # Phase 3: the generator stack is optional and never part of the core install.
    assert sorted(
        re.split(r"[<>=!~ ]", d, maxsplit=1)[0].lower() for d in extras.get("inference", [])
    ) == ["numpy", "safetensors", "torch", "transformers"]
    assert sorted(
        re.split(r"[<>=!~ ]", d, maxsplit=1)[0].lower() for d in extras.get("nlp", [])
    ) == [
        "numpy",
        "spacy",
        "wordfreq",
    ]
