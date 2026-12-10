from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cqdp.config import (
    DATA_ROOT_ENV,
    RUNS_ROOT_ENV,
    ConfigError,
    ProjectConfig,
    config_hash,
    load_config,
    parse_config,
    resolve_runtime_paths,
)

BASE_CONFIG_HASH = "c7e5ba3c47e142bc620ce3f9c835b64d372629f6ad568d75fa9537449976ce8f"

VALID: dict[str, Any] = {
    "schema_version": 1,
    "project_name": "cqdp",
    "seed": 20261210,
    "paths": {"data_dir": "data", "runs_dir": "runs"},
}


def _with(**changes: Any) -> dict[str, Any]:
    data = {**VALID, **changes}
    return data


def _with_path(**paths: Any) -> dict[str, Any]:
    return _with(paths={**VALID["paths"], **paths})


def _write(tmp_path: Path, text: str, name: str = "config.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# --- valid configurations -------------------------------------------------------------


def test_base_config_loads_with_known_hash(project_root: Path) -> None:
    config = load_config(project_root / "configs" / "base.yaml")
    assert config.seed == 20261210
    assert config.paths.data_dir == "data"
    assert config_hash(config) == BASE_CONFIG_HASH


def test_hash_ignores_key_order_comments_whitespace_and_explicit_defaults(tmp_path: Path) -> None:
    first = _write(
        tmp_path,
        "schema_version: 1\nproject_name: cqdp\nseed: 20261210\n"
        "paths:\n  data_dir: data\n  runs_dir: runs\n",
        "a.yaml",
    )
    second = _write(
        tmp_path,
        "# comment\nseed:    20261210   # another comment\n\nproject_name: 'cqdp'\n"
        "schema_version: 1\n",
        "b.yaml",
    )
    assert config_hash(load_config(first)) == config_hash(load_config(second)) == BASE_CONFIG_HASH


def test_equivalent_logical_paths_normalise_to_the_same_hash() -> None:
    assert config_hash(parse_config(_with_path(data_dir="./data/"))) == BASE_CONFIG_HASH


@pytest.mark.parametrize(
    "changes",
    [{"seed": 20261211}, {"project_name": "cqdp-alt"}, {"paths": {"data_dir": "data2"}}],
)
def test_any_value_change_changes_the_hash(changes: dict[str, Any]) -> None:
    assert config_hash(parse_config(_with(**changes))) != BASE_CONFIG_HASH


def test_config_is_immutable() -> None:
    config = parse_config(VALID)
    with pytest.raises(ValueError, match="frozen"):
        config.seed = 1  # type: ignore[misc]


def test_nested_logical_path_is_allowed() -> None:
    assert parse_config(_with_path(runs_dir="outputs/runs")).paths.runs_dir == "outputs/runs"


# --- invalid configurations -----------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        (_with(schema_version=2), "schema_version"),
        (_with(schema_version=True), "schema_version"),
        (_with(schema_version="1"), "schema_version"),
        (_with(seed="13"), "seed"),
        (_with(seed=1.0), "seed"),
        (_with(seed=True), "seed"),
        (_with(seed=-1), "seed"),
        (_with(seed=2**32), "seed"),
        (_with(project_name=False), "project_name"),
        (_with(project_name="CQDP Project"), "project_name"),
        (_with(unexpected="x"), "unexpected"),
        (_with_path(data_dir="/abs/data"), "absolute"),
        (_with_path(data_dir="C:/data"), "absolute"),
        (_with_path(data_dir="C:data"), "absolute"),
        (_with_path(data_dir="//server/share"), "absolute"),
        (_with_path(data_dir="data\\raw"), "forward slashes"),
        (_with_path(data_dir="~/data"), "home-relative"),
        (_with_path(data_dir="data/../../elsewhere"), "'..'"),
        (_with_path(data_dir="."), "below the project root"),
        (_with_path(data_dir=""), "below the project root"),
        (_with_path(extra_dir="x"), "extra_dir"),
    ],
)
def test_invalid_values_are_rejected(data: dict[str, Any], fragment: str) -> None:
    with pytest.raises(ConfigError, match="invalid configuration") as excinfo:
        parse_config(data)
    assert fragment in str(excinfo.value)


def test_missing_required_field_is_rejected() -> None:
    data = dict(VALID)
    del data["seed"]
    with pytest.raises(ConfigError, match="seed"):
        parse_config(data)


def test_error_messages_do_not_echo_values() -> None:
    secret = "sk-this-should-never-be-printed"
    with pytest.raises(ConfigError) as excinfo:
        parse_config(_with(api_key=secret))
    assert secret not in str(excinfo.value)
    assert "api_key" in str(excinfo.value)


@pytest.mark.parametrize("data", [None, [], "text", 3])
def test_top_level_must_be_a_mapping(data: Any) -> None:
    with pytest.raises(ConfigError, match="mapping"):
        parse_config(data)


def test_duplicate_yaml_keys_are_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path, "schema_version: 1\nproject_name: cqdp\nseed: 1\nseed: 2\n")
    with pytest.raises(ConfigError, match="duplicate key seed at line 4"):
        load_config(path)


def test_non_scalar_yaml_keys_are_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path, "? [a, b]\n: 1\n")
    with pytest.raises(ConfigError, match="scalars"):
        load_config(path)


def test_malformed_yaml_is_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path, "schema_version: [1\n")
    with pytest.raises(ConfigError, match="invalid YAML"):
        load_config(path)


def test_unsafe_yaml_tags_are_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path, "seed: !!python/object/apply:os.getcwd []\n")
    with pytest.raises(ConfigError, match="invalid YAML"):
        load_config(path)


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="file not found"):
        load_config(tmp_path / "absent.yaml")


def test_non_utf8_file_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "latin1.yaml"
    path.write_bytes("project_name: caf\xe9\n".encode("latin-1"))
    with pytest.raises(ConfigError, match="cannot read file"):
        load_config(path)


# --- error paths never reveal values (Phase 1 closure of the Phase 0 audit) ------------

SECRET = "sk-SYNTHETIC-test-secret-0123456789"
_VALID_HEAD = "schema_version: 1\nproject_name: cqdp\nseed: 1\n"

# Each document is malformed or invalid in a different way and contains SECRET.
_LEAKY_DOCUMENTS = {
    "unterminated_quote": f'schema_version: 1\napi_key: "{SECRET}\n',
    "duplicate_key": f"schema_version: 1\napi_key: {SECRET}\napi_key: {SECRET}2\n",
    "tab_indentation": f"schema_version: 1\ntoken: {SECRET}\n\tbad: 1\n",
    "bad_binary_tag": f"schema_version: 1\ntoken: !!binary {SECRET}%%\n",
    "int_tag": f"schema_version: 1\nseed: !!int {SECRET}\n",
    "float_tag": f"schema_version: 1\nseed: !!float {SECRET}\n",
    "bad_date": f"schema_version: 1\nwhen: 2024-13-45\npassword: {SECRET}\n",
    "python_tag": f"schema_version: 1\nseed: !!python/name:os.system {SECRET}\n",
    "unclosed_flow": f"schema_version: 1\npaths: {{data_dir: {SECRET}\n",
    "secret_as_key": f"{_VALID_HEAD}{SECRET}: 1\n",
    "secret_as_value": f"schema_version: 1\nproject_name: {SECRET}\nseed: {SECRET}\n",
    "secret_in_path": f"{_VALID_HEAD}paths: {{data_dir: /{SECRET}}}\n",
    "secret_in_nested_key": f"{_VALID_HEAD}paths: {{{SECRET}: x}}\n",
}


@pytest.mark.parametrize("name", sorted(_LEAKY_DOCUMENTS))
def test_config_errors_never_reveal_secret_values(tmp_path: Path, name: str) -> None:
    path = _write(tmp_path, _LEAKY_DOCUMENTS[name])
    with pytest.raises(ConfigError) as excinfo:
        load_config(path)
    error = excinfo.value
    assert SECRET not in str(error)
    assert SECRET[3:20] not in str(error)
    # The original exception is not chained, so a traceback cannot show it either.
    assert error.__cause__ is None
    assert error.__context__ is None


@pytest.mark.parametrize("name", sorted(_LEAKY_DOCUMENTS))
def test_cli_config_errors_never_reveal_secret_values(
    tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    from cqdp.cli import EXIT_INVALID_INPUT, main

    path = _write(tmp_path, _LEAKY_DOCUMENTS[name])
    assert main(["config", "validate", str(path)]) == EXIT_INVALID_INPUT
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err
    assert "Traceback" not in captured.err


def test_yaml_errors_report_position(tmp_path: Path) -> None:
    path = _write(tmp_path, _LEAKY_DOCUMENTS["unterminated_quote"])
    with pytest.raises(ConfigError, match=r"YAML syntax error at line \d+, column \d+"):
        load_config(path)


def test_constructor_value_errors_are_config_errors(tmp_path: Path) -> None:
    path = _write(tmp_path, _LEAKY_DOCUMENTS["int_tag"])
    with pytest.raises(ConfigError, match=r"could not be constructed \(ValueError\)"):
        load_config(path)


def test_unusual_keys_are_withheld_but_plain_keys_are_named() -> None:
    with pytest.raises(ConfigError) as excinfo:
        parse_config(_with(**{"api_key": "x", "Bearer abc": "y"}))
    message = str(excinfo.value)
    assert "api_key: Extra inputs are not permitted" in message
    assert "<key withheld>: Extra inputs are not permitted" in message
    assert "Bearer" not in message


def test_validation_errors_are_not_chained() -> None:
    with pytest.raises(ConfigError) as excinfo:
        parse_config(_with(seed=SECRET))
    assert excinfo.value.__context__ is None
    assert excinfo.value.__cause__ is None


# --- runtime paths are separate from logical configuration ----------------------------


def test_runtime_paths_default_to_project_relative_locations(tmp_path: Path) -> None:
    config = parse_config(VALID)
    paths = resolve_runtime_paths(config, tmp_path, environ={})
    assert paths.data_root == tmp_path / "data"
    assert paths.runs_root == tmp_path / "runs"


def test_runtime_overrides_change_locations_but_not_the_hash(tmp_path: Path) -> None:
    config = parse_config(VALID)
    data_root = tmp_path / "big-disk" / "cqdp-data"
    runs_root = tmp_path / "scratch" / "runs"
    env = {DATA_ROOT_ENV: str(data_root), RUNS_ROOT_ENV: str(runs_root)}
    paths = resolve_runtime_paths(config, tmp_path / "repo", environ=env)
    assert paths.data_root == data_root
    assert paths.runs_root == runs_root
    assert config_hash(config) == BASE_CONFIG_HASH


def test_blank_runtime_override_falls_back_to_logical_path(tmp_path: Path) -> None:
    paths = resolve_runtime_paths(parse_config(VALID), tmp_path, environ={DATA_ROOT_ENV: "  "})
    assert paths.data_root == tmp_path / "data"


def test_runtime_paths_read_process_environment_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(RUNS_ROOT_ENV, str(tmp_path / "elsewhere"))
    monkeypatch.delenv(DATA_ROOT_ENV, raising=False)
    paths = resolve_runtime_paths(parse_config(VALID), tmp_path)
    assert paths.runs_root == tmp_path / "elsewhere"
    assert paths.data_root == tmp_path / "data"


def test_model_schema_lists_only_logical_fields() -> None:
    assert set(ProjectConfig.model_fields) == {"schema_version", "project_name", "seed", "paths"}
