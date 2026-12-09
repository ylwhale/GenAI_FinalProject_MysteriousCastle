"""Local sentence embeddings for semantic retrieval (Lectures 3, 5 and 8: embeddings, cosine similarity).

The model is BAAI's pretrained bge-small-en-v1.5 (MIT licence; 33M parameters, 384 dimensions, CLS pooling), as the
Q8_0 GGUF conversion by CompendiumLabs, run through llama.cpp (llama-cpp-python, already the game's inference library).
It is the small sibling of the bge-base GGUF the Lecture 5 RAG demo embeds with. Nothing is trained here: the model is
used as published, as a "text-to-vector" encoder.

Vectors are L2-normalised, so an inner product is the cosine similarity (Lecture 5, "Why the cosine?"). The model runs
on the CPU (no Metal layers), so it does not compete with the dialogue model for the GPU. Measured in E12 (EVALUATION.md §6.13):
embedding and searching one query took 2.3 ms at the median (p95 4.7 ms) on its own, and 3.9 ms at the median inside game
turns (p95 149 ms, the slowest 1.4 s; what slowed the few slow turns was not recorded).
Every call is local; the model file is found on disk (backend/paths.find_embedding_model) and nothing is downloaded.
"""
from __future__ import annotations

import hashlib
import logging
import threading
import time
from pathlib import Path

import numpy as np

from .llm import LLAMA_LOAD_LOCK

log = logging.getLogger("castle.embeddings")

# bge v1.5's instruction for short queries that look for passages (the model card's recommendation for retrieval).
# Kept by the pre-registered rule on the E12 development split only: dev semantic Hit@3 0.762 with it, 0.667 without
# (eval/results/e12_dev.json; EVALUATION.md §6.13).
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


class EmbeddingUnavailable(RuntimeError):
    """The embedding model could not be loaded or used; callers fall back to BM25."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def normalize(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype="float32")
    if vectors.ndim == 1:
        vectors = vectors[None, :]
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.all(np.isfinite(vectors)) or np.any(norms == 0):
        raise EmbeddingUnavailable("embedding is not a finite non-zero vector")
    return vectors / norms


class Embedder:
    """A bge GGUF loaded once; `embed_query` and `embed_passages` return normalised float32 rows."""

    def __init__(self, path: Path, n_threads: int = 4, query_instruction: str = QUERY_INSTRUCTION):
        self.path = Path(path)
        if not self.path.is_file():
            raise EmbeddingUnavailable(f"no embedding model at {self.path}")
        try:
            from llama_cpp import Llama
            with LLAMA_LOAD_LOCK:  # not at the same time as the dialogue model's load (llm.LLAMA_LOAD_LOCK)
                started = time.perf_counter()
                # n_threads_batch too: embedding a text is a batch decode, and llama-cpp-python's default for it is
                # every core (10 on the M4). Those threads meet at a barrier after each operation, so one busy core
                # stalls them all: next to the running game, a query took 0.56-1.64 s instead of a few ms
                # (DEVELOPMENT_LOG.md 11.8). The vectors are the same for any thread count.
                self._model = Llama(model_path=str(self.path), embedding=True, n_ctx=512, n_gpu_layers=0,
                                    n_threads=n_threads, n_threads_batch=n_threads, verbose=False)
        except Exception as exc:  # a missing library, a corrupt file: semantic retrieval is optional
            raise EmbeddingUnavailable(f"embedding model failed to load: {exc}") from exc
        self.dim = int(self._model.n_embd())
        self.name = self.path.name
        self.sha256 = file_sha256(self.path)
        self.query_instruction = query_instruction
        self.load_seconds = round(time.perf_counter() - started, 3)
        self._lock = threading.Lock()

    def _embed_one(self, text: str) -> np.ndarray:
        with self._lock:
            try:
                vec = self._model.embed(text, truncate=True)
            except Exception as exc:
                raise EmbeddingUnavailable(f"embedding failed: {exc}") from exc
        return normalize(np.asarray(vec, dtype="float32"))[0]

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        # One text per call, so a vector never depends on what else was in the batch (a rebuilt index is identical).
        return np.stack([self._embed_one(t) for t in texts]) if texts else np.zeros((0, self.dim), dtype="float32")

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed_one(f"{self.query_instruction}{text}")[None, :]

    def info(self) -> dict:
        return {"model": self.name, "sha256": self.sha256, "dim": self.dim, "load_seconds": self.load_seconds,
                "query_instruction": self.query_instruction}
