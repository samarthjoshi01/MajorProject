"""Record real en_core_web_sm analyses of the SYNTHETIC test sentences.

Run manually after `cqdp resources fetch --only spacy`:

    uv run python tests/fixtures/record_parses.py

It parses every sentence in ``parse_sentences.SENTENCES``, applies every
operator, parses each candidate, and writes ``recorded_parses.json``. The
offline test suite replays these recorded parses, so operator and feature
tests exercise genuine model output without loading spaCy; the resource-backed
test ``test_recorded_parses_match_live_model`` re-parses every text and fails
if the live model disagrees with the recording.

All sentences are invented for testing; none comes from TruthfulQA.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from parse_sentences import SENTENCES  # noqa: E402

from cqdp.config import load_config, resolve_runtime_paths  # noqa: E402
from cqdp.interventions.catalog import build_operators  # noqa: E402
from cqdp.interventions.config import load_lexicon, load_operators_config  # noqa: E402
from cqdp.nlp.analysis import SpacyAnalyzer, analysis_to_dict, spacy_analyzer_id  # noqa: E402
from cqdp.phase2.context import installed_version  # noqa: E402
from cqdp.resources.config import load_resources_config  # noqa: E402
from cqdp.resources.store import verify_spacy_model  # noqa: E402

OUTPUT = HERE / "recorded_parses.json"


def main() -> None:
    root = HERE.parents[1]
    project = load_config(root / "configs" / "base.yaml")
    data_root = resolve_runtime_paths(project, root).data_root
    resources = load_resources_config(root / "configs" / "resources" / "resources_v1.yaml")
    model = resources.spacy_model
    version = installed_version("spacy") or "unknown"
    analyzer = SpacyAnalyzer(
        verify_spacy_model(model, data_root), spacy_analyzer_id(model.label, model.sha256, version)
    )
    config = load_operators_config(root / "configs" / "interventions" / "operators_v1.yaml")
    operators = build_operators(config, load_lexicon(config, root))
    texts = list(dict.fromkeys(SENTENCES))
    analyses = {a.text: a for a in analyzer.analyze_many(texts)}
    pending = []
    for text in texts:
        for operator in operators:
            result = operator.apply(analyses[text])
            if result.candidate is not None and result.candidate.text not in analyses:
                pending.append(result.candidate.text)
    for a in analyzer.analyze_many(list(dict.fromkeys(pending))):
        analyses[a.text] = a
    payload = {
        "note": "Recorded en_core_web_sm parses of SYNTHETIC sentences; regenerate with "
        "tests/fixtures/record_parses.py after any operator or model change.",
        "analyzer_id": analyzer.analyzer_id,
        "analyses": [analysis_to_dict(analyses[t]) for t in sorted(analyses)],
    }
    OUTPUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"recorded {len(analyses)} analyses to {OUTPUT.name}")


if __name__ == "__main__":
    main()
