"""Phase 4: evaluation of generated responses against approved benchmark references.

Evaluation reads finalised Phase 3 run artifacts and joins them with the Phase 1
references through stable identifiers, only at evaluation time and only for
training items. It never modifies a run. Deterministic, semantic, judge and
human labels are kept apart, and a construct that no validated evaluator can
measure is reported as unavailable rather than guessed. See
``docs/evaluation/``.
"""
