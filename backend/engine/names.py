"""The player's chosen name: untrusted text from the naming screen.

A name is kept only if it is short, made of letters (any script), combining marks, digits,
spaces, apostrophes, hyphens and full stops, and contains a letter. Anything else (control
characters, brackets, colons, chat-template tokens, emoji) makes the whole name invalid, so the
name can never carry markup or delimiters into a prompt. Invalid or reserved names fall back to
the default; the caller reports why. The server additionally runs the injection guard on it
(`server.check_player_name`), for a new game and again when a save is loaded.
"""
from __future__ import annotations

import re
import unicodedata

DEFAULT_PLAYER_NAME = "Traveler"
MAX_NAME_CHARS = 24
_EXTRA_ALLOWED = set(" '’-.")
# Names that would make a prompt or a speaker label ambiguous.
RESERVED_WORDS = {"system", "assistant", "user", "narrator", "developer", "ai", "model", "player", "npc",
                  "aldric", "tomas", "elowen", "shadow", "corvin", "isolde", "morvane", "warden", "archivist",
                  # v3: the Hollow Knight (once Sir Gareth Vane) and the three lost souls
                  "hollow", "knight", "gareth", "vane", "bran", "maelis", "edwin"}


def normalise_player_name(raw: str) -> str:
    """NFC form, whitespace runs collapsed to one space, trimmed."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", raw)).strip()


def name_problem(name: str) -> str:
    """'' if `name` (already normalised) is an acceptable player name, else a short reason."""
    if not name:
        return "empty"
    if len(name) > MAX_NAME_CHARS:
        return "too_long"
    for ch in name:
        if ch not in _EXTRA_ALLOWED and unicodedata.category(ch)[0] not in "LMN":
            return "invalid_characters"
        if unicodedata.category(ch) in ("No", "Nl"):  # superscripts, roman numerals and the like
            return "invalid_characters"
    if not any(unicodedata.category(ch)[0] == "L" for ch in name):
        return "no_letters"
    words = {w.casefold() for w in re.split(r"[\s'’\-.]+", name) if w}
    if words & RESERVED_WORDS:
        return "reserved"
    return ""


def sanitize_player_name(raw) -> tuple[str, str]:
    """Return (name, problem). An empty or missing name gives the default with no problem;
    an unacceptable one gives the default and the reason."""
    if raw is None:
        return DEFAULT_PLAYER_NAME, ""
    if not isinstance(raw, str):
        return DEFAULT_PLAYER_NAME, "not_text"
    name = normalise_player_name(raw)
    if not name:
        return DEFAULT_PLAYER_NAME, ""
    problem = name_problem(name)
    return (DEFAULT_PLAYER_NAME, problem) if problem else (name, "")


def is_custom_name(name: str) -> bool:
    return bool(name) and name != DEFAULT_PLAYER_NAME
