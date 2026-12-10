"""CQDP: Controlled Query-Conditioned Decoding Policies (research pipeline).

Phase 0 provides only the foundation: typed configuration, canonical hashing,
stable identifiers, deterministic seed derivation and environment reporting.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("cqdp")
except PackageNotFoundError:  # pragma: no cover - only when run from an uninstalled tree
    __version__ = "0+unknown"

__all__ = ["__version__"]
