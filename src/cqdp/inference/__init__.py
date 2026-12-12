"""Phase 3: frozen generative LLM inference and decoding.

The public, CLI-independent entry points (for the CLI and the future Phase 4.5
dashboard) are :class:`cqdp.inference.engine.InferenceEngine` and the run
functions in :mod:`cqdp.inference.runner`. Heavy libraries (PyTorch,
Transformers) are imported lazily, only by the real backend.
"""
