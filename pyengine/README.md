# PyEngine — 2D Game Engine

A full-featured 2D game engine built with Python.

---

## Quick Start

```bash
pip install pygame pillow
python launcher.py
```

---

## Features

### Editor
- **Scene Hierarchy** — create, rename, duplicate, delete GameObjects
- **Viewport** — drag objects, pan (middle mouse), zoom (scroll), grid overlay
- **Inspector** — edit every component property live
- **Console** — stdout/stderr redirect, see print() output from scripts
- **Play / Stop** — press ▶ to launch your scene in a pygame window (F5)

### Game Objects & Components
| Component | Description |
|---|---|
| **Transform** | Position (x, y), rotation, scale |
| **SpriteRenderer** | Draw a PNG sprite or solid colour, flip, opacity, layer ordering |
| **BoxCollider** | AABB collision, trigger mode, collision mask (by tag) |
| **CircleCollider** | Circle collision |
| **Rigidbody** | Gravity, velocity, drag, bounciness, static mode |
| **ScriptComponent** | Attach a Python script (opens in VS Code) |
| **Camera** | Zoom, background colour, smooth follow target |

### Scripting (VS Code)
1. Select a GameObject → Add Component → ScriptComponent
2. Click **"Edit in VS Code"**
3. Your script file opens in VS Code

```python
from engine.components.script_component import UserScript
import engine.input_manager as Input

class MyScript(UserScript):
    def start(self):
        self.speed = 300

    def update(self, dt):
        h = Input.get_axis("a", "d")
        self.transform.x += h * self.speed * dt

    def on_collision_enter(self, other):
        print(f"Hit: {other.name}")
```

### Physics
- Gravity (configurable per scene)
- AABB collision resolution  
- Circle colliders
- Trigger zones (no physics response, just events)
- Collision masks — filter which tags collide
- Rigidbody: velocity, drag, bounciness, static bodies

### Sprite Editor
Click **🎨 Sprite Editor** in the toolbar.

**Tools:** Pencil, Eraser, Flood Fill, Line, Rectangle, Ellipse, Eyedropper

**Features:**
- Resolutions from 8×8 to 256×256 (or custom)
- Zoom in/out with scroll wheel  
- Multiple layers
- 40-colour built-in palette + custom colours
- Alpha transparency support
- Undo / Redo (50 levels)
- Flip, rotate
- Export PNG directly to `assets/sprites/`

---

## Input API

```python
import engine.input_manager as Input

Input.get_key("space")           # held
Input.get_key_down("space")      # just pressed
Input.get_key_up("space")        # just released
Input.get_axis("a", "d")         # -1, 0, +1
Input.get_mouse_pos()            # (x, y)
Input.get_mouse_button(0)        # 0=left, 1=mid, 2=right
Input.get_mouse_button_down(0)
Input.get_mouse_scroll()         # +1 / -1
```

Key names: `left right up down space enter escape shift ctrl alt w a s d`  
Or use any single letter/number string.

---

## Project Structure

```
pyengine/
├── launcher.py              ← Start here
├── engine/
│   ├── core.py              ← Pygame runtime
│   ├── game_object.py
│   ├── scene.py
│   ├── physics.py
│   ├── input_manager.py
│   ├── asset_manager.py
│   └── components/
│       ├── transform.py
│       ├── sprite_renderer.py
│       ├── collider.py      ← BoxCollider, CircleCollider, Rigidbody
│       ├── camera.py
│       └── script_component.py  ← UserScript base class
├── editor/
│   ├── main_editor.py       ← Editor window
│   └── sprite_editor.py     ← Pixel art tool
├── scripts/                 ← Your game scripts go here
│   ├── player_script.py
│   └── enemy_patrol.py
├── assets/sprites/          ← Your PNG sprites go here
└── projects/
    └── demo_scene.json      ← Load this to try the demo
```

---

## Scene File Format

Scenes are saved as `.json` — human-readable and version-control friendly.

---

## Runtime Shortcut Keys (while playing)

| Key | Action |
|-----|--------|
| `Escape` | Quit game |
| `F1` (hold) | Show collider outlines |

---

## Demo Scene

File → Open Scene → `projects/demo_scene.json`

Contains:
- Player with WASD/arrow key movement and spacebar jump  
- Ground and two platforms
- Camera that follows the player

Press **▶ Play** (or F5) to run it!
