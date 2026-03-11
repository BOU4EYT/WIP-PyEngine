"""GameObject — the fundamental entity in the engine."""
import uuid
from engine.components.transform import Transform


class GameObject:
    def __init__(self, name="GameObject", tag="Untagged"):
        self.id = str(uuid.uuid4())[:8]
        self.name = name
        self.tag = tag
        self.active = True
        self.layer = 0
        self.scene = None       # set when added to a scene

        # Components list (Transform always first)
        self.transform = Transform()
        self.transform.game_object = self
        self._components = [self.transform]

        self._children = []
        self.parent = None

    # ------------------------------------------------------------------ #
    #  Component API                                                        #
    # ------------------------------------------------------------------ #
    def add_component(self, component):
        component.game_object = self
        self._components.append(component)
        return component

    def get_component(self, comp_type):
        for c in self._components:
            if isinstance(c, comp_type):
                return c
        return None

    def get_components(self, comp_type):
        return [c for c in self._components if isinstance(c, comp_type)]

    def has_component(self, comp_type):
        return self.get_component(comp_type) is not None

    def remove_component(self, component):
        if component is self.transform:
            return  # can't remove transform
        if component in self._components:
            component.on_destroy()
            self._components.remove(component)

    @property
    def components(self):
        return list(self._components)

    # ------------------------------------------------------------------ #
    #  Hierarchy                                                           #
    # ------------------------------------------------------------------ #
    def add_child(self, child):
        child.parent = self
        self._children.append(child)

    def remove_child(self, child):
        child.parent = None
        self._children.remove(child)

    @property
    def children(self):
        return list(self._children)

    # ------------------------------------------------------------------ #
    #  Lifecycle                                                           #
    # ------------------------------------------------------------------ #
    def awake(self):
        for c in self._components:
            if c.enabled:
                try:
                    c.awake()
                except Exception as e:
                    print(f"[{self.name}] awake error in {c.__class__.__name__}: {e}")

    def start(self):
        for c in self._components:
            if c.enabled:
                try:
                    c.start()
                except Exception as e:
                    print(f"[{self.name}] start error in {c.__class__.__name__}: {e}")

    def update(self, dt):
        if not self.active:
            return
        for c in list(self._components):
            if c.enabled:
                try:
                    c.update(dt)
                except Exception as e:
                    print(f"[{self.name}] update error in {c.__class__.__name__}: {e}")

    def fixed_update(self, dt):
        if not self.active:
            return
        for c in list(self._components):
            if c.enabled:
                try:
                    c.fixed_update(dt)
                except Exception as e:
                    print(f"[{self.name}] fixed_update error in {c.__class__.__name__}: {e}")

    # ------------------------------------------------------------------ #
    #  Serialisation                                                       #
    # ------------------------------------------------------------------ #
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "tag": self.tag,
            "active": self.active,
            "layer": self.layer,
            "components": [c.to_dict() for c in self._components],
        }

    @classmethod
    def from_dict(cls, data):
        from engine.components import component_from_dict
        obj = cls(name=data.get("name", "GameObject"), tag=data.get("tag", "Untagged"))
        obj.id = data.get("id", obj.id)
        obj.active = data.get("active", True)
        obj.layer = data.get("layer", 0)
        # Replace default transform if one is serialised
        for comp_data in data.get("components", []):
            if comp_data.get("type") == "Transform":
                from engine.components.transform import Transform
                t = Transform.from_dict(comp_data)
                t.game_object = obj
                obj.transform = t
                obj._components[0] = t
            else:
                comp = component_from_dict(comp_data)
                if comp:
                    obj.add_component(comp)
        return obj

    def __repr__(self):
        return f"<GameObject '{self.name}' id={self.id}>"
