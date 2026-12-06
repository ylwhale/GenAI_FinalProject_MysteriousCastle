"""Authoritative, deterministic game engine. Contains no AI code."""
from .world import World, load_world
from .state import GameState
from .rules import Engine, Outcome

__all__ = ["World", "load_world", "GameState", "Engine", "Outcome"]
