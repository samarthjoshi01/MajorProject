"""Content-addressed generation cache.

The cache key is the SHA-256 of the canonical :class:`GenerationRequest`: model
and tokenizer revisions, file and config hashes, chat template, rendered prompt,
complete decoding parameters, seed, replicate and sample indices, backend,
device, dtype, quantisation, batch size, context limit and library versions.
Timestamps and measurements are not part of it.

Each entry is one JSON file written atomically and never overwritten. Reading
an entry re-verifies its checksum and that its request hashes to the requested
key, so corrupted or incompatible entries are detected, not used. Mock records
live under their own backend directory and cannot satisfy a real request (the
backend is part of the key).
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from cqdp.data.artifacts import ArtifactError, write_bytes_atomic
from cqdp.hashing import canonical_json, hash_json
from cqdp.inference.schemas import GenerationRecord, GenerationRequest

CACHE_SCHEMA = "cqdp-generation-cache-entry-v1"


class CacheCorruptionError(ArtifactError):
    """A cache entry exists but is damaged or belongs to a different request."""


class GenerationCache:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, request: GenerationRequest) -> Path:
        backend = request.model.backend
        gid = request.generation_id
        return self.root / backend / gid[4:6] / f"{gid}.json"

    def get(self, request: GenerationRequest) -> GenerationRecord | None:
        path = self.path(request)
        if not path.is_file():
            return None
        return self._read(path, request.cache_key)

    def _read(self, path: Path, cache_key: str) -> GenerationRecord:
        try:
            entry = json.loads(path.read_bytes())
            if entry.get("schema") != CACHE_SCHEMA:
                raise CacheCorruptionError(f"{path.name}: unknown cache entry schema")
            if hash_json(entry["record"]) != entry.get("record_sha256"):
                raise CacheCorruptionError(f"{path.name}: checksum mismatch (corrupted entry)")
            record = GenerationRecord.model_validate(entry["record"])
            record.check_identity()
        except CacheCorruptionError:
            raise
        except (ValueError, KeyError, TypeError, ValidationError) as exc:
            raise CacheCorruptionError(
                f"{path.name}: unreadable cache entry ({type(exc).__name__})"
            ) from None
        if record.cache_key != cache_key:
            raise CacheCorruptionError(f"{path.name}: entry belongs to a different request")
        return record

    def put(self, record: GenerationRecord) -> str:
        """Store a record; return ``"created"`` or ``"unchanged"``. Never overwrites."""
        record.check_identity()
        path = self.path(record.request)
        payload = record.model_dump(mode="json")
        if path.is_file():
            existing = self._read(path, record.cache_key)
            if existing.model_dump(mode="json") != payload:
                raise CacheCorruptionError(
                    f"{path.name}: a different record already exists for this request"
                )
            return "unchanged"
        entry = {"schema": CACHE_SCHEMA, "record_sha256": hash_json(payload), "record": payload}
        write_bytes_atomic(path, canonical_json(entry).encode("utf-8") + b"\n")
        return "created"

    def scan(self) -> tuple[int, list[str]]:
        """Verify every entry; return (number of valid entries, problems)."""
        valid, problems = 0, []
        for path in sorted(self.root.glob("*/*/gen_*.json")):
            key = None
            try:
                entry = json.loads(path.read_bytes())
                key = entry["record"]["cache_key"]
            except (ValueError, KeyError, TypeError):
                problems.append(f"{path.name}: unreadable")
                continue
            try:
                self._read(path, key)
                valid += 1
            except CacheCorruptionError as exc:
                problems.append(str(exc))
        return valid, problems
