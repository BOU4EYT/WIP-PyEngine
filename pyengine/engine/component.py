"""Base Component class - all components inherit from this."""

class Component:
    def __init__(self):
        self.game_object = None
        self.enabled = True

    # --- Lifecycle hooks ---
    def awake(self): pass
    def start(self): pass
    def update(self, dt): pass
    def fixed_update(self, dt): pass
    def on_destroy(self): pass

    # --- Collision hooks ---
    def on_collision_enter(self, other): pass
    def on_collision_stay(self, other): pass
    def on_collision_exit(self, other): pass
    def on_trigger_enter(self, other): pass
    def on_trigger_exit(self, other): pass

    @property
    def transform(self):
        return self.game_object.transform if self.game_object else None

    def to_dict(self):
        return {"type": self.__class__.__name__, "enabled": self.enabled}

    def __repr__(self):
        return f"<{self.__class__.__name__} enabled={self.enabled}>"
