"""ScriptComponent — attaches a user Python script to a GameObject."""
import importlib.util
import os
from engine.component import Component


class ScriptComponent(Component):
    """Loads and runs a user-defined script file."""

    def __init__(self, script_path=""):
        super().__init__()
        self.script_path = script_path   # relative path from project root
        self._instance = None
        self._loaded = False

    def _load(self):
        if not self.script_path or not os.path.exists(self.script_path):
            return
        try:
            spec = importlib.util.spec_from_file_location("user_script", self.script_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            # find a class that is a subclass of UserScript
            for attr in dir(module):
                obj = getattr(module, attr)
                if isinstance(obj, type) and issubclass(obj, UserScript) and obj is not UserScript:
                    self._instance = obj()
                    self._instance.game_object = self.game_object
                    self._loaded = True
                    return
        except Exception as e:
            print(f"[ScriptComponent] Error loading '{self.script_path}': {e}")

    def awake(self):
        self._load()
        if self._instance:
            self._instance.game_object = self.game_object
            self._instance.awake()

    def start(self):
        if not self._loaded:
            self._load()
        if self._instance:
            self._instance.game_object = self.game_object
            self._instance.start()

    def update(self, dt):
        if self._instance:
            self._instance.game_object = self.game_object
            self._instance.update(dt)

    def on_collision_enter(self, other):
        if self._instance:
            self._instance.on_collision_enter(other)

    def on_collision_exit(self, other):
        if self._instance:
            self._instance.on_collision_exit(other)

    def on_trigger_enter(self, other):
        if self._instance:
            self._instance.on_trigger_enter(other)

    def to_dict(self):
        d = super().to_dict()
        d["script_path"] = self.script_path
        return d

    @classmethod
    def from_dict(cls, data):
        sc = cls(script_path=data.get("script_path", ""))
        sc.enabled = data.get("enabled", True)
        return sc


class UserScript:
    """
    Base class for all user scripts.

    Usage:
        from engine.components.script_component import UserScript
        import engine.input_manager as Input

        class MyScript(UserScript):
            def start(self):
                self.speed = 200

            def update(self, dt):
                if Input.get_key("right"):
                    self.transform.x += self.speed * dt
    """

    def __init__(self):
        self.game_object = None

    @property
    def transform(self):
        return self.game_object.transform if self.game_object else None

    def get_component(self, comp_type):
        if self.game_object:
            return self.game_object.get_component(comp_type)
        return None

    def find_object(self, name):
        if self.game_object and self.game_object.scene:
            return self.game_object.scene.find(name)
        return None

    def destroy(self, obj=None):
        target = obj if obj else self.game_object
        if target and target.scene:
            target.scene.destroy(target)

    def instantiate(self, prefab, x=0, y=0):
        import copy
        obj = copy.deepcopy(prefab)
        obj.transform.x = x
        obj.transform.y = y
        if self.game_object and self.game_object.scene:
            self.game_object.scene.add_object(obj)
        return obj

    # --- Lifecycle (override these) ---
    def awake(self): pass
    def start(self): pass
    def update(self, dt): pass
    def fixed_update(self, dt): pass
    def on_destroy(self): pass
    def on_collision_enter(self, other): pass
    def on_collision_stay(self, other): pass
    def on_collision_exit(self, other): pass
    def on_trigger_enter(self, other): pass
    def on_trigger_exit(self, other): pass
