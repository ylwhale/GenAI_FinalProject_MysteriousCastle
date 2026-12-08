"""FAISS vector index of the knowledge-base chunks (Lecture 5 p. 123 and Lecture 8 p. 64: FAISS, "if you have a
relatively small amount of context data that can fit in memory").

The 140 chunks of content/knowledge (the same paragraph chunks BM25 ranks) are embedded once by tools/build_index.py and
stored in content/index/: `knowledge.faiss` (an exact `IndexFlatIP` over L2-normalised vectors, so the inner product is
the cosine similarity; at this size an approximate index such as HNSW would buy nothing) and `knowledge.json`, the
manifest that ties every vector position to its chunk (chunk id, document id, title and a SHA-256 of the embedded text)
and to the embedding model (file name and SHA-256). A manifest that no longer matches the knowledge base or the model
makes the index stale: the retriever then embeds the chunks again in memory, and never writes at run time.

Gating happens before the similarity search: `search` gets the positions of the chunks the speaking character may see
in this state, and FAISS scores only those (an `IDSelectorBatch`), so a hidden chunk is never a candidate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

INDEX_FILE = "knowledge.faiss"
MANIFEST_FILE = "knowledge.json"
FORMAT = 1


class IndexStale(RuntimeError):
    """The stored index does not match the knowledge base or the embedding model."""


def passage_text(chunk) -> str:
    """What is embedded for a chunk: the document title gives a paragraph its subject (BM25 counts the title twice)."""
    return f"{chunk.doc.title}: {chunk.text}"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def manifest_for(chunks, model_name: str, model_sha256: str, dim: int) -> dict:
    return {
        "format": FORMAT,
        "built_by": "tools/build_index.py",
        "embedding_model": {"file": model_name, "sha256": model_sha256, "dim": dim,
                            "source": "BAAI/bge-small-en-v1.5 (MIT), GGUF Q8_0 by CompendiumLabs/bge-small-en-v1.5-gguf"},
        "faiss_index": "IndexFlatIP",
        "metric": "inner product of L2-normalised vectors (cosine similarity)",
        "passage_text": "<document title>: <paragraph>",
        "chunks": [{"position": i, "id": c.id, "doc_id": c.doc.id, "title": c.doc.title, "sha256": _sha(passage_text(c))}
                   for i, c in enumerate(chunks)],
    }


def stale_reason(manifest: dict, chunks, model_name: str | None = None, model_sha256: str | None = None,
                 dim: int | None = None) -> str | None:
    """Why `manifest` does not describe these chunks (and this model, when given); None if it does."""
    if manifest.get("format") != FORMAT:
        return f"index format {manifest.get('format')} (expected {FORMAT})"
    want = manifest_for(chunks, model_name or "", model_sha256 or "", dim or 0)["chunks"]
    if manifest.get("chunks") != want:
        return "the knowledge base changed since the index was built"
    model = manifest.get("embedding_model", {})
    if model_name is not None and model.get("file") != model_name:
        return f"index built with {model.get('file')}, not {model_name}"
    if model_sha256 is not None and model.get("sha256") != model_sha256:
        return "index built with a different embedding model file"
    if dim is not None and model.get("dim") != dim:
        return f"index dimension {model.get('dim')} != model dimension {dim}"
    return None


class VectorIndex:
    def __init__(self, index, manifest: dict):
        self.index = index
        self.manifest = manifest

    @property
    def size(self) -> int:
        return int(self.index.ntotal)

    @classmethod
    def build(cls, chunks, embedder) -> "VectorIndex":
        import faiss
        vectors = embedder.embed_passages([passage_text(c) for c in chunks])
        index = faiss.IndexFlatIP(embedder.dim)
        if len(vectors):
            index.add(np.ascontiguousarray(vectors, dtype="float32"))
        return cls(index, manifest_for(chunks, embedder.name, embedder.sha256, embedder.dim))

    def save(self, directory: Path) -> None:
        import faiss
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(directory / INDEX_FILE))
        (directory / MANIFEST_FILE).write_text(json.dumps(self.manifest, indent=1, ensure_ascii=False) + "\n",
                                               encoding="utf-8")

    @classmethod
    def load(cls, directory: Path, chunks, embedder) -> "VectorIndex":
        import faiss
        directory = Path(directory)
        try:
            manifest = json.loads((directory / MANIFEST_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise IndexStale(f"no readable manifest in {directory}: {exc}") from exc
        reason = stale_reason(manifest, chunks, embedder.name, embedder.sha256, embedder.dim)
        if reason:
            raise IndexStale(reason)
        try:
            index = faiss.read_index(str(directory / INDEX_FILE))
        except Exception as exc:  # missing or corrupt file
            raise IndexStale(f"index file unreadable: {exc}") from exc
        if index.ntotal != len(chunks) or index.d != embedder.dim:
            raise IndexStale(f"index holds {index.ntotal}x{index.d}, expected {len(chunks)}x{embedder.dim}")
        return cls(index, manifest)

    def vectors(self) -> np.ndarray:
        return self.index.reconstruct_n(0, self.size)

    def search(self, query: np.ndarray, positions: list[int], k: int) -> list[tuple[int, float]]:
        """The k most similar chunks among `positions` (the visible ones), as (position, cosine), best first."""
        import faiss
        if not positions or k <= 0:
            return []
        allowed = np.asarray(sorted(set(positions)), dtype="int64")
        params = faiss.SearchParameters(sel=faiss.IDSelectorBatch(allowed))
        scores, ids = self.index.search(np.ascontiguousarray(query, dtype="float32"), min(k, len(allowed)), params=params)
        return [(int(i), float(s)) for s, i in zip(scores[0], ids[0]) if i >= 0]
