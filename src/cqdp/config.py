"""Typed project configuration with canonical hashing.

Configuration files hold *logical*, portable settings only. Logical paths are
relative to the project root and use forward slashes, so the same file and the
same hash are valid on every machine. Machine-specific locations (a large data
disk, a scratch directory on a GPU server) are supplied at runtime through the
``CQDP_DATA_ROOT`` and ``CQDP_RUNS_ROOT`` environment variables; they are never
written into configuration files and never affect the configuration hash.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated, Any, Literal, TypeVar

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)

from cqdp.hashing import hash_json
from cqdp.seeding import MAX_SEED

CONFIG_HASH_SCHEME = "cqdp-config-v1"
DATA_ROOT_ENV = "CQDP_DATA_ROOT"
RUNS_ROOT_ENV = "CQDP_RUNS_ROOT"


class ConfigError(ValueError):
    """A configuration file is missing, unreadable or invalid."""


def _check_logical_path(value: str) -> str:
    """Validate and normalise a portable, project-relative path."""
    if "\\" in value:
        raise ValueError("use forward slashes '/' so the path is portable across operating systems")
    if value.startswith("~"):
        raise ValueError("home-relative paths are machine-specific; use a project-relative path")
    if PurePosixPath(value).is_absolute() or PureWindowsPath(value).drive:
        raise ValueError(
            "absolute paths are machine-specific; use a project-relative path and set "
            f"{DATA_ROOT_ENV} or {RUNS_ROOT_ENV} at runtime for other locations"
        )
    normalised = PurePosixPath(value)
    if ".." in normalised.parts:
        raise ValueError("'..' segments are not allowed in logical paths")
    text = normalised.as_posix()
    if text in ("", "."):
        raise ValueError("path must name a directory below the project root")
    return text


LogicalPath = Annotated[str, AfterValidator(_check_logical_path)]


class PathsConfig(BaseModel):
    """Logical, project-relative directories."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    data_dir: LogicalPath = "data"
    runs_dir: LogicalPath = "runs"


class ProjectConfig(BaseModel):
    """Top-level project configuration (schema version 1)."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    project_name: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
    seed: Annotated[int, Field(ge=0, le=MAX_SEED)]
    paths: PathsConfig = PathsConfig()

    @field_validator("schema_version", mode="before")
    @classmethod
    def _reject_bool_schema_version(cls, value: Any) -> Any:
        # Literal[1] alone would accept True, because True == 1 in Python.
        if isinstance(value, bool):
            raise ValueError("schema_version must be the integer 1, not a boolean")
        return value


@dataclass(frozen=True)
class RuntimePaths:
    """Machine-specific directories resolved at runtime; never hashed or stored in configs."""

    data_root: Path
    runs_root: Path


class _UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys instead of keeping the last one."""


class _DuplicateKeyError(yaml.constructor.ConstructorError):
    """A mapping repeats a key; carries the key so it can be reported if it is safe to show."""

    def __init__(self, key: object, mark: yaml.Mark | None) -> None:
        super().__init__(None, None, "duplicate key", mark)
        self.key = key


def _construct_unique_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError:
            duplicate = None
        if duplicate is None:
            raise yaml.constructor.ConstructorError(
                None, None, "mapping keys must be scalars", key_node.start_mark
            )
        if duplicate:
            raise _DuplicateKeyError(key, key_node.start_mark)
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)

# Keys that look like ordinary configuration field names are shown in error
# messages; anything else (a pasted token used as a key, for example) is withheld.
_SAFE_KEY = re.compile(r"[a-z][a-z0-9_]{0,63}")
_WITHHELD = "<key withheld>"

# Fixed descriptions per YAML error class. PyYAML's own message includes a copy of
# the offending line, which can contain a secret, so it is never shown.
_YAML_ERROR_KINDS: tuple[tuple[type[yaml.YAMLError], str], ...] = (
    (yaml.scanner.ScannerError, "YAML syntax error"),
    (yaml.parser.ParserError, "YAML structure error"),
    (yaml.composer.ComposerError, "YAML document error"),
    (yaml.constructor.ConstructorError, "unsupported YAML tag or value"),
)


def _safe_key(key: object) -> str:
    if isinstance(key, int) and not isinstance(key, bool):
        return str(key)
    if isinstance(key, str) and _SAFE_KEY.fullmatch(key):
        return key
    return _WITHHELD


def _describe_yaml_error(exc: yaml.YAMLError) -> str:
    """Describe a YAML error by kind and position only, never by content."""
    if isinstance(exc, _DuplicateKeyError):
        kind = f"duplicate key {_safe_key(exc.key)!s}"
    elif isinstance(exc, yaml.constructor.ConstructorError) and (
        exc.problem == "mapping keys must be scalars"
    ):
        kind = "mapping keys must be scalars"
    else:
        kind = next(
            (text for cls, text in _YAML_ERROR_KINDS if isinstance(exc, cls)), "invalid YAML"
        )
    mark = getattr(exc, "problem_mark", None)
    if isinstance(mark, yaml.Mark):
        return f"{kind} at line {mark.line + 1}, column {mark.column + 1}"
    return kind


def read_yaml_mapping(path: Path) -> dict[str, Any]:
    """Read a YAML file whose top level is a mapping, with duplicate keys rejected.

    Error messages name the file, the kind of problem and its position only. They
    never repeat file content, and the original exception is not chained, so a
    secret written in a malformed file cannot reach stdout, stderr or a traceback.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"{path}: file not found") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"{path}: cannot read file ({type(exc).__name__})") from None
    problem: str | None = None
    data: Any = None
    try:
        data = yaml.load(text, Loader=_UniqueKeyLoader)  # _UniqueKeyLoader subclasses SafeLoader
    except yaml.YAMLError as exc:
        problem = _describe_yaml_error(exc)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        # Raised by PyYAML's value constructors (e.g. ``!!int`` or a malformed date);
        # their messages can quote the value, so only the type is reported.
        problem = f"a value could not be constructed ({type(exc).__name__})"
    if problem is not None:
        # Raised outside the except blocks so the original error is not attached as context.
        raise ConfigError(f"{path}: invalid YAML: {problem}")
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: the top level must be a mapping of keys to values")
    return data


def _format_validation_errors(exc: ValidationError) -> str:
    """List field locations and messages without echoing input values (which may be secrets)."""
    lines = []
    for error in exc.errors():
        location = ".".join(_safe_key(part) for part in error["loc"]) or "<root>"
        lines.append(f"  - {location}: {error['msg']}")
    return "\n".join(lines)


ModelT = TypeVar("ModelT", bound=BaseModel)


def validate_model(model: type[ModelT], data: Any, source: str = "<data>") -> ModelT:
    """Validate parsed data against a configuration model without echoing input values."""
    if not isinstance(data, dict):
        raise ConfigError(f"{source}: the top level must be a mapping of keys to values")
    details: str | None = None
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        details = _format_validation_errors(exc)
    # Raised outside the except block so the ValidationError, which holds the
    # input values, is not attached as context.
    raise ConfigError(f"{source}: invalid configuration\n{details}")


def parse_config(data: Any, source: str = "<data>") -> ProjectConfig:
    """Validate already-parsed project configuration data."""
    return validate_model(ProjectConfig, data, source)


def load_config(path: Path) -> ProjectConfig:
    """Load and validate a YAML project configuration file."""
    return parse_config(read_yaml_mapping(path), source=str(path))


def config_hash(config: ProjectConfig) -> str:
    """Return the canonical SHA-256 hash of a validated configuration.

    The hash covers the validated values, including defaults, so formatting,
    comments, key order and explicitly written defaults do not change it.
    """
    return hash_json({"scheme": CONFIG_HASH_SCHEME, "config": config.model_dump(mode="json")})


def resolve_runtime_paths(
    config: ProjectConfig,
    project_root: Path,
    environ: Mapping[str, str] | None = None,
) -> RuntimePaths:
    """Resolve machine-specific directories from logical paths and environment overrides."""
    env = os.environ if environ is None else environ
    data_override = env.get(DATA_ROOT_ENV, "").strip()
    runs_override = env.get(RUNS_ROOT_ENV, "").strip()
    data_root = (
        Path(data_override).expanduser() if data_override else project_root / config.paths.data_dir
    )
    runs_root = (
        Path(runs_override).expanduser() if runs_override else project_root / config.paths.runs_dir
    )
    return RuntimePaths(data_root=data_root, runs_root=runs_root)
