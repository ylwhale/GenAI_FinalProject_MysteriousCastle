"""Local LLM runtime on llama-cpp-python (GGUF, Metal on Apple Silicon).

One `Llama` instance serves both generation and SemIf-style option scoring.
- Loads in a background thread; `status` is reported to the client.
- A single lock serialises inference; callers give a wait timeout.
- Generation stops at a wall-clock deadline (stopping criterion), so a slow
  request cannot hang the game; the caller then uses a fallback.
- The context is reset before every call so results do not depend on the
  previous request. Qwen3.5 uses hybrid recurrent memory, for which
  llama.cpp cannot remove a partial KV tail (see DEVELOPMENT_LOG.md,
  "prefix reuse").
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("castle.llm")

THINK_OFF = "<think>\n\n</think>\n\n"  # Qwen3.x chat template with enable_thinking=False

# Held around every `Llama(...)` construction in the backend (this file and embeddings.Embedder). While a model loads,
# llama-cpp-python (`_utils.suppress_stdout_stderr`) points the process-wide file descriptors 1 and 2 at /dev/null and
# then restores them, which is not thread-safe. Since v4, Backend.start loads the dialogue model and the embedding model
# in two threads at once; without this lock, the overlap left stdout and stderr on /dev/null for the rest of the process
# or failed the dialogue model's load with "Bad file descriptor" (DEVELOPMENT_LOG.md 11.8).
LLAMA_LOAD_LOCK = threading.Lock()


class LLMUnavailable(RuntimeError):
    pass


class LLMBusy(RuntimeError):
    pass


@dataclass
class GenResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    timed_out: bool = False
    meta: dict = field(default_factory=dict)


def chatml(system: str, user: str, history: list[tuple[str, str]] | None = None, think: bool = False) -> str:
    """Render a Qwen ChatML prompt (matches the GGUF template, thinking disabled)."""
    parts = [f"<|im_start|>system\n{system}<|im_end|>\n"]
    for role, content in history or []:
        parts.append(f"<|im_start|>{role}\n{content}<|im_end|>\n")
    parts.append(f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n")
    if not think:
        parts.append(THINK_OFF)
    return "".join(parts)


class LocalLLM:
    def __init__(self, model_path: str | Path | None, *, n_ctx: int = 4096, n_gpu_layers: int = -1,
                 n_threads: int | None = None, n_batch: int = 512, seed: int = 7, enabled: bool = True):
        self.model_path = Path(model_path) if model_path else None
        self.n_ctx, self.n_gpu_layers, self.n_threads, self.n_batch, self.seed = n_ctx, n_gpu_layers, n_threads, n_batch, seed
        self.enabled = enabled
        self._llm = None
        self._lock = threading.Lock()
        self._grammar_cache: dict[str, object] = {}
        self.status = "disabled" if not enabled else ("missing" if not self.model_path or not self.model_path.is_file() else "idle")
        self.error = ""
        self.load_seconds: float | None = None
        self.stats = {"generations": 0, "scorings": 0, "timeouts": 0, "busy_rejections": 0}

    # --------------------------------------------------------------- loading
    @property
    def name(self) -> str:
        return self.model_path.name if self.model_path else "none"

    @property
    def ready(self) -> bool:
        return self.status == "ready"

    def start_loading(self) -> None:
        if self.status != "idle":
            return
        self.status = "loading"
        threading.Thread(target=self._load, name="llm-loader", daemon=True).start()

    def load_blocking(self) -> None:
        if self.status == "idle":
            self.status = "loading"
            self._load()
        elif self.status == "loading":
            while self.status == "loading":
                time.sleep(0.05)
        if not self.ready:
            raise LLMUnavailable(self.error or self.status)

    def _load(self) -> None:
        try:
            from llama_cpp import Llama
            kwargs = dict(model_path=str(self.model_path), n_ctx=self.n_ctx, n_gpu_layers=self.n_gpu_layers,
                          n_batch=self.n_batch, seed=self.seed, verbose=False, logits_all=False)
            if self.n_threads:
                kwargs["n_threads"] = self.n_threads
            with LLAMA_LOAD_LOCK:  # one model load at a time (see LLAMA_LOAD_LOCK); the time excludes the wait
                started = time.perf_counter()
                self._llm = Llama(**kwargs)
            self.load_seconds = round(time.perf_counter() - started, 2)
            self.status = "ready"
            log.info("model %s loaded in %.2fs", self.name, self.load_seconds)
        except Exception as exc:  # pragma: no cover - depends on local files
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "error"
            log.exception("model load failed")

    def close(self) -> None:
        with self._lock:
            if self._llm is not None:
                self._llm.close()
                self._llm = None
            self.status = "disabled"

    # ------------------------------------------------------------- helpers
    def _acquire(self, wait_s: float):
        if not self.ready:
            raise LLMUnavailable(self.status)
        if not self._lock.acquire(timeout=wait_s):
            self.stats["busy_rejections"] += 1
            raise LLMBusy("model busy")

    def _grammar(self, schema: dict | None):
        if schema is None:
            return None
        key = json.dumps(schema, sort_keys=True)
        if key not in self._grammar_cache:
            from llama_cpp import LlamaGrammar
            self._grammar_cache[key] = LlamaGrammar.from_json_schema(key, verbose=False)
        return self._grammar_cache[key]

    def tokenize(self, text: str) -> list[int]:
        return self._llm.tokenize(text.encode("utf-8"), add_bos=False, special=True)

    # ---------------------------------------------------------- generation
    def generate(self, prompt: str, *, max_tokens: int = 160, temperature: float = 0.7, top_p: float = 0.9,
                 json_schema: dict | None = None, timeout_s: float = 25.0, wait_s: float = 20.0,
                 seed: int | None = None, stop: list[str] | None = None) -> GenResult:
        self._acquire(wait_s)
        try:
            started = time.perf_counter()
            deadline = started + timeout_s
            timed_out = {"v": False}

            def stop_at_deadline(_ids, _logits) -> bool:
                if time.perf_counter() > deadline:
                    timed_out["v"] = True
                    return True
                return False

            from llama_cpp import StoppingCriteriaList
            self._llm.reset()
            out = self._llm.create_completion(
                prompt, max_tokens=max_tokens, temperature=temperature, top_p=top_p, repeat_penalty=1.08,
                grammar=self._grammar(json_schema), stop=(stop or []) + ["<|im_end|>"],
                stopping_criteria=StoppingCriteriaList([stop_at_deadline]),
                seed=self.seed if seed is None else seed,
            )
            usage = out.get("usage", {})
            self.stats["generations"] += 1
            if timed_out["v"]:
                self.stats["timeouts"] += 1
            return GenResult(out["choices"][0]["text"], usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                             round(time.perf_counter() - started, 3), timed_out["v"])
        finally:
            self._lock.release()

    # ------------------------------------------------------- option scoring
    def option_logits(self, prompt: str, options: list[str], wait_s: float = 20.0) -> tuple[list[float], dict]:
        """Next-token logits for single-token `options` after `prompt` (SemIf direct readout)."""
        self._acquire(wait_s)
        try:
            started = time.perf_counter()
            ids = self.tokenize(prompt)
            if len(ids) >= self.n_ctx:
                raise ValueError(f"prompt has {len(ids)} tokens, context is {self.n_ctx}; no truncation allowed")
            slots = []
            for opt in options:
                tok = self._llm.tokenize(opt.encode("utf-8"), add_bos=False, special=False)
                if len(tok) != 1:
                    raise ValueError(f"option {opt!r} is not a single token")
                # SemIf boundary check: appending the letter must not change earlier tokenisation.
                if self.tokenize(prompt + opt) != ids + tok:
                    raise ValueError(f"answer boundary changes tokenisation for {opt!r}")
                slots.append(tok[0])
            if len(set(slots)) != len(slots):
                raise ValueError("option tokens collide")
            import llama_cpp
            import numpy as np
            self._llm.reset()
            self._llm.eval(ids)
            # logits_all=False: read the last position directly from the context.
            pointer = llama_cpp.llama_get_logits_ith(self._llm._ctx.ctx, -1)
            logits = np.ctypeslib.as_array(pointer, shape=(self._llm.n_vocab(),))
            values = [float(logits[s]) for s in slots]
            self.stats["scorings"] += 1
            return values, {"input_tokens": len(ids), "seconds": round(time.perf_counter() - started, 3)}
        finally:
            self._lock.release()

    def info(self) -> dict:
        return {"status": self.status, "model": self.name, "error": self.error, "load_seconds": self.load_seconds,
                "n_ctx": self.n_ctx, "n_gpu_layers": self.n_gpu_layers, **self.stats}


def make_llm_from_env(model_path: Path | None, enabled: bool = True) -> LocalLLM:
    return LocalLLM(model_path, n_ctx=int(os.environ.get("MC_N_CTX", 4096)),
                    n_gpu_layers=int(os.environ.get("MC_GPU_LAYERS", -1)), enabled=enabled)
