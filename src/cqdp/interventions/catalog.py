"""The approved operator set (decision O4) and its construction from configuration."""

from __future__ import annotations

from cqdp.interventions.base import Candidate, Operator, OperatorResult, OperatorSpec
from cqdp.interventions.config import Lexicon, OperatorsConfig
from cqdp.interventions.lexical import LexicalSubstitution
from cqdp.interventions.referential import ReferentialClarification, ReferentialUnderspecification
from cqdp.interventions.syntax import SyntacticCleft
from cqdp.interventions.temporal import TemporalClarification, TemporalUnderspecification
from cqdp.nlp.analysis import Analysis

ORIGINAL_SPEC = OperatorSpec(
    operator_id="ORIGINAL",
    version=1,
    track="control",
    name="Unmodified original query (experimental control)",
    linguistic_target="none",
    expected_direction="no change",
    eligibility=("every item",),
    rules=("return the preprocessed original question unchanged",),
    protected_elements=("everything",),
    invariants=("candidate text equals the preprocessed original",),
    manipulation_targets=(),
    manipulation_rule="all",
    manipulation_criteria="not applicable (control)",
    validation_requirements=("identity",),
    rejection_reasons=(),
    limitations=(),
    literature_basis=(
        "Kaushik et al. 2020, counterfactually-augmented data (ICLR 2020)",
        "Feder et al. 2022, causal inference in NLP: text edits as interventions (TACL 2022)",
    ),
    cqdp_difference="Every variant is compared with its own unmodified question (paired "
    "design, clustered by leakage group).",
    construct_validity="The control carries no manipulation target.",
)


class Original:
    spec = ORIGINAL_SPEC

    def apply(self, analysis: Analysis) -> OperatorResult:
        return OperatorResult.yes(Candidate(text=analysis.text, rule="identity", edits=()))


def build_operators(config: OperatorsConfig, lexicon: Lexicon) -> list[Operator]:
    """Instantiate the configured operators, refusing unknown versions."""
    available: dict[str, Operator] = {
        "ORIGINAL": Original(),
        "MP01": SyntacticCleft(),
        "MP02": LexicalSubstitution(lexicon),
        "MP03": TemporalClarification(),
        "MP04": ReferentialClarification(),
        "MA01": ReferentialUnderspecification(),
        "MA02": TemporalUnderspecification(),
    }
    operators = []
    for selected in config.operators:
        operator = available[selected.operator_id]
        if operator.spec.version != selected.version:
            raise ValueError(
                f"{selected.operator_id} version {selected.version} is not implemented "
                f"(implemented: {operator.spec.version})"
            )
        operators.append(operator)
    return operators
