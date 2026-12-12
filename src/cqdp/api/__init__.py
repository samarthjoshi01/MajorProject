"""CQDP Research Studio integration API (Phase 4.5).

A thin FastAPI layer over the existing research engine. It contains no
inference, feature, intervention or evaluation logic of its own: every value it
returns comes from a stored, checksummed artifact or from a call into the
Phase 2-4 packages (``cqdp.evaluation.api``, ``cqdp.inference.engine``,
``cqdp.features``, ``cqdp.interventions``, ``cqdp.phase2.usable``).

Needs the optional ``studio`` extra (FastAPI, Uvicorn). Recorded mode needs only
the restored data root; live generation needs the ``inference`` extra and the
verified local Qwen2.5-0.5B-Instruct checkpoint; query analysis needs the
``nlp`` and ``embeddings`` extras and the fetched spaCy model and MiniLM encoder.
"""

API_VERSION = "0.45.0"
PRODUCT_NAME = "CQDP Research Studio"
