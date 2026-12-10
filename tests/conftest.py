"""Test-suite guards.

Network access is blocked for the whole session, from before test collection
until the end, so any attempt to open a connection (including a hidden model
or dataset download) fails loudly instead of silently reaching the internet.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import NoReturn

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

_NETWORK_PATCH = pytest.MonkeyPatch()


class NetworkAccessBlockedError(RuntimeError):
    """Raised when code under test tries to use the network."""


def _blocked(*args: object, **kwargs: object) -> NoReturn:
    raise NetworkAccessBlockedError("network access is disabled during the CQDP test suite")


def pytest_configure(config: pytest.Config) -> None:
    _NETWORK_PATCH.setattr(socket.socket, "connect", _blocked)
    _NETWORK_PATCH.setattr(socket.socket, "connect_ex", _blocked)
    _NETWORK_PATCH.setattr(socket, "create_connection", _blocked)
    _NETWORK_PATCH.setattr(socket, "getaddrinfo", _blocked)


def pytest_unconfigure(config: pytest.Config) -> None:
    _NETWORK_PATCH.undo()


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT
