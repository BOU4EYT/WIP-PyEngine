"""PyEngine — a 2D game engine for Python."""
from engine.game_object import GameObject
from engine.scene import Scene
from engine.component import Component
from engine.components.script_component import UserScript
import engine.input_manager as Input

__version__ = "1.0.0"
__all__ = ["GameObject", "Scene", "Component", "UserScript", "Input"]
