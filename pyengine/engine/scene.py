"""Scene — holds all GameObjects and manages the game world."""
import json
import os
from engine.game_object import GameObject


class Scene:
    def __init__(self, name="Untitled Scene"):
        self.name = name
        self.objects: list[GameObject] = []
        self._pending_add = []
        self._pending_destroy = []
        self.gravity_x = 0.0
        self.gravity_y = 980.0   # pixels/s² (roughly 9.8 m/s² scaled)
        self.ambient_light = (255, 255, 255)

    # ------------------------------------------------------------------ #
    #  Object management                                                   #
    # ------------------------------------------------------------------ #
    def add_object(self, obj: GameObject):
        obj.scene = self
        self._pending_add.append(obj)
        return obj

    def remove_object(self, obj: GameObject):
        self._pending_destroy.append(obj)

    def destroy(self, obj: GameObject):
        self._pending_destroy.append(obj)

    def find(self, name: str) -> GameObject | None:
        for obj in self.objects:
            if obj.name == name:
                return obj
        return None

    def find_by_tag(self, tag: str) -> list[GameObject]:
        return [o for o in self.objects if o.tag == tag]

    def find_by_id(self, obj_id: str) -> GameObject | None:
        for obj in self.objects:
            if obj.id == obj_id:
                return obj
        return None

    def _flush_pending(self):
        for obj in self._pending_add:
            self.objects.append(obj)
            obj.awake()
            obj.start()
        self._pending_add.clear()

        for obj in self._pending_destroy:
            if obj in self.objects:
                for c in obj.components:
                    try:
                        c.on_destroy()
                    except Exception:
                        pass
                self.objects.remove(obj)
        self._pending_destroy.clear()

    # ------------------------------------------------------------------ #
    #  Runtime calls                                                       #
    # ------------------------------------------------------------------ #
    def start(self):
        for obj in self.objects:
            obj.scene = self
            obj.awake()
        for obj in self.objects:
            obj.start()

    def update(self, dt: float):
        self._flush_pending()
        for obj in list(self.objects):
            if obj.active:
                obj.update(dt)

    def fixed_update(self, dt: float):
        for obj in list(self.objects):
            if obj.active:
                obj.fixed_update(dt)

    # ------------------------------------------------------------------ #
    #  Serialisation                                                       #
    # ------------------------------------------------------------------ #
    def to_dict(self):
        return {
            "name": self.name,
            "gravity_x": self.gravity_x,
            "gravity_y": self.gravity_y,
            "ambient_light": list(self.ambient_light),
            "objects": [o.to_dict() for o in self.objects],
        }

    def save(self, filepath: str):
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        with open(filepath, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
        print(f"[Scene] Saved to '{filepath}'")

    @classmethod
    def load(cls, filepath: str) -> "Scene":
        with open(filepath, "r") as f:
            data = json.load(f)
        scene = cls(name=data.get("name", "Untitled"))
        scene.gravity_x = data.get("gravity_x", 0.0)
        scene.gravity_y = data.get("gravity_y", 980.0)
        scene.ambient_light = tuple(data.get("ambient_light", [255, 255, 255]))
        for obj_data in data.get("objects", []):
            obj = GameObject.from_dict(obj_data)
            obj.scene = scene
            scene.objects.append(obj)
        print(f"[Scene] Loaded '{scene.name}' with {len(scene.objects)} objects")
        return scene

    def __repr__(self):
        return f"<Scene '{self.name}' objects={len(self.objects)}>"
