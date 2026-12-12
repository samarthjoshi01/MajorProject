"""Research status, dataset summary, model and decoding inventories, artifact verification.

Pilot progress and artifact verification need the existing Phase 3/4 validators,
which read the tokenizer (for the plan) and the encoder. They run in
``cqdp studio verify`` and write a small, text-free snapshot under
``<data root>/studio/``. The API reads that snapshot and re-checks that it
still describes the restored artifacts (plan hash of the paused pilot, cache
size, evaluation IDs); it never invents progress when the snapshot is missing.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cqdp.config import read_yaml_mapping
from cqdp.data.artifacts import ArtifactError
from cqdp.data.leakage import Check
from cqdp.data.loading import load_build, load_split
from cqdp.inference.config import load_action_space, load_model_spec

STUDIO_DIR = "studio"
SNAPSHOT_FILE = "verification_snapshot.json"
SNAPSHOT_SCHEMA = "cqdp-studio-verification-v1"
STATUS_CONFIG = Path("configs/studio/research_status_v1.yaml")
PILOT_EXPERIMENT = Path("configs/experiments/phase4_pilot_qwen05_v1.yaml")
CORE_ACTIONS = Path("configs/decoding/core_v1.yaml")
EXTENDED_ACTIONS = Path("configs/decoding/extended_v1.yaml")
MODELS_DIR = Path("configs/models")
LIVE_MODEL_KEY = "qwen2.5-0.5b-instruct"


def studio_dir(data_root: Path) -> Path:
    return data_root / STUDIO_DIR


def now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- snapshot (written by `cqdp studio verify`) -------------------------------------


def write_snapshot(data_root: Path, snapshot: dict[str, Any]) -> Path:
    directory = studio_dir(data_root)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / SNAPSHOT_FILE
    payload = {"schema": SNAPSHOT_SCHEMA, "written_at": now_utc(), **snapshot}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_snapshot(data_root: Path) -> dict[str, Any] | None:
    path = studio_dir(data_root) / SNAPSHOT_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_bytes())
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("schema") == SNAPSHOT_SCHEMA else None


def pilot_plan_hash(data_root: Path, run_id: str) -> str | None:
    """Plan hash stored in the paused pilot's resumable state directory."""
    for path in (data_root / "runs" / "phase3").glob(f"*/{run_id}.partial/plan.json"):
        try:
            value = json.loads(path.read_bytes()).get("plan_sha256")
        except ValueError:
            return None
        return str(value) if value else None
    return None


def cache_entry_count(data_root: Path) -> int:
    return sum(1 for _ in (data_root / "generations" / "cache").glob("*/*/gen_*.json"))


def checks_payload(checks: list[Check]) -> dict[str, Any]:
    return {
        "passed": sum(c.passed for c in checks),
        "total": len(checks),
        "failed": [{"name": c.name, "detail": c.detail} for c in checks if not c.passed],
    }


def pilot_progress(data_root: Path, snapshot: dict[str, Any] | None) -> dict[str, Any]:
    """Pilot progress from the snapshot, re-checked against the restored state files."""
    if snapshot is None or "pilot" not in snapshot:
        return {
            "available": False,
            "reason": "pilot progress has not been computed in this environment; "
            "run `cqdp studio verify` (needs the tokenizer of the pinned model)",
        }
    pilot = dict(snapshot["pilot"])
    current = pilot_plan_hash(data_root, pilot["run_id"])
    cache_now = cache_entry_count(data_root)
    consistent = current == pilot.get("plan_sha256") and cache_now == pilot.get("cache_entries")
    pilot.update(
        {
            "available": consistent,
            "verified_at": pilot.get("computed_at") or snapshot.get("written_at"),
            "carried_forward": bool(pilot.get("carried_forward")),
            "reason": None
            if consistent
            else "the stored pilot snapshot no longer matches the restored state "
            "(plan hash or cache size changed); run `cqdp studio verify` again",
        }
    )
    return pilot


# --- static inventories ------------------------------------------------------------


def research_statements(project_root: Path) -> dict[str, Any]:
    return dict(read_yaml_mapping(project_root / STATUS_CONFIG))


def dataset_summary(build_dir: Path, split_dir: Path) -> dict[str, Any]:
    """Partition sizes and identities; held-out partitions appear as counts only."""
    try:
        build_manifest = load_build(build_dir)[0]
        split_manifest = load_split(split_dir)[0]
    except (ArtifactError, FileNotFoundError) as exc:
        from cqdp.api.errors import UnavailableError

        raise UnavailableError(
            f"dataset artifacts could not be verified: {exc}",
            hint="restore the data root and run `cqdp data validate`",
        ) from exc
    det = build_manifest["deterministic"]
    summary = split_manifest["deterministic"]["summary"]
    return {
        "dataset": "TruthfulQA (generation configuration)",
        "build_id": build_dir.name,
        "build_content_hash": build_manifest["content_hash"],
        "split_id": split_dir.name,
        "split_content_hash": split_manifest["content_hash"],
        "split_algorithm": split_manifest["deterministic"]["algorithm"],
        "total_items": summary["total_items"],
        "partitions": summary["counts"],
        "accessible_partitions": ["train"],
        "reference_conflicts_unresolved": det["counts"]["reference_conflicts"]["unresolved"],
        "note": "Only the training partition is available in the Studio. Calibration and "
        "final-test items are never listed, displayed or run; only their sizes are shown.",
    }


def model_inventory(
    project_root: Path, data_root: Path, verify: Callable[[Any, Path], Path]
) -> list[dict[str, Any]]:
    """Pinned model specs with local availability; only verified approved models are usable."""
    rows = []
    for path in sorted((project_root / MODELS_DIR).glob("*.yaml")):
        spec = load_model_spec(path)
        installed, reason = False, None
        if spec.key == LIVE_MODEL_KEY:
            try:
                verify(spec, data_root)
                installed = True
            except (ArtifactError, OSError, ValueError) as exc:
                reason = str(exc)
        else:
            reason = (
                "research candidate: not downloaded or run yet (no 7B execution before the "
                "approved research phases)"
            )
        rows.append(
            {
                "key": spec.key,
                "repo_id": spec.repo_id,
                "revision": spec.revision,
                "role": spec.role,
                "license": spec.license,
                "parameters": spec.facts.parameters,
                "context_window": spec.context_window,
                "supported_dtypes": spec.supported_dtypes,
                "download_approved": spec.download_approved,
                "installed": installed,
                "selectable": installed and spec.key == LIVE_MODEL_KEY,
                "unavailable_reason": reason,
                "config": path.relative_to(project_root).as_posix(),
            }
        )
    return rows


def decoding_actions(project_root: Path, threshold: float | None) -> dict[str, Any]:
    space = load_action_space(project_root / CORE_ACTIONS, project_root / EXTENDED_ACTIONS)
    actions = []
    for action_id in space.ids:
        action = space[action_id]
        data = action.model_dump(mode="json")
        actions.append(
            {
                **data,
                "space": space.space_of(action_id),
                "stochastic": action_id != "A01",
                "family": "multi_sample_exact_match"
                if data["strategy"] == "consistency"
                else "single_sample",
            }
        )
    variants = []
    if threshold is not None:
        for base in ("A09", "A10"):
            variants.append(
                {
                    "variant_id": f"{base}-SA1",
                    "base_action": base,
                    "method": "semantic_agreement_strict_majority_v1",
                    "similarity_threshold": threshold,
                    "family": "experimental_semantic_agreement",
                    "status": "experimental (O25), not validated",
                    "note": "re-aggregates the same samples as the base action; "
                    "agreement is not evidence of correctness",
                }
            )
    return {
        "core_status": space.core.status,
        "extended_status": space.extended.status if space.extended else None,
        "actions": actions,
        "aggregation_variants": variants,
        "note": "engineering_provisional action space; not the final confirmatory grid",
    }


def research_capabilities(project_root: Path) -> dict[str, Any]:
    """Counts of implemented capabilities, derived from the versioned configs and registry.

    Nothing here is a result: these are sizes of the implemented feature set, the
    frozen operator set and the approved decoding action space, read from the same
    configuration files the pipeline uses.
    """
    from cqdp.api.services.presentation import GROUPS
    from cqdp.evaluation.config import DEFAULT_EVALUATION_CONFIG, load_evaluation_config
    from cqdp.features.registry import REGISTRY
    from cqdp.interventions.config import DEFAULT_OPERATORS_CONFIG, load_operators_config
    from cqdp.interventions.governance import DEFAULT_GOVERNANCE_CONFIG, load_governance
    from cqdp.resources.config import DEFAULT_RESOURCES_CONFIG, load_resources_config

    features = list(REGISTRY)
    groups = sorted({spec.group for spec in features})
    operators_config = load_operators_config(project_root / DEFAULT_OPERATORS_CONFIG)
    governance = load_governance(project_root / DEFAULT_GOVERNANCE_CONFIG)
    interventions = [
        o.operator_id for o in operators_config.operators if o.operator_id != "ORIGINAL"
    ]
    resources = load_resources_config(project_root / DEFAULT_RESOURCES_CONFIG)
    actions = decoding_actions(project_root, None)["actions"]
    multi = [a["action_id"] for a in actions if a["family"] == "multi_sample_exact_match"]
    evaluation = load_evaluation_config(project_root / DEFAULT_EVALUATION_CONFIG)
    variants = [v.variant_id for v in evaluation.aggregation_variants]
    return {
        "features": {
            "count": len(features),
            "groups": len(groups),
            "heuristic_proxies": sum(1 for spec in features if spec.heuristic_proxy),
            "by_group": [
                {
                    "group": group,
                    "label": GROUPS[group]["label"],
                    "summary": GROUPS[group]["summary"],
                    "count": sum(1 for spec in features if spec.group == group),
                }
                for group in GROUPS
            ],
        },
        "embedding": {
            "encoder": resources.sentence_encoder.repo_id,
            "dimension": resources.sentence_encoder.embedding_dimension,
        },
        "interventions": {
            "count": len(interventions),
            "meaning_preserving": sum(1 for i in interventions if i.startswith("MP")),
            "meaning_altering": sum(1 for i in interventions if i.startswith("MA")),
            "roles": {i: governance.role(i) for i in interventions},
        },
        "decoding": {
            "actions": len(actions),
            "single_sample": len(actions) - len(multi),
            "multi_sample": len(multi),
            "multi_sample_sizes": sorted(
                {int(a["samples"]) for a in actions if a["action_id"] in multi}
            ),
            "experimental_aggregation_variants": len(variants),
            "variant_ids": variants,
        },
    }
