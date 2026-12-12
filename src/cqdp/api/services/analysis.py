"""Query analysis and controlled interventions over the Phase 2 pipeline.

* Features: ``Phase2Context.extractor`` (the pinned spaCy pipeline, wordfreq and
  the versioned registry). Values are returned exactly as computed; unavailable
  values stay ``None`` with the registry's reason.
* Token cues: membership of each token in the registry's own closed word lists
  and helper functions, so the highlighting explains the counted features
  without computing anything new.
* Embedding: the frozen MiniLM encoder through ``SentenceTransformerEncoder``;
  only its identity, dimension and norm are reported, never a score.
* Interventions: for a training benchmark question, the recorded Phase 2
  validation record (with governance roles and quarantine applied by
  ``cqdp.phase2.usable.select_usable``); for any other question, the frozen
  operator is applied ad hoc with the same automated checks and manipulation
  check, labelled as unaudited and never usable in an experiment.

No hallucination-risk score, radar chart or composite complexity index is
produced: the learned risk model does not exist before Phase 6.
"""

from __future__ import annotations

import difflib
import math
import threading
from functools import cached_property
from pathlib import Path
from typing import Any

from cqdp.api.errors import ForbiddenScopeError, InvalidInputError, NotFoundError, UnavailableError
from cqdp.api.services.presentation import FEATURES, GROUPS

GROUP_ORDER = tuple(GROUPS)


def _phase2_args(project_root: Path) -> Any:
    from cqdp.data.commands import DEFAULT_DATA_CONFIG, DEFAULT_PROJECT_CONFIG, DEFAULT_SPLIT_CONFIG
    from cqdp.interventions.config import DEFAULT_OPERATORS_CONFIG
    from cqdp.interventions.governance import DEFAULT_GOVERNANCE_CONFIG
    from cqdp.phase2.context import Phase2Args
    from cqdp.resources.config import DEFAULT_RESOURCES_CONFIG

    def r(p: Path) -> Path:
        return p if p.is_absolute() else project_root / p

    return Phase2Args(
        project_config=r(DEFAULT_PROJECT_CONFIG),
        data_config=r(DEFAULT_DATA_CONFIG),
        split_config=r(DEFAULT_SPLIT_CONFIG),
        resources_config=r(DEFAULT_RESOURCES_CONFIG),
        operators_config=r(DEFAULT_OPERATORS_CONFIG),
        governance_config=r(DEFAULT_GOVERNANCE_CONFIG),
    )


class QueryAnalysisService:
    """Lazily built: spaCy, wordfreq and the encoder load on first use only."""

    def __init__(self, project_root: Path, *, max_chars: int = 500) -> None:
        self.project_root = project_root
        self.max_chars = max_chars
        self._lock = threading.Lock()
        self._encoder: Any = None

    @cached_property
    def ctx(self) -> Any:
        try:
            from cqdp.phase2.context import Phase2Context

            return Phase2Context(_phase2_args(self.project_root), self.project_root)
        except ImportError as exc:  # pragma: no cover - extras missing
            raise UnavailableError(
                "query analysis needs the nlp extra",
                hint="uv sync --locked --extra nlp --extra embeddings --extra studio",
            ) from exc

    def _extractor(self) -> Any:
        try:
            return self.ctx.extractor
        except Exception as exc:
            raise UnavailableError(
                f"the linguistic pipeline is unavailable: {exc}",
                hint="run `uv run cqdp resources fetch` once (spaCy model and MiniLM encoder)",
            ) from exc

    def _check(self, question: str) -> str:
        text = question.strip()
        if not text:
            raise InvalidInputError("the question is empty")
        if len(text) > self.max_chars:
            raise InvalidInputError(f"the question is longer than {self.max_chars} characters")
        return text

    # --- features ----------------------------------------------------------------------

    def feature_rows(self, features: Any) -> list[dict[str, Any]]:
        from cqdp.features.registry import REGISTRY

        rows = []
        for spec in REGISTRY:
            label, plain = FEATURES[spec.feature_id]
            value = features.values[spec.feature_id]
            rows.append(
                {
                    "feature_id": spec.feature_id,
                    "group": spec.group,
                    "label": label,
                    "explanation": plain,
                    "definition": spec.computation,
                    "units": spec.units,
                    "dtype": spec.dtype,
                    "expected_range": spec.expected_range,
                    "value": value,
                    "missing_reason": features.unavailable.get(spec.feature_id),
                    "heuristic_proxy": spec.heuristic_proxy,
                    "failure_modes": spec.failure_modes,
                }
            )
        return rows

    def token_cues(self, analysis: Any) -> list[dict[str, Any]]:
        from cqdp.features import lexicons as lx
        from cqdp.features import registry as reg
        from cqdp.nlp.analysis import WH_TAGS

        negation = {t.i for t in reg.negation_tokens(analysis)}
        third = {t.i for t in reg.third_person(analysis)}
        unanchored = {t.i for t in reg.unanchored_pronouns(analysis)}
        entity_of: dict[int, str] = {}
        for entity in analysis.entities:
            for i in range(entity.start, entity.end):
                entity_of[i] = entity.label
        out = []
        for token in analysis.tokens:
            lower = token.lower
            cues = []
            if token.i in negation:
                cues.append("negation")
            if token.i in entity_of:
                cues.append("entity")
            if token.i in unanchored:
                cues.append("unanchored_pronoun")
            elif token.i in third:
                cues.append("third_person_pronoun")
            if lower in lx.DEMONSTRATIVES:
                cues.append("demonstrative")
            if lower in lx.SECOND_PERSON:
                cues.append("second_person")
            if lower in lx.SPATIAL_DEICTIC:
                cues.append("spatial_deictic")
            if reg.is_year(token) or lower in lx.RELATIVE_TIME:
                cues.append("temporal")
            if (lower in lx.WH_WORDS and token.i == 0) or token.tag in WH_TAGS:
                cues.append("wh_word")
            if lower in lx.CONDITIONALS:
                cues.append("conditional")
            if lower in lx.RESTRICTIVE:
                cues.append("restrictive")
            if lower in lx.GROUNDING:
                cues.append("grounding")
            if token.tag in ("JJS", "RBS"):
                cues.append("superlative")
            out.append(
                {
                    "i": token.i,
                    "text": token.text,
                    "whitespace": token.whitespace,
                    "lemma": token.lemma,
                    "pos": token.pos,
                    "tag": token.tag,
                    "dep": token.dep,
                    "head": token.head,
                    "entity": entity_of.get(token.i),
                    "is_punct": token.is_punct,
                    "cues": cues,
                }
            )
        return out

    def encoder(self) -> Any:
        with self._lock:
            if self._encoder is None:
                try:
                    from cqdp.embeddings.encoder import SentenceTransformerEncoder
                    from cqdp.phase2.context import installed_version
                    from cqdp.resources.store import verify_sentence_encoder

                    resource = self.ctx.resources.sentence_encoder
                    model_dir = verify_sentence_encoder(resource, self.ctx.data_root)
                    versions = {
                        p: installed_version(p)
                        for p in ("torch", "transformers", "sentence-transformers", "tokenizers")
                    }
                    self._encoder = SentenceTransformerEncoder(model_dir, resource, versions)
                except Exception as exc:
                    raise UnavailableError(
                        f"the sentence encoder is unavailable: {exc}",
                        hint="run `uv run cqdp resources fetch` and install the embeddings extra",
                    ) from exc
            return self._encoder

    def embedding_info(self, text: str) -> dict[str, Any]:
        resource = self.ctx.resources.sentence_encoder
        info: dict[str, Any] = {
            "encoder": resource.repo_id,
            "revision": resource.revision,
            "dimension": resource.embedding_dimension,
            "max_seq_length": resource.max_seq_length,
            "available": False,
        }
        try:
            encoder = self.encoder()
        except UnavailableError as exc:
            info["reason"] = exc.message
            return info
        batch = encoder.encode([text])
        vector = batch.vectors[0]
        norm = math.sqrt(sum(v * v for v in vector))
        settings = encoder.settings
        info.update(
            {
                "available": True,
                "encoder_id": encoder.encoder_id,
                "dimension": len(vector),
                "l2_norm": round(norm, 6),
                "normalized": abs(norm - 1.0) < 1e-3,
                "normalization": "L2 normalisation in the pinned sentence-transformers pipeline"
                if settings.get("normalize", True)
                else "none",
                "input_tokens": batch.token_lengths[0],
                "truncated": batch.truncated[0],
                "note": "Frozen MiniLM embedding used as a query representation; it is not a "
                "score and is not interpreted on its own.",
            }
        )
        return info

    def analyze(self, question: str, *, include_embedding: bool = True) -> dict[str, Any]:
        from cqdp.features.extract import query_key
        from cqdp.nlp.analysis import preprocess_query

        text = self._check(question)
        extractor = self._extractor()
        cleaned = preprocess_query(text)
        analysis = self.ctx.analyzer.analyze_many([cleaned])[0]
        features = extractor.from_analysis(analysis)
        groups = []
        rows = self.feature_rows(features)
        for group in GROUP_ORDER:
            members = [r for r in rows if r["group"] == group]
            groups.append({"group": group, **GROUPS[group], "features": members})
        return {
            "question": cleaned,
            "query_key": query_key(cleaned),
            "registry_version": features.registry_version,
            "feature_set_id": extractor.feature_set_id,
            "analyzer_id": extractor.analyzer_id,
            "frequency_id": extractor.frequency_id,
            "feature_count": len(rows),
            "missing_count": sum(1 for r in rows if r["value"] is None),
            "groups": groups,
            "tokens": self.token_cues(analysis),
            "entities": [
                {"start": e.start, "end": e.end, "label": e.label, "text": e.text}
                for e in analysis.entities
            ],
            "embedding": self.embedding_info(cleaned) if include_embedding else None,
            "notice": "Explicit linguistic features only. They are not a hallucination-risk "
            "estimate; no risk model exists before Phase 6.",
        }

    # --- interventions -----------------------------------------------------------------

    @cached_property
    def operators(self) -> dict[str, Any]:
        return {op.spec.operator_id: op for op in self.ctx.operators}

    def operator_catalog(self) -> list[dict[str, Any]]:
        governance = self.ctx.governance
        out = []
        for operator_id, op in self.operators.items():
            spec = op.spec
            out.append(
                {
                    "operator_id": operator_id,
                    "version": spec.version,
                    "name": spec.name,
                    "track": spec.track,
                    "role": governance.role(operator_id),
                    "meaning": "control"
                    if spec.track == "control"
                    else "meaning_preserving"
                    if spec.track == "primary_meaning_preserving"
                    else "meaning_altering",
                    "linguistic_target": spec.linguistic_target,
                    "expected_direction": spec.expected_direction,
                    "eligibility": list(spec.eligibility),
                    "limitations": list(spec.limitations),
                    "manipulation_targets": spec.describe()["manipulation_targets"],
                }
            )
        return out

    @cached_property
    def _recorded(self) -> tuple[list[Any], dict[str, dict[str, Any]], dict[str, Any], str]:
        from cqdp.phase2.stages import (
            features_dir_for,
            load_features,
            load_validation,
            validation_dir_for,
        )
        from cqdp.phase2.usable import load_usable  # noqa: F401  (documents the governed path)

        try:
            directory = validation_dir_for(self.ctx, "train")
            statuses, manipulation, _leakage = load_validation(directory)
            features, _ = load_features(features_dir_for(self.ctx, "train"))
        except Exception as exc:
            raise UnavailableError(
                f"the recorded Phase 2 interventions could not be loaded: {exc}",
                hint="restore the data root (interventions/) and run "
                "`cqdp interventions validate --sample train`",
            ) from exc
        by_variant = {row["variant_id"]: row for row in manipulation}
        return statuses, by_variant, features, directory.name

    def _governed_state(self, record: Any) -> dict[str, Any]:
        from cqdp.phase2.usable import ANALYSIS_ROLES, select_usable

        governance = self.ctx.governance
        quarantined = {q.variant_id: q for q in governance.quarantine}
        usable_in = [
            analysis
            for analysis in ANALYSIS_ROLES
            if select_usable([record], governance, analysis).records  # type: ignore[arg-type]
        ]
        entry = quarantined.get(record.variant_id) if record.variant_id else None
        return {
            "role": governance.role(record.operator_id),
            "quarantined": entry is not None,
            "quarantine_reason": None if entry is None else entry.reason,
            "usable_in": usable_in,
        }

    def _diff(self, before: str, after: str) -> list[dict[str, str]]:
        a, b = before.split(), after.split()
        out: list[dict[str, str]] = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
            if op == "equal":
                out.append({"op": "equal", "text": " ".join(a[i1:i2])})
            if op in ("delete", "replace"):
                out.append({"op": "delete", "text": " ".join(a[i1:i2])})
            if op in ("insert", "replace"):
                out.append({"op": "insert", "text": " ".join(b[j1:j2])})
        return out

    def _changed_features(self, original: Any, candidate: Any) -> list[dict[str, Any]]:
        from cqdp.interventions.manipulation import feature_deltas

        deltas, categorical = feature_deltas(original, candidate)
        out = []
        for feature_id, delta in deltas.items():
            if delta is not None and delta != 0:
                out.append(
                    {
                        "feature_id": feature_id,
                        "label": FEATURES[feature_id][0],
                        "before": original.values[feature_id],
                        "after": candidate.values[feature_id],
                        "delta": round(delta, 6),
                    }
                )
        for feature_id, changed in categorical.items():
            if changed:
                out.append(
                    {
                        "feature_id": feature_id,
                        "label": FEATURES[feature_id][0],
                        "before": original.values[feature_id],
                        "after": candidate.values[feature_id],
                        "delta": None,
                    }
                )
        return out

    def recorded_intervention(self, item_id: str, operator_id: str) -> dict[str, Any]:
        from cqdp.features.extract import query_key

        if operator_id not in self.operators:
            raise NotFoundError(f"unknown operator {operator_id!r}")
        statuses, manipulation, features, validation_id = self._recorded
        record = next(
            (s for s in statuses if s.item_id == item_id and s.operator_id == operator_id), None
        )
        if record is None:
            raise ForbiddenScopeError(
                "no recorded intervention for this item",
                hint="recorded interventions exist for training questions only",
            )
        state = self._governed_state(record)
        base = {
            "mode": "recorded",
            "source": {"artifact": "phase2 validation", "validation_id": validation_id},
            "item_id": item_id,
            "operator": next(o for o in self.operator_catalog() if o["operator_id"] == operator_id),
            "original_question": record.original_question_preprocessed,
            "validation_state": record.validation_state,
            "audit_status": record.audit_status,
            "human_validation": "human_validated"
            if record.validation_state == "human_validated"
            else "pending",
            **state,
        }
        if record.transformed_question is None:
            return {
                **base,
                "applicable": False,
                "inapplicability_reasons": list(record.inapplicability_reasons),
                "transformed_question": None,
            }
        original = features[query_key(record.original_question_preprocessed)]
        candidate = features[query_key(record.transformed_question)]
        manip = manipulation.get(record.variant_id, {})
        return {
            **base,
            "applicable": True,
            "variant_id": record.variant_id,
            "transformed_question": None if state["quarantined"] else record.transformed_question,
            "withheld": state["quarantined"],
            "diff": []
            if state["quarantined"]
            else self._diff(record.original_question_preprocessed, record.transformed_question),
            "automated_checks": record.automated_checks,
            "automated_check_status": record.automated_check_status,
            "manipulation_check": {
                "status": record.manipulation_check_status,
                "targets": manip.get("targets", []),
            },
            "leakage_finding": record.leakage_finding,
            "rejection_reasons": list(record.rejection_reasons),
            "changed_features": []
            if state["quarantined"]
            else self._changed_features(original, candidate),
            "semantic_relation": record.semantic_relation,
        }

    def adhoc_intervention(self, question: str, operator_id: str) -> dict[str, Any]:
        from cqdp.interventions.checks import run_checks
        from cqdp.interventions.manipulation import check_manipulation
        from cqdp.nlp.analysis import preprocess_query

        if operator_id not in self.operators:
            raise NotFoundError(f"unknown operator {operator_id!r}")
        text = preprocess_query(self._check(question))
        extractor = self._extractor()
        operator = self.operators[operator_id]
        spec = operator.spec
        catalog = next(o for o in self.operator_catalog() if o["operator_id"] == operator_id)
        analysis = self.ctx.analyzer.analyze_many([text])[0]
        result = operator.apply(analysis)
        base = {
            "mode": "ad_hoc",
            "operator": catalog,
            "original_question": text,
            "human_validation": "not_applicable_unaudited",
            "usable_in": [],
            "quarantined": False,
            "role": catalog["role"],
            "notice": "Exploratory transformation of a custom question: not human validated, not "
            "stored and never usable in an experiment. The leakage check needs benchmark "
            "reference answers, so it is not run.",
        }
        if result.candidate is None:
            reasons = list(result.inapplicable.reasons) if result.inapplicable else ["unspecified"]
            return {
                **base,
                "applicable": False,
                "inapplicability_reasons": reasons,
                "transformed_question": None,
            }
        candidate = result.candidate
        candidate_analysis = self.ctx.analyzer.analyze_many([candidate.text])[0]
        checks = run_checks(spec, analysis, candidate_analysis, candidate)
        original_features = extractor.from_analysis(analysis)
        candidate_features = extractor.from_analysis(candidate_analysis)
        manipulation = check_manipulation(spec, original_features, candidate_features)
        failed = [c for c in checks if not c.passed]
        return {
            **base,
            "applicable": True,
            "transformed_question": candidate.text,
            "withheld": False,
            "diff": self._diff(text, candidate.text),
            "rule": candidate.rule,
            "automated_checks": [c.as_dict() for c in checks],
            "automated_check_status": "failed" if failed else "passed",
            "manipulation_check": {
                "status": manipulation.status,
                "targets": [t.as_dict() for t in manipulation.targets],
            },
            "leakage_finding": "not_run",
            "validation_state": "unaudited_ad_hoc",
            "changed_features": self._changed_features(original_features, candidate_features),
            "semantic_relation": {
                "control": "identity",
                "primary_meaning_preserving": "equivalence_hypothesized",
                "secondary_meaning_altering": "meaning_altered_by_design",
            }[spec.track],
        }
