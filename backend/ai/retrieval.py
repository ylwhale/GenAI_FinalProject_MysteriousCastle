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
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from backend.paths import content_dir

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


class Retriever:
    def __init__(self, directory: Path | None = None, k1: float = 1.4, b: float = 0.75):
        directory = directory or content_dir() / "knowledge"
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

    def search(self, query: str, npc: str, state, k: int = 3, npc_name: str = "") -> list[dict]:
        terms = tokenize(query)
        # Resolve self-reference ("who are you?") to the speaking NPC's own documents.
        if npc_name and re.search(r"\b(you|your|yourself)\b", query.lower()):
            terms += tokenize(npc_name)
        candidates = [c for c in self.chunks if is_visible(c.doc, npc, state)]
        scored = sorted(((self._score(terms, c), c) for c in candidates), key=lambda x: (-x[0], x[1].id))
        results = []
        for score, chunk in scored[:k]:
            if score <= 0:
                break
            results.append({"id": chunk.id, "doc_id": chunk.doc.id, "title": chunk.doc.title,
                            "text": chunk.text, "score": round(score, 3), "summary": chunk.doc.summary})
        return results

    def hidden_secret_patterns(self, npc: str, state) -> list[tuple[str, str]]:
        """(doc_id, regex) for secrets the NPC must not reveal right now."""
        visible = self.visible_docs(npc, state)
        ids = {d.id for d in visible}
        known = {p for d in visible for p in d.secret_patterns}  # the same secret, gated differently for this NPC
        return [(d.id, p) for d in self.docs if d.id not in ids for p in d.secret_patterns if p not in known]


@lru_cache(maxsize=2)
def get_retriever(directory: str | None = None) -> Retriever:
    return Retriever(Path(directory) if directory else None)
