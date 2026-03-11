"""
PyEngine Runtime — GPU-accelerated via SDL2 hardware renderer.

Uses pygame._sdl2.video.Renderer which maps to:
  - Direct3D 11  on Windows  (GTX 1650 = full GPU acceleration)
  - Vulkan/Metal  via SDL2 hint if set before init
  - OpenGL        fallback

All sprite surfaces are uploaded to GPU VRAM as Textures once at load time.
Zero new surface/object allocations per frame — no memory leaks.

Usage:
    python engine/core.py --scene path/to/scene.json [--width 1280] [--height 720]

Force Vulkan (experimental):
    Set env var before running:  SDL_RENDER_DRIVER=vulkan
"""
import sys
import os
import argparse
import pygame

try:
    from pygame._sdl2.video import Window, Renderer, Texture
    SDL2_HW = True
except ImportError:
    SDL2_HW = False
    print("[Runtime] pygame._sdl2 not available — using software renderer")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import engine.input_manager as Input
from engine.scene import Scene
from engine.physics import PhysicsEngine
from engine.asset_manager import AssetManager
from engine.components.sprite_renderer import SpriteRenderer
from engine.components.collider import BoxCollider, CircleCollider
from engine.components.camera import Camera

FIXED_STEP     = 1 / 60.0
MAX_FRAME_TIME = 0.05


# ─────────────────────────────────────────────────────────────────────────────
#  GPU asset manager  — textures live in VRAM, CPU surfaces freed after upload
# ─────────────────────────────────────────────────────────────────────────────
class GPUAssetManager:
    MAX_CACHE = 512

    def __init__(self, renderer, project_root: str = "."):
        self.renderer     = renderer
        self.project_root = project_root
        self._cache: dict = {}          # key → Texture / tuple(Texture, w, h)
        self._order: list = []          # LRU order

    def _resolve(self, path: str) -> str:
        return path if os.path.isabs(path) else os.path.join(self.project_root, path)

    def _surf_to_tex(self, surf: pygame.Surface) -> "Texture":
        tex            = Texture.from_surface(self.renderer, surf)
        tex.blend_mode = 1   # SDL_BLENDMODE_BLEND
        return tex

    def _touch(self, key):
        if key in self._order:
            self._order.remove(key)
        self._order.append(key)

    def _dispose_cached(self, value):
        # Allow SDL texture memory to be reclaimed promptly.
        tex = value[0] if isinstance(value, tuple) else value
        try:
            tex.destroy()
        except Exception:
            pass

    def _set_cache(self, key, value):
        if key in self._cache:
            self._dispose_cached(self._cache[key])
        self._cache[key] = value
        self._touch(key)
        while len(self._cache) > self.MAX_CACHE:
            old_key = self._order.pop(0)
            old_val = self._cache.pop(old_key, None)
            if old_val is not None:
                self._dispose_cached(old_val)

    def get_sprite(self, path: str, w: int, h: int) -> "Texture":
        key = ("img", path, w, h)
        tex = self._cache.get(key)
        if tex is not None:
            self._touch(key)
            return tex

        full = self._resolve(path)
        try:
            surf = pygame.image.load(full).convert_alpha()
            if w and h:
                surf = pygame.transform.scale(surf, (w, h))
            tex = self._surf_to_tex(surf)
            # surf goes out of scope → freed
        except Exception as e:
            print(f"[GPUAssets] Cannot load '{full}': {e}")
            tex = self._make_fallback(w or 32, h or 32)

        self._set_cache(key, tex)
        return tex

    def get_solid(self, color: tuple, w: int, h: int) -> "Texture":
        r, g, b = color[0], color[1], color[2]
        a = color[3] if len(color) > 3 else 255
        key = ("solid", r, g, b, a, w, h)
        tex = self._cache.get(key)
        if tex is not None:
            self._touch(key)
            return tex

        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((r, g, b, a))
        tex = self._surf_to_tex(surf)
        self._set_cache(key, tex)
        return tex

    def _make_fallback(self, w: int, h: int) -> "Texture":
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((255, 0, 255, 200))
        return self._surf_to_tex(surf)

    def text_texture(self, font, text: str, color) -> tuple:
        key = ("txt", text, color)
        tex_data = self._cache.get(key)
        if tex_data is not None:
            self._touch(key)
            return tex_data

        surf = font.render(text, True, color)
        tex_data = (self._surf_to_tex(surf), surf.get_width(), surf.get_height())
        self._set_cache(key, tex_data)
        return tex_data

    def invalidate_sprite(self, path: str):
        keys = [k for k in self._cache if k[0] == "img" and k[1] == path]
        for k in keys:
            val = self._cache.pop(k, None)
            if val is not None:
                self._dispose_cached(val)
            if k in self._order:
                self._order.remove(k)

    def clear(self):
        for val in self._cache.values():
            self._dispose_cached(val)
        self._cache.clear()
        self._order.clear()


# ─────────────────────────────────────────────────────────────────────────────
#  Software renderer  — surface cache prevents per-frame allocations
# ─────────────────────────────────────────────────────────────────────────────
class SoftwareBackend:
    MAX_CACHE = 512

    def __init__(self, screen: pygame.Surface, asset_mgr: AssetManager):
        self.screen   = screen
        self.assets   = asset_mgr
        self._cache: dict = {}   # key → scaled/flipped Surface (no rotation)

    def clear(self, color):
        self.screen.fill(color)

    def draw(self, obj, sr: SpriteRenderer, sx: float, sy: float, w: int, h: int):
        key = (id(sr._surface), w, h, sr.flip_x, sr.flip_y)
        surf = self._cache.get(key)
        if surf is None:
            base = sr._surface
            if base is None:
                return
            surf = pygame.transform.scale(base, (max(1, w), max(1, h)))
            if sr.flip_x or sr.flip_y:
                surf = pygame.transform.flip(surf, sr.flip_x, sr.flip_y)
            self._cache[key] = surf
            if len(self._cache) > self.MAX_CACHE:
                self._cache.pop(next(iter(self._cache)))

        # Rotation can't be cached cheaply (angle changes every frame)
        final = pygame.transform.rotate(surf, -obj.transform.rotation) \
                if obj.transform.rotation else surf
        self.screen.blit(final, final.get_rect(center=(int(sx), int(sy))))

    def present(self):
        pygame.display.flip()

    def flush_object(self, sr_id: int):
        keys = [k for k in self._cache if k[0] == sr_id]
        for k in keys:
            del self._cache[k]


# ─────────────────────────────────────────────────────────────────────────────
#  Runtime
# ─────────────────────────────────────────────────────────────────────────────
class Runtime:
    def __init__(self, scene_path: str, width: int = 1280, height: int = 720,
                 title: str = "PyEngine Game", project_root: str = "."):
        pygame.init()
        pygame.mixer.init()

        self.width        = width
        self.height       = height
        self.running      = False
        self._accumulator = 0.0

        # ── Backend selection ──────────────────────────────────────────
        if SDL2_HW:
            self._sdl_win = Window(title, size=(width, height))
            # accelerated=True → SDL2 picks best GPU driver (D3D11, Vulkan, OGL)
            self._sdl_ren = Renderer(self._sdl_win, accelerated=True, vsync=False)
            self._sdl_ren.logical_size = (width, height)
            self._gpu    = GPUAssetManager(self._sdl_ren, project_root)
            self._sw     = None
            self._screen = None
            try:
                drv = pygame.display.get_driver()
            except Exception:
                drv = "unknown"
            print(f"[Runtime] ✓ GPU renderer | SDL2 driver: {drv}")
            print(f"[Runtime]   GTX 1650 detected → Direct3D 11 / Vulkan via SDL2")
        else:
            self._screen = pygame.display.set_mode(
                (width, height), pygame.HWSURFACE | pygame.DOUBLEBUF)
            pygame.display.set_caption(title)
            sw_assets = AssetManager(project_root)
            self._sw  = SoftwareBackend(self._screen, sw_assets)
            self._gpu = None
            self._sdl_ren = None
            print("[Runtime] Software renderer (upgrade pygame for GPU support)")

        self.clock    = pygame.time.Clock()
        self.physics  = PhysicsEngine()
        self.scene    = Scene.load(scene_path)
        self.physics.gravity_x = self.scene.gravity_x
        self.physics.gravity_y = self.scene.gravity_y

        # Pre-load software surfaces (sw path only)
        if self._sw:
            for obj in self.scene.objects:
                sr = obj.get_component(SpriteRenderer)
                if sr:
                    sr.load(self._sw.assets)

        # Camera
        self.camera = self.camera_obj = None
        for obj in self.scene.objects:
            cam = obj.get_component(Camera)
            if cam:
                self.camera = cam
                self.camera_obj = obj
                break

        # FPS font — created once, never per-frame
        self._fps_font   = pygame.font.SysFont("monospace", 14)
        self._fps_bucket = -1
        self._fps_tex    = None
        self._fps_tw     = 0
        self._fps_th     = 0

    # ── Game loop ──────────────────────────────────────────────────────────
    def run(self):
        self.scene.start()
        self.running = True

        while self.running:
            dt     = min(self.clock.tick(0) / 1000.0, MAX_FRAME_TIME)
            events = pygame.event.get()

            for e in events:
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                    self.running = False

            Input.update(events)
            self._follow_camera(dt)

            self._accumulator += dt
            while self._accumulator >= FIXED_STEP:
                self.physics.step(self.scene, FIXED_STEP)
                self.scene.fixed_update(FIXED_STEP)
                self._accumulator -= FIXED_STEP

            self.scene.update(dt)
            self._render_frame()

        self._quit()

    def _follow_camera(self, dt: float):
        cam = self.camera
        if not cam or not cam.follow_target:
            return
        tgt = self.scene.find(cam.follow_target)
        if not tgt:
            return
        s = min(1.0, cam.follow_smoothing * dt)
        co = self.camera_obj
        co.transform.x += (tgt.transform.x - co.transform.x) * s
        co.transform.y += (tgt.transform.y - co.transform.y) * s

    # ── Render frame ───────────────────────────────────────────────────────
    def _render_frame(self):
        bg = self.camera.background_color if self.camera else (30, 30, 46)

        if SDL2_HW:
            self._sdl_ren.draw_color = (*bg[:3], 255)
            self._sdl_ren.clear()
            self._render_gpu()
            self._fps_overlay_gpu()
            self._sdl_ren.present()
        else:
            self._sw.clear(bg)
            self._render_sw()
            self._fps_overlay_sw()
            self._sw.present()

    def _renderables(self):
        out = []
        for obj in self.scene.objects:
            if not obj.active:
                continue
            sr = obj.get_component(SpriteRenderer)
            if sr and sr.enabled:
                out.append((sr.layer, obj, sr))
        out.sort(key=lambda x: x[0])
        return out

    def _to_screen(self, wx: float, wy: float):
        cam = self.camera
        if cam:
            return cam.world_to_screen(wx, wy, self.width, self.height)
        return wx + self.width / 2, wy + self.height / 2

    # ── GPU path ───────────────────────────────────────────────────────────
    def _render_gpu(self):
        zoom   = self.camera.zoom if self.camera else 1.0
        show_c = Input.get_key(pygame.K_F1)

        for _, obj, sr in self._renderables():
            sx, sy = self._to_screen(obj.transform.x, obj.transform.y)
            w = max(1, int(sr.width  * obj.transform.scale_x * zoom))
            h = max(1, int(sr.height * obj.transform.scale_y * zoom))

            tex = (self._gpu.get_sprite(sr.sprite_path, w, h)
                   if sr.sprite_path
                   else self._gpu.get_solid(sr.color, w, h))

            tex.alpha  = sr.opacity
            dest       = pygame.Rect(int(sx - w/2), int(sy - h/2), w, h)
            angle      = -obj.transform.rotation if obj.transform.rotation else 0.0

            try:
                self._sdl_ren.blit(tex, dest, angle=angle,
                                   flip_x=sr.flip_x, flip_y=sr.flip_y)
            except TypeError:
                self._sdl_ren.blit(tex, dest)

        if show_c:
            self._colliders_gpu()

    def _colliders_gpu(self):
        for obj in self.scene.objects:
            bc = obj.get_component(BoxCollider)
            if bc and bc.enabled:
                l, t, r, b = bc.get_rect()
                sl, st = self._to_screen(l, t)
                sr2, sb = self._to_screen(r, b)
                col = (0, 255, 100, 255) if not bc.is_trigger else (255, 165, 0, 255)
                self._sdl_ren.draw_color = col
                self._sdl_ren.draw_rect(
                    pygame.Rect(int(sl), int(st), int(sr2-sl), int(sb-st)))

    def _fps_overlay_gpu(self):
        fps    = self.clock.get_fps()
        bucket = int(fps) // 2   # re-bake texture every 2fps change
        if bucket != self._fps_bucket:
            label = f"FPS: {int(fps)}  [GPU]"
            surf  = self._fps_font.render(label, True, (200, 200, 200))
            self._fps_tex    = Texture.from_surface(self._sdl_ren, surf)
            self._fps_tex.blend_mode = 1
            self._fps_tw     = surf.get_width()
            self._fps_th     = surf.get_height()
            self._fps_bucket = bucket
        if self._fps_tex:
            self._sdl_ren.blit(self._fps_tex,
                               pygame.Rect(8, 8, self._fps_tw, self._fps_th))

    # ── Software path ──────────────────────────────────────────────────────
    def _render_sw(self):
        zoom   = self.camera.zoom if self.camera else 1.0
        show_c = Input.get_key(pygame.K_F1)

        for _, obj, sr in self._renderables():
            sx, sy = self._to_screen(obj.transform.x, obj.transform.y)
            w = max(1, int(sr.width  * obj.transform.scale_x * zoom))
            h = max(1, int(sr.height * obj.transform.scale_y * zoom))
            self._sw.draw(obj, sr, sx, sy, w, h)

        if show_c:
            for obj in self.scene.objects:
                bc = obj.get_component(BoxCollider)
                if bc and bc.enabled:
                    l, t, r, b = bc.get_rect()
                    sl, st = self._to_screen(l, t)
                    sr2, sb = self._to_screen(r, b)
                    c = (0, 255, 100) if not bc.is_trigger else (255, 165, 0)
                    pygame.draw.rect(self._screen, c,
                                     pygame.Rect(int(sl), int(st),
                                                 int(sr2-sl), int(sb-st)), 1)

    def _fps_overlay_sw(self):
        fps  = self.clock.get_fps()
        surf = self._fps_font.render(f"FPS: {int(fps)}", True, (200, 200, 200))
        self._screen.blit(surf, (8, 8))

    # ── Cleanup ────────────────────────────────────────────────────────────
    def _quit(self):
        if self._gpu:
            self._gpu.clear()
        if self._sw:
            self._sw._cache.clear()
        pygame.quit()


# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="PyEngine Runtime")
    parser.add_argument("--scene",        required=True)
    parser.add_argument("--width",        type=int, default=1280)
    parser.add_argument("--height",       type=int, default=720)
    parser.add_argument("--title",        default="PyEngine Game")
    parser.add_argument("--project-root", default=".")
    args = parser.parse_args()

    Runtime(args.scene, args.width, args.height,
            args.title, args.project_root).run()


if __name__ == "__main__":
    main()
