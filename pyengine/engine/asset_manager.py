"""Asset manager — caches loaded pygame surfaces and sounds."""
import os
import pygame


class AssetManager:
    def __init__(self, project_root: str = "."):
        self.project_root = project_root
        self._image_cache: dict = {}
        self._sound_cache: dict = {}

    def _resolve(self, path: str) -> str:
        if os.path.isabs(path):
            return path
        return os.path.join(self.project_root, path)

    def load_image(self, path: str, target_w: int = 0, target_h: int = 0) -> pygame.Surface:
        key = (path, target_w, target_h)
        if key in self._image_cache:
            return self._image_cache[key]
        full = self._resolve(path)
        try:
            surf = pygame.image.load(full).convert_alpha()
            if target_w and target_h:
                surf = pygame.transform.scale(surf, (target_w, target_h))
            self._image_cache[key] = surf
            return surf
        except Exception as e:
            print(f"[AssetManager] Failed to load image '{full}': {e}")
            # Return a bright-pink fallback surface
            fallback = pygame.Surface((target_w or 32, target_h or 32), pygame.SRCALPHA)
            fallback.fill((255, 0, 255, 200))
            self._image_cache[key] = fallback
            return fallback

    def load_sound(self, path: str) -> pygame.mixer.Sound | None:
        if path in self._sound_cache:
            return self._sound_cache[path]
        full = self._resolve(path)
        try:
            snd = pygame.mixer.Sound(full)
            self._sound_cache[path] = snd
            return snd
        except Exception as e:
            print(f"[AssetManager] Failed to load sound '{full}': {e}")
            return None

    def clear(self):
        self._image_cache.clear()
        self._sound_cache.clear()
