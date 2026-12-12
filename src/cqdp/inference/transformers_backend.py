"""Real inference with a frozen causal language model through Hugging Face Transformers.

* Loads only verified local files (``local_files_only=True``), safetensors only,
  ``trust_remote_code=False``, with the Hugging Face libraries switched offline.
* The model is put in evaluation mode, every parameter has ``requires_grad=False``,
  and generation runs under ``torch.inference_mode()``. Nothing is trained.
* The checkpoint's own generation defaults are replaced by a neutral
  configuration holding only its BOS, EOS and padding tokens, and every
  generation passes a complete explicit configuration
  (:func:`cqdp.inference.decoding.explicit_parameters`). For each action the
  logits processors Transformers really builds are compared with the expected
  list; any difference is an error.
* Batch size 1 without padding; the attention mask is all ones. Only the tokens
  after the prompt are decoded as the answer.
* The tokenizer is loaded eagerly (prompts can be rendered and hashed without
  the weights); the weights are loaded on the first generation.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from cqdp.data.artifacts import file_sha256
from cqdp.hashing import sha256_hex
from cqdp.inference.backend import GenerationFailure, RawGeneration
from cqdp.inference.config import Device, Dtype, ModelSpec
from cqdp.inference.decoding import DecodingConfigError, expected_processors
from cqdp.inference.models import files_sha256, verify_model
from cqdp.inference.prompting import RenderedPrompt
from cqdp.inference.schemas import ModelIdentity
from cqdp.phase2.context import installed_version, offline_environment

SOFTWARE = ("torch", "transformers", "tokenizers", "safetensors")


class InferenceUnavailableError(RuntimeError):
    """PyTorch or Transformers is missing, or the requested device or dtype is unusable."""


def _torch() -> Any:
    try:
        import torch
    except ImportError as exc:
        raise InferenceUnavailableError(
            "PyTorch is not installed; install the inference extra: uv sync --extra inference"
        ) from exc
    return torch


def _transformers() -> Any:
    try:
        import transformers
    except ImportError as exc:
        raise InferenceUnavailableError(
            "Transformers is not installed; install the inference extra: uv sync --extra inference"
        ) from exc
    return transformers


class TransformersBackend:
    def __init__(
        self,
        model_dir: Path,
        identity_facts: dict[str, Any],
        *,
        device: Device,
        dtype: Dtype,
        num_threads: int | None = None,
        tokenizer: Any = None,
        model: Any = None,
    ) -> None:
        offline_environment()
        self.torch = _torch()
        self.transformers = _transformers()
        self.transformers.utils.logging.disable_progress_bar()
        self.model_dir = model_dir
        self.device = device
        self.dtype = dtype
        self.num_threads = num_threads
        self._facts = identity_facts
        if device == "cuda" and not self.torch.cuda.is_available():
            raise InferenceUnavailableError("device cuda requested but CUDA is not available")
        if num_threads is not None:
            self.torch.set_num_threads(num_threads)
        self.tokenizer = tokenizer or self.transformers.AutoTokenizer.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False
        )
        template = getattr(self.tokenizer, "chat_template", None)
        if not isinstance(template, str) or not template:
            raise InferenceUnavailableError("the tokenizer has no native chat template")
        self.chat_template_sha256 = sha256_hex(template.encode("utf-8"))
        gen_defaults = self._checkpoint_generation_defaults()
        eos = gen_defaults.get("eos_token_id", self.tokenizer.eos_token_id)
        self.eos_ids: tuple[int, ...] = tuple(eos if isinstance(eos, list) else [eos])
        pad = gen_defaults.get("pad_token_id")
        if pad is None:
            pad = (
                self.tokenizer.pad_token_id
                if self.tokenizer.pad_token_id is not None
                else self.eos_ids[0]
            )
        self.pad_id = int(pad)
        self.bos_id = gen_defaults.get("bos_token_id")
        self.checkpoint_generation_defaults = gen_defaults
        self._model = model
        self._load_s: float | None = None if model is None else 0.0
        self.deterministic_settings: dict[str, Any] = {}
        self._identity = ModelIdentity(
            backend="transformers",
            repo_id=identity_facts["repo_id"],
            revision=identity_facts["revision"],
            tokenizer_revision=identity_facts["revision"],
            files_sha256=identity_facts["files_sha256"],
            model_config_sha256=identity_facts["model_config_sha256"],
            chat_template_sha256=self.chat_template_sha256,
            device_type=device,
            dtype=dtype,
            quantization="none",
            software={p: installed_version(p) for p in SOFTWARE},
        )

    # --- construction ---------------------------------------------------------------

    @classmethod
    def from_spec(
        cls,
        spec: ModelSpec,
        data_root: Path,
        *,
        device: Device,
        dtype: Dtype,
        num_threads: int | None = None,
    ) -> TransformersBackend:
        if dtype not in spec.supported_dtypes.get(device, []):
            raise InferenceUnavailableError(
                f"{spec.key} does not support dtype {dtype} on {device} "
                f"(supported: {spec.supported_dtypes.get(device, [])})"
            )
        directory = verify_model(spec, data_root)
        facts = {
            "repo_id": spec.repo_id,
            "revision": spec.revision,
            "files_sha256": files_sha256(spec),
            "model_config_sha256": file_sha256(directory / "config.json"),
            "architecture": spec.facts.architecture,
            "parameters": spec.facts.parameters,
        }
        return cls(directory, facts, device=device, dtype=dtype, num_threads=num_threads)

    def _checkpoint_generation_defaults(self) -> dict[str, Any]:
        path = self.model_dir / "generation_config.json"
        if not path.is_file():
            return {}
        data = json.loads(path.read_bytes())
        return dict(data) if isinstance(data, dict) else {}

    @property
    def identity(self) -> ModelIdentity:
        return self._identity

    @property
    def synthetic(self) -> bool:
        return False

    @property
    def load_s(self) -> float | None:
        return self._load_s

    @property
    def model(self) -> Any:
        if self._model is None:
            self._model = self._load_model()
        return self._model

    def _load_model(self) -> Any:
        torch = self.torch
        start = time.perf_counter()
        torch.use_deterministic_algorithms(True, warn_only=True)
        torch.backends.cudnn.benchmark = False
        try:
            model = self.transformers.AutoModelForCausalLM.from_pretrained(
                str(self.model_dir),
                dtype=getattr(torch, self.dtype),
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
            )
        except (OSError, ValueError) as exc:
            raise InferenceUnavailableError(f"could not load the model: {exc}") from exc
        self._prepare(model)
        self._load_s = time.perf_counter() - start
        return model

    def _prepare(self, model: Any) -> None:
        torch = self.torch
        architectures = list(getattr(model.config, "architectures", None) or [])
        expected = self._facts.get("architecture")
        if expected is not None and architectures != [expected]:
            raise InferenceUnavailableError(f"loaded {architectures}, pinned {expected}")
        model.to(self.device)
        model.eval()
        model.requires_grad_(False)
        if any(p.requires_grad for p in model.parameters()):  # pragma: no cover - defensive
            raise InferenceUnavailableError("model parameters are not frozen")
        count = sum(p.numel() for p in model.parameters())
        pinned = self._facts.get("parameters")
        if pinned is not None and count != pinned:
            raise InferenceUnavailableError(f"loaded {count} parameters, pinned {pinned}")
        # Neutral defaults: only special tokens survive from the checkpoint.
        model.generation_config = self.transformers.GenerationConfig(
            bos_token_id=self.bos_id, eos_token_id=list(self.eos_ids), pad_token_id=self.pad_id
        )
        self.deterministic_settings = {
            "torch_deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
            "deterministic_warn_only": True,
            "cudnn_benchmark": False,
            "num_threads": int(torch.get_num_threads()),
            "batch_size": 1,
        }

    def attach_model(self, model: Any) -> None:
        """Use an already-constructed model (tests build tiny random models offline)."""
        self._prepare(model)
        self._model = model
        self._load_s = 0.0

    # --- prompts ----------------------------------------------------------------------

    def render(self, messages: list[dict[str, str]]) -> RenderedPrompt:
        start = time.perf_counter()
        text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        render_s = time.perf_counter() - start
        if not isinstance(text, str):  # pragma: no cover - defensive
            raise GenerationFailure("invalid_output", "chat template did not return text")
        start = time.perf_counter()
        ids = self.tokenizer(text, add_special_tokens=False)["input_ids"]
        tokenize_s = time.perf_counter() - start
        return RenderedPrompt(
            text, tuple(int(i) for i in ids), self.chat_template_sha256, render_s, tokenize_s
        )

    # --- decoding ---------------------------------------------------------------------

    def generation_config(self, params: dict[str, Any]) -> Any:
        values = {k: v for k, v in params.items() if k != "scheme"}
        return self.transformers.GenerationConfig(
            **values,
            bos_token_id=self.bos_id,
            eos_token_id=list(self.eos_ids),
            pad_token_id=self.pad_id,
            return_dict_in_generate=False,
            output_scores=False,
        )

    def verify_decoding(self, params: dict[str, Any], input_tokens: int) -> dict[str, Any]:
        """Effective configuration and logits processors, checked against the intent."""
        model = self.model
        effective, _ = model._prepare_generation_config(self.generation_config(params))
        processors = model._get_logits_processor(
            effective, input_ids_seq_length=input_tokens, device=self.device
        )
        names = [type(p).__name__ for p in processors]
        expected = expected_processors(params)
        if names != expected:
            raise DecodingConfigError(
                f"Transformers would apply {names}; the action requires {expected}"
            )
        keys = (
            "do_sample", "temperature", "top_p", "top_k", "min_p", "typical_p",
            "epsilon_cutoff", "eta_cutoff", "repetition_penalty", "no_repeat_ngram_size",
            "num_beams", "max_new_tokens", "min_new_tokens", "length_penalty",
        )  # fmt: skip
        for key in keys:
            if key in params and getattr(effective, key) != params[key]:
                raise DecodingConfigError(
                    f"effective {key}={getattr(effective, key)!r} differs from {params[key]!r}"
                )
        return {
            "verified": True,
            "processors": names,
            "effective": {k: getattr(effective, k) for k in keys},
            "eos_token_ids": list(self.eos_ids),
            "pad_token_id": self.pad_id,
            "ignored_checkpoint_defaults": {
                k: v
                for k, v in self.checkpoint_generation_defaults.items()
                if k not in ("bos_token_id", "eos_token_id", "pad_token_id", "transformers_version")
            },
        }

    # --- generation -------------------------------------------------------------------

    def _run(
        self, prompt: RenderedPrompt, params: dict[str, Any], seed: int
    ) -> tuple[list[int], float, int | None]:
        torch = self.torch
        model = self.model
        config = self.generation_config(params)
        input_ids = torch.tensor([list(prompt.input_ids)], dtype=torch.long, device=self.device)
        attention = torch.ones_like(input_ids)
        torch.manual_seed(seed)
        if self.device == "cuda":  # pragma: no cover - no GPU in CI
            torch.cuda.manual_seed_all(seed)
            torch.cuda.reset_peak_memory_stats()
            torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(
                input_ids=input_ids, attention_mask=attention, generation_config=config
            )
        if self.device == "cuda":  # pragma: no cover - no GPU in CI
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        gpu_peak = (
            int(torch.cuda.max_memory_allocated()) if self.device == "cuda" else None
        )  # pragma: no branch
        new = [int(t) for t in output[0, input_ids.shape[1] :].tolist()]
        return new, elapsed, gpu_peak

    def warm_up(self, prompt: RenderedPrompt, params: dict[str, Any]) -> float:
        warm = dict(
            params, do_sample=False, temperature=1.0, top_p=1.0, min_p=None, max_new_tokens=4
        )
        _, elapsed, _ = self._run(prompt, warm, 0)
        return elapsed

    def generate(self, prompt: RenderedPrompt, params: dict[str, Any], seed: int) -> RawGeneration:
        torch = self.torch
        oom = getattr(torch, "OutOfMemoryError", MemoryError)
        try:
            new, elapsed, gpu_peak = self._run(prompt, params, seed)
        except (MemoryError, oom) as exc:
            raise GenerationFailure("out_of_memory", type(exc).__name__) from exc
        except RuntimeError as exc:
            raise GenerationFailure("model_error", type(exc).__name__) from exc
        max_new = int(params["max_new_tokens"])
        if new and new[-1] in self.eos_ids:
            termination = "eos"
            content = new[:-1]
        elif len(new) >= max_new:
            termination = "max_new_tokens"
            content = new
        else:
            raise GenerationFailure(
                "invalid_output", "generation stopped before EOS and before the token limit"
            )
        while content and content[-1] == self.pad_id:  # pragma: no cover - batch size 1
            content = content[:-1]
        text = self.tokenizer.decode(content, skip_special_tokens=True)
        return RawGeneration(text, len(new), termination, elapsed, gpu_peak)  # type: ignore[arg-type]
