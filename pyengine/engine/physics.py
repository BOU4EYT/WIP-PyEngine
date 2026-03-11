"""Physics engine — gravity, velocity integration, AABB collision resolution."""
from engine.components.collider import BoxCollider, CircleCollider, Rigidbody


FIXED_TIMESTEP = 1 / 60.0


class PhysicsEngine:
    def __init__(self):
        self.gravity_x = 0.0
        self.gravity_y = 980.0
        self._active_collisions: set[tuple] = set()

    def step(self, scene, dt: float):
        self.gravity_x = scene.gravity_x
        self.gravity_y = scene.gravity_y

        objects = [o for o in scene.objects if o.active]

        # 1. Apply gravity & integrate velocity
        for obj in objects:
            rb = obj.get_component(Rigidbody)
            if not rb or not rb.enabled or rb.is_static:
                continue
            # gravity
            rb.velocity_x += self.gravity_x * rb.gravity_scale * dt
            rb.velocity_y += self.gravity_y * rb.gravity_scale * dt
            # drag
            rb.velocity_x *= max(0, 1 - rb.drag * dt)
            rb.velocity_y *= max(0, 1 - rb.drag * dt)
            # integrate position
            obj.transform.x += rb.velocity_x * dt
            obj.transform.y += rb.velocity_y * dt
            # angular
            if not rb.freeze_rotation:
                obj.transform.rotation += rb.angular_velocity * dt
                rb.angular_velocity *= max(0, 1 - rb.angular_drag * dt)

        # 2. Collision detection & resolution
        self._resolve_collisions(objects)

    def _resolve_collisions(self, objects):
        colliders = []
        for obj in objects:
            bc = obj.get_component(BoxCollider)
            if bc and bc.enabled:
                colliders.append((obj, bc))
                continue
            cc = obj.get_component(CircleCollider)
            if cc and cc.enabled:
                colliders.append((obj, cc))

        new_collisions: set[tuple] = set()
        n = len(colliders)
        for i in range(n):
            obj_a, col_a = colliders[i]
            for j in range(i + 1, n):
                obj_b, col_b = colliders[j]

                # Check mask compatibility
                if col_a.collision_mask and obj_b.tag not in col_a.collision_mask:
                    continue
                if col_b.collision_mask and obj_a.tag not in col_b.collision_mask:
                    continue

                is_trigger = col_a.is_trigger or col_b.is_trigger

                if not col_a.overlaps(col_b):
                    # Handle collision exit
                    pair = (obj_a.id, obj_b.id)
                    if pair in self._active_collisions:
                        self._active_collisions.discard(pair)
                        if is_trigger:
                            self._fire_event("on_trigger_exit", obj_a, obj_b)
                        else:
                            self._fire_event("on_collision_exit", obj_a, obj_b)
                    continue

                pair = (obj_a.id, obj_b.id)
                new_collisions.add(pair)

                if pair not in self._active_collisions:
                    # Enter
                    if is_trigger:
                        self._fire_event("on_trigger_enter", obj_a, obj_b)
                    else:
                        self._fire_event("on_collision_enter", obj_a, obj_b)
                else:
                    # Stay
                    if not is_trigger:
                        self._fire_event("on_collision_stay", obj_a, obj_b)

                # Physical resolution (non-trigger, AABB only)
                if not is_trigger and isinstance(col_a, BoxCollider) and isinstance(col_b, BoxCollider):
                    self._resolve_aabb(obj_a, col_a, obj_b, col_b)

        self._active_collisions = new_collisions

    def _resolve_aabb(self, obj_a, col_a, obj_b, col_b):
        rb_a = obj_a.get_component(Rigidbody)
        rb_b = obj_b.get_component(Rigidbody)
        static_a = rb_a is None or rb_a.is_static
        static_b = rb_b is None or rb_b.is_static
        if static_a and static_b:
            return

        dx, dy = col_a.get_overlap_vector(col_b)

        if static_a:
            obj_b.transform.x -= dx
            obj_b.transform.y -= dy
            if rb_b:
                if dx != 0: rb_b.velocity_x = -rb_b.velocity_x * rb_b.bounciness
                if dy != 0: rb_b.velocity_y = -rb_b.velocity_y * rb_b.bounciness
        elif static_b:
            obj_a.transform.x += dx
            obj_a.transform.y += dy
            if rb_a:
                if dx != 0: rb_a.velocity_x = -rb_a.velocity_x * rb_a.bounciness
                if dy != 0: rb_a.velocity_y = -rb_a.velocity_y * rb_a.bounciness
        else:
            # split equally
            obj_a.transform.x += dx / 2
            obj_a.transform.y += dy / 2
            obj_b.transform.x -= dx / 2
            obj_b.transform.y -= dy / 2
            # exchange velocities on the overlap axis
            if rb_a and rb_b:
                if dx != 0:
                    v = (rb_a.velocity_x + rb_b.velocity_x) / 2
                    rb_a.velocity_x = v
                    rb_b.velocity_x = v
                if dy != 0:
                    v = (rb_a.velocity_y + rb_b.velocity_y) / 2
                    rb_a.velocity_y = v
                    rb_b.velocity_y = v

    def _fire_event(self, event_name: str, obj_a, obj_b):
        for c in obj_a.components:
            if c.enabled:
                try:
                    getattr(c, event_name)(obj_b)
                except Exception as e:
                    print(f"[Physics] {event_name} error on {obj_a.name}: {e}")
        for c in obj_b.components:
            if c.enabled:
                try:
                    getattr(c, event_name)(obj_a)
                except Exception as e:
                    print(f"[Physics] {event_name} error on {obj_b.name}: {e}")
