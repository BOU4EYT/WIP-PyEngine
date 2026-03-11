"""Camera component."""
from engine.component import Component


class Camera(Component):
    def __init__(self, zoom=1.0, background_color=(30, 30, 46)):
        super().__init__()
        self.zoom = zoom
        self.background_color = background_color
        self.offset_x = 0.0   # manual camera offset
        self.offset_y = 0.0
        self.follow_target = None   # name of GameObject to follow
        self.follow_smoothing = 5.0  # lerp speed

    def world_to_screen(self, wx, wy, screen_w, screen_h):
        cx = self.transform.x + self.offset_x if self.transform else 0
        cy = self.transform.y + self.offset_y if self.transform else 0
        sx = (wx - cx) * self.zoom + screen_w / 2
        sy = (wy - cy) * self.zoom + screen_h / 2
        return sx, sy

    def screen_to_world(self, sx, sy, screen_w, screen_h):
        cx = self.transform.x + self.offset_x if self.transform else 0
        cy = self.transform.y + self.offset_y if self.transform else 0
        wx = (sx - screen_w / 2) / self.zoom + cx
        wy = (sy - screen_h / 2) / self.zoom + cy
        return wx, wy

    def to_dict(self):
        d = super().to_dict()
        d.update({
            "zoom": self.zoom,
            "background_color": list(self.background_color),
            "follow_target": self.follow_target,
            "follow_smoothing": self.follow_smoothing,
        })
        return d

    @classmethod
    def from_dict(cls, data):
        c = cls(
            zoom=data.get("zoom", 1.0),
            background_color=tuple(data.get("background_color", [30, 30, 46])),
        )
        c.follow_target = data.get("follow_target")
        c.follow_smoothing = data.get("follow_smoothing", 5.0)
        c.enabled = data.get("enabled", True)
        return c
