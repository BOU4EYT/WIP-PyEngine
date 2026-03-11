"""Transform component — position, rotation, scale."""
from engine.component import Component
import math


class Transform(Component):
    def __init__(self, x=0.0, y=0.0, rotation=0.0, scale_x=1.0, scale_y=1.0):
        super().__init__()
        self.x = x
        self.y = y
        self.rotation = rotation    # degrees
        self.scale_x = scale_x
        self.scale_y = scale_y

    # --- Helpers ---
    def translate(self, dx, dy):
        self.x += dx
        self.y += dy

    def rotate(self, degrees):
        self.rotation = (self.rotation + degrees) % 360

    def forward(self):
        """Unit vector in the direction of rotation."""
        rad = math.radians(self.rotation)
        return math.cos(rad), math.sin(rad)

    def distance_to(self, other):
        dx = self.x - other.x
        dy = self.y - other.y
        return math.hypot(dx, dy)

    # --- Serialisation ---
    def to_dict(self):
        d = super().to_dict()
        d.update({"x": self.x, "y": self.y, "rotation": self.rotation,
                  "scale_x": self.scale_x, "scale_y": self.scale_y})
        return d

    @classmethod
    def from_dict(cls, data):
        t = cls(data.get("x", 0), data.get("y", 0),
                data.get("rotation", 0),
                data.get("scale_x", 1), data.get("scale_y", 1))
        t.enabled = data.get("enabled", True)
        return t

    def __repr__(self):
        return f"<Transform x={self.x:.1f} y={self.y:.1f} rot={self.rotation:.1f}>"
