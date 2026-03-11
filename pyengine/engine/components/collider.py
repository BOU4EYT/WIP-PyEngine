"""Collider and Rigidbody components."""
from engine.component import Component


class BoxCollider(Component):
    """Axis-Aligned Bounding Box collider."""

    def __init__(self, width=32, height=32, offset_x=0, offset_y=0,
                 is_trigger=False, collision_mask=None):
        super().__init__()
        self.width = width
        self.height = height
        self.offset_x = offset_x   # relative to transform position
        self.offset_y = offset_y
        self.is_trigger = is_trigger  # True = no physics response, just events
        # list of tags this collider cares about (None = all)
        self.collision_mask = collision_mask if collision_mask is not None else []

    def get_rect(self):
        """Return (left, top, right, bottom) in world space."""
        t = self.transform
        cx = t.x + self.offset_x
        cy = t.y + self.offset_y
        hw = (self.width * t.scale_x) / 2
        hh = (self.height * t.scale_y) / 2
        return cx - hw, cy - hh, cx + hw, cy + hh

    def overlaps(self, other):
        """AABB overlap test."""
        l1, t1, r1, b1 = self.get_rect()
        l2, t2, r2, b2 = other.get_rect()
        return l1 < r2 and r1 > l2 and t1 < b2 and b1 > t2

    def get_overlap_vector(self, other):
        """Minimum translation vector to separate this from other."""
        l1, t1, r1, b1 = self.get_rect()
        l2, t2, r2, b2 = other.get_rect()
        overlap_x = min(r1, r2) - max(l1, l2)
        overlap_y = min(b1, b2) - max(t1, t2)
        if overlap_x < overlap_y:
            dx = overlap_x if (l1 + r1) / 2 < (l2 + r2) / 2 else -overlap_x
            return dx, 0
        else:
            dy = overlap_y if (t1 + b1) / 2 < (t2 + b2) / 2 else -overlap_y
            return 0, dy

    def to_dict(self):
        d = super().to_dict()
        d.update({
            "width": self.width, "height": self.height,
            "offset_x": self.offset_x, "offset_y": self.offset_y,
            "is_trigger": self.is_trigger, "collision_mask": self.collision_mask,
        })
        return d

    @classmethod
    def from_dict(cls, data):
        c = cls(
            width=data.get("width", 32), height=data.get("height", 32),
            offset_x=data.get("offset_x", 0), offset_y=data.get("offset_y", 0),
            is_trigger=data.get("is_trigger", False),
            collision_mask=data.get("collision_mask", []),
        )
        c.enabled = data.get("enabled", True)
        return c


class CircleCollider(Component):
    """Circle collider."""

    def __init__(self, radius=16, offset_x=0, offset_y=0,
                 is_trigger=False, collision_mask=None):
        super().__init__()
        self.radius = radius
        self.offset_x = offset_x
        self.offset_y = offset_y
        self.is_trigger = is_trigger
        self.collision_mask = collision_mask if collision_mask is not None else []

    def get_center(self):
        t = self.transform
        return t.x + self.offset_x, t.y + self.offset_y

    def overlaps(self, other):
        if isinstance(other, CircleCollider):
            cx1, cy1 = self.get_center()
            cx2, cy2 = other.get_center()
            import math
            dist = math.hypot(cx1 - cx2, cy1 - cy2)
            return dist < (self.radius + other.radius)
        elif isinstance(other, BoxCollider):
            # Circle vs AABB
            cx, cy = self.get_center()
            l, t, r, b = other.get_rect()
            closest_x = max(l, min(cx, r))
            closest_y = max(t, min(cy, b))
            import math
            dist = math.hypot(cx - closest_x, cy - closest_y)
            return dist < self.radius
        return False

    def to_dict(self):
        d = super().to_dict()
        d.update({
            "radius": self.radius, "offset_x": self.offset_x,
            "offset_y": self.offset_y, "is_trigger": self.is_trigger,
            "collision_mask": self.collision_mask,
        })
        return d

    @classmethod
    def from_dict(cls, data):
        c = cls(
            radius=data.get("radius", 16),
            offset_x=data.get("offset_x", 0), offset_y=data.get("offset_y", 0),
            is_trigger=data.get("is_trigger", False),
            collision_mask=data.get("collision_mask", []),
        )
        c.enabled = data.get("enabled", True)
        return c


class Rigidbody(Component):
    """Simple physics body."""

    def __init__(self, gravity_scale=1.0, mass=1.0,
                 is_static=False, freeze_rotation=False):
        super().__init__()
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self.angular_velocity = 0.0
        self.gravity_scale = gravity_scale
        self.mass = mass
        self.is_static = is_static           # won't move
        self.freeze_rotation = freeze_rotation
        self.drag = 0.0                      # linear drag 0–1
        self.angular_drag = 0.05
        self.bounciness = 0.0                # 0 = no bounce, 1 = full

    def apply_force(self, fx, fy):
        if not self.is_static and self.mass > 0:
            self.velocity_x += fx / self.mass
            self.velocity_y += fy / self.mass

    def apply_impulse(self, ix, iy):
        if not self.is_static:
            self.velocity_x += ix
            self.velocity_y += iy

    def to_dict(self):
        d = super().to_dict()
        d.update({
            "gravity_scale": self.gravity_scale, "mass": self.mass,
            "is_static": self.is_static, "freeze_rotation": self.freeze_rotation,
            "drag": self.drag, "angular_drag": self.angular_drag,
            "bounciness": self.bounciness,
        })
        return d

    @classmethod
    def from_dict(cls, data):
        rb = cls(
            gravity_scale=data.get("gravity_scale", 1.0),
            mass=data.get("mass", 1.0),
            is_static=data.get("is_static", False),
            freeze_rotation=data.get("freeze_rotation", False),
        )
        rb.drag = data.get("drag", 0.0)
        rb.angular_drag = data.get("angular_drag", 0.05)
        rb.bounciness = data.get("bounciness", 0.0)
        rb.enabled = data.get("enabled", True)
        return rb
