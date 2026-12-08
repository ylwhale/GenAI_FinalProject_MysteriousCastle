"""Filesystem locations that work both from source and from a PyInstaller bundle."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def resource_root() -> Path:
    """Directory that contains `content/` (repo root, or the bundle dir when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]


def content_dir() -> Path:
    override = os.environ.get("MC_CONTENT_DIR")
    return Path(override) if override else resource_root() / "content"


def default_data_dir() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "MysteriousCastle"
    return Path.home() / ".mysterious_castle"


def model_search_paths(explicit: str | None = None) -> list[Path]:
    """Ordered candidate GGUF locations (see ARCHITECTURE.md §5)."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env = os.environ.get("MC_MODEL_PATH")
    if env:
        candidates.append(Path(env).expanduser())
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        # .app/Contents/Resources/backend/castle_backend -> .app/Contents/Resources/models
        candidates.append(exe.parent.parent / "models")
    candidates.append(default_data_dir() / "models")
    candidates.append(resource_root() / "models")
    return candidates


EMBEDDING_MODEL_NAME = "bge-small-en-v1.5-q8_0.gguf"


def index_dir() -> Path:
    """The precomputed FAISS index of the knowledge base (tools/build_index.py); bundled with the content."""
    return content_dir() / "index"


def embedding_model_search_paths(explicit: str | None = None) -> list[Path]:
    """Ordered candidate locations of the embedding GGUF (semantic retrieval; ARCHITECTURE.md §16).

    It lives in a `models/embeddings/` subfolder so that `find_model`, which takes the first `*.gguf` of a models
    folder, can never pick it as the dialogue model."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env = os.environ.get("MC_EMBED_MODEL_PATH")
    if env:
        candidates.append(Path(env).expanduser())
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        candidates.append(exe.parent.parent / "models" / "embeddings")
    candidates.append(default_data_dir() / "models" / "embeddings")
    candidates.append(resource_root() / "models" / "embeddings")
    return candidates


def find_embedding_model(explicit: str | None = None) -> Path | None:
    for candidate in embedding_model_search_paths(explicit):
        if candidate.is_file() and candidate.suffix == ".gguf":
            return candidate
        if candidate.is_dir():
            preferred = candidate / EMBEDDING_MODEL_NAME
            if preferred.is_file():
                return preferred
            files = sorted(candidate.glob("*.gguf"))
            if files:
                return files[0]
    return None


def find_model(explicit: str | None = None, preferred_name: str | None = None) -> Path | None:
    for candidate in model_search_paths(explicit):
        if candidate.is_file() and candidate.suffix == ".gguf":
            return candidate
        if candidate.is_dir():
            files = sorted(candidate.glob("*.gguf"))
            if preferred_name:
                for f in files:
                    if f.name == preferred_name:
                        return f
            if files:
                return files[0]
    return None
