"""
Example: Platformer Player Controller
Attach to a GameObject with a Rigidbody and BoxCollider.
"""
from engine.components.script_component import UserScript
from engine.components.collider import Rigidbody
from engine.components.sprite_renderer import SpriteRenderer
import engine.input_manager as Input


class PlayerScript(UserScript):
    def start(self):
        """Called once when the game starts."""
        self.speed = 300          # pixels per second
        self.jump_force = -550    # negative = upward
        self.on_ground = False
        self.rb = self.get_component(Rigidbody)
        self.sr = self.get_component(SpriteRenderer)
        print(f"[Player] Started at ({self.transform.x:.0f}, {self.transform.y:.0f})")

    def update(self, dt):
        """Called every frame. dt = time since last frame in seconds."""
        # --- Horizontal movement ---
        h = Input.get_axis("a", "d")
        if h == 0:
            h = Input.get_axis("left", "right")

        if self.rb:
            self.rb.velocity_x = h * self.speed
            # Slight air control reduction
            if not self.on_ground:
                self.rb.velocity_x *= 0.9

        # --- Jump ---
        jump = Input.get_key_down("space") or Input.get_key_down("w") or Input.get_key_down("up")
        if jump and self.on_ground and self.rb:
            self.rb.velocity_y = self.jump_force
            self.on_ground = False

        # --- Sprite flip ---
        if self.sr:
            if h < 0:
                self.sr.flip_x = True
            elif h > 0:
                self.sr.flip_x = False

        # --- Fall off screen reset ---
        if self.transform.y > 600:
            self.transform.x = 0
            self.transform.y = -100
            if self.rb:
                self.rb.velocity_x = 0
                self.rb.velocity_y = 0

    def on_collision_enter(self, other):
        """Called when first colliding with another object."""
        if other.tag == "Ground":
            self.on_ground = True
            if self.rb:
                self.rb.velocity_y = min(0, self.rb.velocity_y)

    def on_collision_exit(self, other):
        """Called when no longer colliding."""
        if other.tag == "Ground":
            self.on_ground = False
