"""The operator and feature reference pages must not drift from the code."""

from __future__ import annotations

from conftest import PROJECT_ROOT
from cqdp.features.registry import GROUP_LITERATURE, REGISTRY, registry_hash
from phase2_support import operators

FEATURE_DOC = PROJECT_ROOT / "docs" / "features" / "feature_registry.md"
OPERATOR_DOC = PROJECT_ROOT / "docs" / "interventions" / "operators.md"


def test_feature_doc_lists_every_feature_group_and_the_current_hash() -> None:
    text = FEATURE_DOC.read_text(encoding="utf-8")
    assert registry_hash() in text
    for spec in REGISTRY:
        assert f"`{spec.feature_id}` v{spec.version}" in text
    for group in GROUP_LITERATURE:
        assert f"| `{group}` |" in text


def test_operator_doc_lists_every_configured_operator_with_its_literature() -> None:
    text = OPERATOR_DOC.read_text(encoding="utf-8")
    for op in operators().values():
        spec = op.spec
        assert f"## {spec.operator_id} v{spec.version}:" in text
        for reason in spec.rejection_reasons:
            assert f"`{reason}`" in text
        for basis in spec.literature_basis:
            assert basis.replace("|", "\\|") in text


def test_operator_doc_shows_the_current_analysis_roles() -> None:
    from cqdp.interventions.governance import load_governance

    text = OPERATOR_DOC.read_text(encoding="utf-8")
    governance = load_governance(PROJECT_ROOT / "configs" / "interventions" / "governance_v1.yaml")
    for operator_id, role in governance.roles.items():
        assert f"| {operator_id} |" in text
        assert f"- **Analysis role:** {role}" in text
    for entry in governance.quarantine:
        assert entry.variant_id in text
