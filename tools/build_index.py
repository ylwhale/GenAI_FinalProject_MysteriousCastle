#!/usr/bin/env python3
"""Build (or check) the FAISS index of the knowledge base: content/index/knowledge.faiss + knowledge.json.

    .venv/bin/python tools/build_index.py            # embed the 140 chunks and write the index
    .venv/bin/python tools/build_index.py --check    # exit 1 if the stored index no longer matches the knowledge base
                                                     # (or, with the model present, the model or the vectors)

Run it after editing content/knowledge/*.md. It needs the embedding GGUF (models/README.md) and faiss-cpu; it is
offline. Each chunk is embedded on its own, so a rebuild with the same model file gives the same vectors (--check
compares them with the stored ones when the model is present).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.ai.retrieval import Retriever  # noqa: E402
from backend.ai.vector_index import INDEX_FILE, MANIFEST_FILE, VectorIndex, stale_reason  # noqa: E402
from backend.paths import find_embedding_model, index_dir  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="verify instead of writing")
    ap.add_argument("--model", default=None, help="embedding GGUF (default: models/embeddings/)")
    ap.add_argument("--out", default=None, help="index directory (default: content/index)")
    args = ap.parse_args(argv)
    out = Path(args.out) if args.out else index_dir()
    retriever = Retriever()
    chunks = retriever.chunks
    model_path = find_embedding_model(args.model)

    if args.check:
        try:
            manifest = json.loads((out / MANIFEST_FILE).read_text(encoding="utf-8"))
        except OSError as exc:
            print(f"STALE: {exc}")
            return 1
        reason = stale_reason(manifest, chunks)
        if reason:
            print(f"STALE: {reason} (run tools/build_index.py)")
            return 1
        if model_path is None:
            print(f"OK (chunks only; no embedding model to compare): {len(chunks)} chunks match {out / MANIFEST_FILE}")
            return 0
        from backend.ai.embeddings import Embedder
        import numpy as np
        embedder = Embedder(model_path)
        try:
            stored = VectorIndex.load(out, chunks, embedder)
        except Exception as exc:
            print(f"STALE: {exc}")
            return 1
        fresh = VectorIndex.build(chunks, embedder)
        diff = float(np.abs(stored.vectors() - fresh.vectors()).max()) if stored.size else 0.0
        if diff > 1e-4:
            print(f"STALE: stored vectors differ from a rebuild by up to {diff:.2e}")
            return 1
        print(f"OK: {stored.size} vectors x {embedder.dim} match the knowledge base and {embedder.name} "
              f"(max difference from a rebuild {diff:.1e})")
        return 0

    if model_path is None:
        print("no embedding model found; see models/README.md", file=sys.stderr)
        return 2
    from backend.ai.embeddings import Embedder
    embedder = Embedder(model_path)
    index = VectorIndex.build(chunks, embedder)
    index.save(out)
    print(f"wrote {out / INDEX_FILE} and {out / MANIFEST_FILE}: {index.size} chunks of {len(retriever.docs)} documents, "
          f"{embedder.dim} dimensions, {embedder.name} (sha256 {embedder.sha256[:12]}...)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
