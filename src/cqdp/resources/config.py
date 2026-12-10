"""Pinned model resources: which files, from where, with which checksums.

The configuration is validated strictly (unknown keys and type coercion are
rejected) with the Phase 0 machinery, so error messages never echo values.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from cqdp.config import read_yaml_mapping, validate_model
from cqdp.hashing import hash_json

RESOURCES_HASH_SCHEME = "cqdp-resources-config-v1"
DEFAULT_RESOURCES_CONFIG = Path("configs/resources/resources_v1.yaml")

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)
_SHA256 = r"^[0-9a-f]{64}$"
_VERSION = r"^\d+\.\d+\.\d+$"


def _check_relative(value: str) -> str:
    path = PurePosixPath(value)
    if "\\" in value or path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError("must be a normalised relative path")
    return value


RelativePath = Annotated[str, Field(min_length=1, max_length=255), AfterValidator(_check_relative)]


class PinnedFile(BaseModel):
    """One file of a model repository, pinned by size and SHA-256."""

    model_config = _STRICT

    path: RelativePath
    size_bytes: Annotated[int, Field(gt=0, le=5_000_000_000)]
    sha256: Annotated[str, Field(pattern=_SHA256)]
    git_blob_sha1: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")] | None = None


class SpacyModelResource(BaseModel):
    """A spaCy pipeline package distributed as a wheel, pinned by checksum."""

    model_config = _STRICT

    name: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")]
    version: Annotated[str, Field(pattern=_VERSION)]
    url: Annotated[str, Field(pattern=r"^https://\S{1,400}\.whl$")]
    sha256: Annotated[str, Field(pattern=_SHA256)]
    size_bytes: Annotated[int, Field(gt=0, le=2_000_000_000)]
    license: Annotated[str, Field(pattern=r"^[A-Za-z0-9.+-]{1,64}$")]
    spacy_requirement: Annotated[str, Field(pattern=r"^>=\d+\.\d+\.\d+,<\d+\.\d+(\.\d+)?$")]
    package_data_path: RelativePath
    required_components: Annotated[list[str], Field(min_length=1)]

    @property
    def wheel_name(self) -> str:
        return PurePosixPath(self.url).name

    @property
    def label(self) -> str:
        return f"{self.name}-{self.version}"


class HubModelResource(BaseModel):
    """A Hugging Face model repository pinned to one commit and an explicit file list."""

    model_config = _STRICT

    repo_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}$")]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    license: Annotated[str, Field(pattern=r"^[A-Za-z0-9.+-]{1,64}$")]
    embedding_dimension: Annotated[int, Field(gt=0, le=8192)]
    max_seq_length: Annotated[int, Field(gt=0, le=8192)]
    files: Annotated[list[PinnedFile], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique_files(self) -> HubModelResource:
        paths = [f.path for f in self.files]
        if len(paths) != len(set(paths)):
            raise ValueError("each file may be listed once")
        if not any(p.endswith(".safetensors") for p in paths):
            raise ValueError("a safetensors weight file is required")
        unsafe = [p for p in paths if re.search(r"\.(bin|pt|pth|h5|ot|pkl|pickle)$", p)]
        if unsafe:
            raise ValueError("pickle-based or non-PyTorch weight files are not allowed")
        return self

    def url(self, path: str) -> str:
        return f"https://huggingface.co/{self.repo_id}/resolve/{self.revision}/{path}"

    @property
    def directory_name(self) -> str:
        return self.repo_id.replace("/", "--")


class ResourcesConfig(BaseModel):
    """Every model resource Phase 2 may use."""

    model_config = _STRICT

    schema_version: Literal[1]
    spacy_model: SpacyModelResource
    sentence_encoder: HubModelResource


def load_resources_config(path: Path = DEFAULT_RESOURCES_CONFIG) -> ResourcesConfig:
    return validate_model(ResourcesConfig, read_yaml_mapping(path), source=str(path))


def resources_config_hash(config: ResourcesConfig) -> str:
    return hash_json({"scheme": RESOURCES_HASH_SCHEME, "config": config.model_dump(mode="json")})
