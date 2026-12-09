"""Local RAG retriever: BM25 over paragraph chunks of content/knowledge/*.md.

Character knowledge and quest progression are enforced *before* ranking:
a chunk is a candidate only if its document is known by the speaking NPC
(`known_by` contains the NPC or `all`) and every flag in `requires` is set.
v3 adds three optional front-matter keys: `requires_items` (items the player
must hold, e.g. the evidence fragments), `requires_any` (at least one of these
flags) and `forbids` (any of these flags hides the document).
The leak validator uses the inverse set (documents NOT visible) to detect
secrets in generated text; a pattern shared with a visible document is a secret
the NPC already knows, so it is not hidden (the same fact may be gated
differently for different characters).

v4 ("additional GenAI techniques") adds two more ranking modes over the same chunks and the same gate (`mode`):
  bm25      the keyword ranking above (E2, E10; the game's default until E12, still the narrator's and the fallback)
  semantic  cosine similarity of bge-small-en-v1.5 embeddings, searched in a FAISS index (embeddings.py, vector_index.py)
  hybrid    reciprocal rank fusion (RRF, k = 60) of the BM25 and the semantic rankings
The gate is applied first in every mode: only the visible chunks are ranked, and FAISS is asked to score only their
positions. A missing or stale index is rebuilt in memory from the chunks (never written; tools/build_index.py writes it).
When the embedding model or FAISS is unavailable, or the rebuild or an embedding call fails, a semantic or hybrid request
is answered by BM25 and the result says so (`mode_used`, `fallback`); nothing raises. Since v4 the dialogue turn asks for
`semantic` (workflow.DEFAULT_CONFIG, chosen from E12: EVALUATION.md §6.16).
"""
from __future__ import annotations

import logging
import math
import re
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from backend.paths import content_dir, find_embedding_model, index_dir

log = logging.getLogger("castle.retrieval")

RETRIEVAL_MODES = ("bm25", "semantic", "hybrid")
RRF_K = 60  # the constant of Cormack, Clarke and Buettcher (2009); not tuned
# A semantic hit needs at least this cosine similarity. Chosen once, on the E12 development split only, by the rule fixed
# in eval/run_eval_v4.py before any data was run (the largest grid value within 0.02 of the semantic Hit@3 with no
# threshold): dev semantic Hit@3 0.762 at 0.0, 0.5 and 0.55, 0.698 at 0.6 (eval/results/e12_dev.json; EVALUATION.md §6.13).
MIN_SIMILARITY = 0.55

STOPWORDS = set("""a an the and or but if of to in on at by for with from into over under about as is are was were be been
being do does did have has had i you he she it we they me him her them my your his its our their this that these those what
which who whom whose where when why how can could would should will shall may might must not no so than too very just there
here then also any all some such only own same other more most s t don isn aren wasn weren tell know please""".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z]+", text.lower())
    out = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        for suffix in ("ing", "ies", "es", "ed", "s"):
            if len(w) > 4 and w.endswith(suffix):
                w = w[: -len(suffix)] + ("y" if suffix == "ies" else "")
                break
        out.append(w)
    return out


@dataclass
class Doc:
    id: str
    title: str
    type: str
    known_by: list[str]
    requires: list[str]
    secret_patterns: list[str]
    summary: str
    paragraphs: list[str]
    requires_items: list[str] = field(default_factory=list)
    requires_any: list[str] = field(default_factory=list)
    forbids: list[str] = field(default_factory=list)


@dataclass
class Chunk:
    doc: Doc
    index: int
    text: str
    tokens: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"{self.doc.id}#{self.index}"


def parse_doc(path: Path) -> Doc:
    raw = path.read_text(encoding="utf-8")
    _, front, body = raw.split("---", 2)
    meta = yaml.safe_load(front)
    paragraphs = [p.strip().replace("\n", " ") for p in body.strip().split("\n\n") if p.strip()]
    return Doc(meta["id"], meta["title"], meta.get("type", "lore"), list(meta.get("known_by", [])),
               list(meta.get("requires", [])), list(meta.get("secret_patterns", [])), meta.get("summary", ""), paragraphs,
               list(meta.get("requires_items") or []), list(meta.get("requires_any") or []), list(meta.get("forbids") or []))


def is_visible(doc: Doc, npc: str, state) -> bool:
    known = "all" in doc.known_by or npc in doc.known_by
    if npc == "narrator":
        known = True  # the narrator may use every document
    return (known and all(state.flag(req) for req in doc.requires)
            and all(state.has(item) for item in doc.requires_items)
            and (not doc.requires_any or any(state.flag(f) for f in doc.requires_any))
            and not any(state.flag(f) for f in doc.forbids))


@dataclass
class RetrievalResult:
    hits: list[dict]
    mode: str            # what was asked for
    mode_used: str       # what ranked the hits ("bm25" when a semantic request fell back)
    fallback: str | None  # why the request fell back, else None
    ms: float
    candidates: int      # visible chunks (the only ones that were ranked)


class Retriever:
    def __init__(self, directory: Path | None = None, k1: float = 1.4, b: float = 0.75, embedder=None,
                 index_directory: Path | None = None, min_similarity: float | None = None):
        shipped = directory is None
        directory = directory or content_dir() / "knowledge"
        # The precomputed index belongs to the shipped knowledge base; another directory is embedded in memory.
        self.index_directory = Path(index_directory) if index_directory else (index_dir() if shipped else None)
        self._embedder = embedder          # injected (tests) or loaded on the first semantic request
        self._vectors = None               # VectorIndex once ready
        self._semantic_error: str | None = None
        self._semantic_source = ""         # "loaded" (content/index) or "built in memory"
        self._semantic_lock = threading.Lock()
        self.min_similarity = MIN_SIMILARITY if min_similarity is None else min_similarity
        self.docs = [parse_doc(p) for p in sorted(Path(directory).glob("*.md"))]
        self.chunks: list[Chunk] = []
        for doc in self.docs:
            for i, para in enumerate(doc.paragraphs):
                tokens = tokenize(doc.title) * 2 + tokenize(para)
                self.chunks.append(Chunk(doc, i, para, tokens))
        self.k1, self.b = k1, b
        self.avgdl = sum(len(c.tokens) for c in self.chunks) / max(1, len(self.chunks))
        df: Counter = Counter()
        for c in self.chunks:
            df.update(set(c.tokens))
        n = len(self.chunks)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.by_id = {d.id: d for d in self.docs}

    def _score(self, query: list[str], chunk: Chunk) -> float:
        tf = Counter(chunk.tokens)
        dl = len(chunk.tokens)
        score = 0.0
        for term in query:
            if term not in tf:
                continue
            f = tf[term]
            score += self.idf.get(term, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return score

    def visible_docs(self, npc: str, state) -> list[Doc]:
        return [d for d in self.docs if is_visible(d, npc, state)]

    def search(self, query: str, npc: str, state, k: int = 3, npc_name: str = "", mode: str = "bm25") -> list[dict]:
        return self.retrieve(query, npc, state, k=k, npc_name=npc_name, mode=mode).hits

    # ------------------------------------------------------------------ ranking
    @staticmethod
    def _self_reference(query: str, npc_name: str) -> bool:
        # Resolve self-reference ("who are you?") to the speaking NPC's own documents.
        return bool(npc_name and re.search(r"\b(you|your|yourself)\b", query.lower()))

    def _bm25_ranking(self, query: str, positions: list[int], npc_name: str) -> list[tuple[float, int]]:
        terms = tokenize(query)
        if self._self_reference(query, npc_name):
            terms += tokenize(npc_name)
        scored = sorted(((self._score(terms, self.chunks[p]), p) for p in positions),
                        key=lambda x: (-x[0], self.chunks[x[1]].id))
        return [(score, p) for score, p in scored if score > 0]

    def _semantic_ranking(self, query: str, positions: list[int], npc_name: str) -> list[tuple[float, int]]:
        text = f"{query} {npc_name}" if self._self_reference(query, npc_name) else query
        found = self._vectors.search(self._embedder.embed_query(text), positions, len(positions))
        ranked = sorted(((score, p) for p, score in found), key=lambda x: (-x[0], self.chunks[x[1]].id))
        return [(score, p) for score, p in ranked if score >= self.min_similarity]

    def _hit(self, p: int, score: float, **extra) -> dict:
        chunk = self.chunks[p]
        hit = {"id": chunk.id, "doc_id": chunk.doc.id, "title": chunk.doc.title,
               "text": chunk.text, "score": round(score, 4 if extra else 3), "summary": chunk.doc.summary}
        hit.update(extra)
        return hit

    def retrieve(self, query: str, npc: str, state, k: int = 3, npc_name: str = "", mode: str = "bm25") -> RetrievalResult:
        """The top-k visible chunks for `query` ranked by `mode` (bm25 | semantic | hybrid); never raises for a
        missing embedding model, FAISS or index (BM25 answers and `fallback` says why)."""
        started = time.perf_counter()
        if mode not in RETRIEVAL_MODES:
            raise ValueError(f"unknown retrieval mode {mode!r}")
        # The gate comes first in every mode: only these chunks are ranked.
        positions = [i for i, c in enumerate(self.chunks) if is_visible(c.doc, npc, state)]
        used, fallback = mode, None
        if mode != "bm25" and not self.ensure_semantic():
            used, fallback = "bm25", self._semantic_error
        bm25 = self._bm25_ranking(query, positions, npc_name) if used in ("bm25", "hybrid") else []
        try:
            semantic = self._semantic_ranking(query, positions, npc_name) if used in ("semantic", "hybrid") else []
        except Exception as exc:  # an embedding call that fails mid-game: answer with BM25 instead
            log.warning("semantic retrieval failed, using BM25: %s", exc)
            used, fallback = "bm25", f"embedding failed: {exc}"
            bm25, semantic = self._bm25_ranking(query, positions, npc_name), []
        if used == "bm25":
            hits = [self._hit(p, score) for score, p in bm25[:k]]
        elif used == "semantic":
            hits = [self._hit(p, score, cosine=round(score, 4)) for score, p in semantic[:k]]
        else:
            rank_b = {p: r for r, (_, p) in enumerate(bm25, 1)}
            rank_s = {p: r for r, (_, p) in enumerate(semantic, 1)}
            cos = {p: score for score, p in semantic}
            b_score = {p: score for score, p in bm25}
            fused = {p: sum(1.0 / (RRF_K + ranks[p]) for ranks in (rank_b, rank_s) if p in ranks)
                     for p in set(rank_b) | set(rank_s)}
            order = sorted(fused, key=lambda p: (-fused[p], self.chunks[p].id))[:k]
            hits = [self._hit(p, fused[p], bm25=round(b_score[p], 3) if p in b_score else None,
                              cosine=round(cos[p], 4) if p in cos else None,
                              rank_bm25=rank_b.get(p), rank_semantic=rank_s.get(p)) for p in order]
        # Defence in depth: whatever ranked them, every hit must pass the gate (it always does; tested).
        hits = [h for h in hits if is_visible(self.by_id[h["doc_id"]], npc, state)]
        return RetrievalResult(hits, mode, used, fallback, round((time.perf_counter() - started) * 1000, 2), len(positions))

    # ------------------------------------------------------------------ semantic backend
    def ensure_semantic(self) -> bool:
        """Load the embedding model and the FAISS index once; False (with `semantic_status()["error"]`) if unavailable."""
        if self._vectors is not None:
            return True
        if self._semantic_error is not None:
            return False  # do not retry a failed load on every turn
        with self._semantic_lock:
            if self._vectors is not None or self._semantic_error is not None:
                return self._vectors is not None
            try:
                from .vector_index import IndexStale, VectorIndex
                import faiss  # noqa: F401  (optional dependency: a clear reason when it is missing)
            except ImportError as exc:
                self._semantic_error = f"faiss is not installed ({exc})"
                log.warning("semantic retrieval unavailable: %s", self._semantic_error)
                return False
            try:
                if self._embedder is None:
                    from .embeddings import Embedder
                    path = find_embedding_model()
                    if path is None:
                        raise FileNotFoundError("no embedding model (models/embeddings/*.gguf); see models/README.md")
                    self._embedder = Embedder(path)
                try:
                    if self.index_directory is None:
                        raise IndexStale("no precomputed index for this knowledge directory")
                    self._vectors = VectorIndex.load(self.index_directory, self.chunks, self._embedder)
                    self._semantic_source = "loaded"
                except IndexStale as exc:
                    log.info("embedding the knowledge base in memory (%s)", exc)
                    self._vectors = VectorIndex.build(self.chunks, self._embedder)
                    self._semantic_source = f"built in memory ({exc})"
            except Exception as exc:
                self._semantic_error = str(exc) or type(exc).__name__
                log.warning("semantic retrieval unavailable: %s", self._semantic_error)
                return False
            return True

    def semantic_status(self) -> dict:
        info = {"ready": self._vectors is not None, "error": self._semantic_error, "index": self._semantic_source}
        if self._vectors is not None and hasattr(self._embedder, "info"):
            info["embedder"] = self._embedder.info()
        return info

    def hidden_secret_patterns(self, npc: str, state) -> list[tuple[str, str]]:
        """(doc_id, regex) for secrets the NPC must not reveal right now."""
        visible = self.visible_docs(npc, state)
        ids = {d.id for d in visible}
        known = {p for d in visible for p in d.secret_patterns}  # the same secret, gated differently for this NPC
        return [(d.id, p) for d in self.docs if d.id not in ids for p in d.secret_patterns if p not in known]


@lru_cache(maxsize=2)
def get_retriever(directory: str | None = None) -> Retriever:
    return Retriever(Path(directory) if directory else None)
