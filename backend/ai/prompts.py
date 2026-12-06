"""Load version-controlled prompt templates from content/prompts/*.md.

Format: YAML front matter (id, version, purpose) followed by `## <section>`
headings (system / user / criterion). Placeholders are `{{name}}`; unknown
placeholders are an error so a typo can never silently ship.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from backend.paths import content_dir

_PLACEHOLDER = re.compile(r"\{\{([a-z_]+)\}\}")


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    version: int
    purpose: str
    sections: dict

    @property
    def tag(self) -> str:
        return f"{self.id}.v{self.version}"

    def placeholders(self) -> set[str]:
        found: set[str] = set()
        for text in self.sections.values():
            found.update(_PLACEHOLDER.findall(text))
        return found

    def render(self, section: str, **values) -> str:
        text = self.sections[section]

        def sub(match: re.Match) -> str:
            key = match.group(1)
            if key not in values:
                raise KeyError(f"prompt {self.tag} needs '{key}'")
            return str(values[key])

        return _PLACEHOLDER.sub(sub, text).strip()


def parse_prompt(text: str) -> PromptTemplate:
    if not text.startswith("---"):
        raise ValueError("prompt file needs front matter")
    _, front, body = text.split("---", 2)
    meta = yaml.safe_load(front)
    sections: dict[str, str] = {}
    current = None
    for line in body.splitlines():
        heading = re.match(r"^## (\w+)\s*$", line)
        if heading:
            current = heading.group(1)
            sections[current] = ""
        elif current:
            sections[current] += line + "\n"
    return PromptTemplate(meta["id"], int(meta["version"]), meta.get("purpose", ""), sections)


@lru_cache(maxsize=64)
def load_prompt(name: str, directory: str | None = None) -> PromptTemplate:
    """`name` is the file stem, e.g. 'npc_dialogue.v2'."""
    path = Path(directory or content_dir() / "prompts") / f"{name}.md"
    return parse_prompt(path.read_text(encoding="utf-8"))


def all_prompts() -> list[PromptTemplate]:
    return [load_prompt(p.stem) for p in sorted((content_dir() / "prompts").glob("*.md"))]
