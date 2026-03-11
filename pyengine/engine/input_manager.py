"""Input manager — wraps pygame input with a clean API."""
import pygame

_keys_down: set = set()
_keys_pressed: set = set()   # just pressed this frame
_keys_released: set = set()  # just released this frame
_mouse_pos: tuple = (0, 0)
_mouse_buttons: tuple = (False, False, False)
_mouse_pressed: tuple = (False, False, False)
_mouse_released: tuple = (False, False, False)
_mouse_scroll: int = 0

# Key name aliases → pygame constants
KEY_ALIASES = {
    "left": pygame.K_LEFT, "right": pygame.K_RIGHT,
    "up": pygame.K_UP, "down": pygame.K_DOWN,
    "space": pygame.K_SPACE, "enter": pygame.K_RETURN,
    "escape": pygame.K_ESCAPE, "shift": pygame.K_LSHIFT,
    "ctrl": pygame.K_LCTRL, "alt": pygame.K_LALT,
    "w": pygame.K_w, "a": pygame.K_a, "s": pygame.K_s, "d": pygame.K_d,
}


def _resolve(key) -> int:
    if isinstance(key, str):
        key = key.lower()
        return KEY_ALIASES.get(key, getattr(pygame, f"K_{key}", -1))
    return key


def update(events):
    global _keys_pressed, _keys_released, _mouse_pressed, _mouse_released, _mouse_scroll
    _keys_pressed = set()
    _keys_released = set()
    _mouse_pressed = (False, False, False)
    _mouse_released = (False, False, False)
    _mouse_scroll = 0

    global _keys_down, _mouse_buttons, _mouse_pos
    _keys_down = set(pygame.key.get_pressed().__iter__())

    # Re-read raw state
    pressed = pygame.key.get_pressed()
    _keys_down = {i for i, v in enumerate(pressed) if v}
    _mouse_pos = pygame.mouse.get_pos()
    _mouse_buttons = pygame.mouse.get_pressed()

    for event in events:
        if event.type == pygame.KEYDOWN:
            _keys_pressed.add(event.key)
        elif event.type == pygame.KEYUP:
            _keys_released.add(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button <= 3:
                lst = list(_mouse_pressed)
                lst[event.button - 1] = True
                _mouse_pressed = tuple(lst)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button <= 3:
                lst = list(_mouse_released)
                lst[event.button - 1] = True
                _mouse_released = tuple(lst)
        elif event.type == pygame.MOUSEWHEEL:
            _mouse_scroll = event.y


def get_key(key) -> bool:
    """True while key is held."""
    return _resolve(key) in _keys_down


def get_key_down(key) -> bool:
    """True only on the frame the key is first pressed."""
    return _resolve(key) in _keys_pressed


def get_key_up(key) -> bool:
    """True only on the frame the key is released."""
    return _resolve(key) in _keys_released


def get_axis(neg_key, pos_key) -> float:
    """Returns -1, 0, or +1."""
    return (1.0 if get_key(pos_key) else 0.0) - (1.0 if get_key(neg_key) else 0.0)


def get_mouse_pos() -> tuple:
    return _mouse_pos


def get_mouse_button(btn: int) -> bool:
    """btn: 0=left, 1=middle, 2=right."""
    return _mouse_buttons[btn] if btn < len(_mouse_buttons) else False


def get_mouse_button_down(btn: int) -> bool:
    return _mouse_pressed[btn] if btn < len(_mouse_pressed) else False


def get_mouse_scroll() -> int:
    return _mouse_scroll
