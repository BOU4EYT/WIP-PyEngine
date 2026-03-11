"""
Example: Enemy Patrol Script
The enemy walks back and forth between two patrol points.
"""
from engine.components.script_component import UserScript
from engine.components.collider import Rigidbody
from engine.components.sprite_renderer import SpriteRenderer
import engine.input_manager as Input


class EnemyPatrolScript(UserScript):
    def start(self):
        self.speed = 120
        self.patrol_range = 150    # pixels each direction
        self.start_x = self.transform.x
        self.direction = 1         # 1 = right, -1 = left
        self.rb = self.get_component(Rigidbody)
        self.sr = self.get_component(SpriteRenderer)

    def update(self, dt):
        # Move in current direction
        if self.rb:
            self.rb.velocity_x = self.speed * self.direction
        else:
            self.transform.x += self.speed * self.direction * dt

        # Reverse at patrol limits
        if self.transform.x > self.start_x + self.patrol_range:
            self.direction = -1
        elif self.transform.x < self.start_x - self.patrol_range:
            self.direction = 1

        # Flip sprite
        if self.sr:
            self.sr.flip_x = self.direction < 0

    def on_collision_enter(self, other):
        # Bounce off walls
        if other.tag in ("Wall", "Ground"):
            self.direction *= -1
