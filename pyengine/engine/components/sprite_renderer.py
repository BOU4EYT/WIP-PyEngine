"""SpriteRenderer component — draws a sprite or solid colour."""
from engine.component import Component


class SpriteRenderer(Component):
    def __init__(self, sprite_path=None, color=(100, 149, 237),
                 width=32, height=32, layer=0):
        super().__init__()
        self.sprite_path = sprite_path   # path to PNG file (or None for solid)
        self.color = color               # (r, g, b) fallback / tint
        self.width = width
        self.height = height
        self.layer = layer               # draw order (higher = on top)
        self.flip_x = False
        self.flip_y = False
        self.opacity = 255               # 0-255
        self._surface = None             # cached pygame Surface

    def load(self, asset_manager):
        """Called by the runtime to load the surface."""
        if self.sprite_path:
            self._surface = asset_manager.load_image(self.sprite_path,
                                                      self.width, self.height)
        else:
            import pygame
            surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            surf.fill((*self.color, self.opacity))
            self._surface = surf

    def to_dict(self):
        d = super().to_dict()
        d.update({
            "sprite_path": self.sprite_path,
            "color": list(self.color),
            "width": self.width,
            "height": self.height,
            "layer": self.layer,
            "flip_x": self.flip_x,
            "flip_y": self.flip_y,
            "opacity": self.opacity,
        })
        return d

    @classmethod
    def from_dict(cls, data):
        c = cls(
            sprite_path=data.get("sprite_path"),
            color=tuple(data.get("color", [100, 149, 237])),
            width=data.get("width", 32),
            height=data.get("height", 32),
            layer=data.get("layer", 0),
        )
        c.enabled = data.get("enabled", True)
        c.flip_x = data.get("flip_x", False)
        c.flip_y = data.get("flip_y", False)
        c.opacity = data.get("opacity", 255)
        return c
