"""
PyEngine Editor — main editor window.
Dark-themed tkinter GUI with Hierarchy, Viewport, Inspector, Console.
"""
import sys
import os
import json
import subprocess
import shutil
import copy
import math
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.game_object import GameObject
from engine.scene import Scene
from engine.components.transform import Transform
from engine.components.sprite_renderer import SpriteRenderer
from engine.components.collider import BoxCollider, CircleCollider, Rigidbody
from engine.components.script_component import ScriptComponent
from engine.components.camera import Camera
from engine.components import COMPONENT_REGISTRY

# ── Palette ────────────────────────────────────────────────────────────────
BG       = "#1e1e2e"
PANEL    = "#181825"
SURFACE  = "#313244"
SURFACE2 = "#45475a"
ACCENT   = "#89b4fa"
ACCENT2  = "#cba6f7"
GREEN    = "#a6e3a1"
RED      = "#f38ba8"
YELLOW   = "#f9e2af"
TEXT     = "#cdd6f4"
SUBTEXT  = "#a6adc8"
BORDER   = "#45475a"

FONT_MONO = ("Consolas", 10)
FONT_UI   = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_H    = ("Segoe UI", 12, "bold")


def apply_dark_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=TEXT,
                    fieldbackground=SURFACE, bordercolor=BORDER,
                    troughcolor=PANEL, selectbackground=ACCENT,
                    selectforeground=BG, font=FONT_UI)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=TEXT, font=FONT_UI)
    style.configure("TButton", background=SURFACE, foreground=TEXT,
                    borderwidth=1, relief="flat", padding=4)
    style.map("TButton", background=[("active", SURFACE2), ("pressed", ACCENT)])
    style.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT,
                    insertcolor=TEXT, borderwidth=1)
    style.configure("TCombobox", fieldbackground=SURFACE, background=SURFACE,
                    foreground=TEXT, selectbackground=ACCENT)
    style.configure("Treeview", background=PANEL, foreground=TEXT,
                    fieldbackground=PANEL, rowheight=22,
                    borderwidth=0)
    style.configure("Treeview.Heading", background=SURFACE, foreground=ACCENT,
                    font=FONT_BOLD, relief="flat")
    style.map("Treeview", background=[("selected", ACCENT)],
              foreground=[("selected", BG)])
    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", background=SURFACE, foreground=SUBTEXT,
                    padding=[10, 4], borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", BG)],
              foreground=[("selected", TEXT)])
    style.configure("TScrollbar", background=SURFACE, troughcolor=PANEL,
                    borderwidth=0, arrowsize=12)
    style.configure("TCheckbutton", background=BG, foreground=TEXT)
    style.configure("TScale", background=BG, troughcolor=SURFACE)
    style.configure("TSeparator", background=BORDER)
    style.configure("Accent.TButton", background=ACCENT, foreground=BG,
                    font=FONT_BOLD)
    style.map("Accent.TButton", background=[("active", ACCENT2)])
    style.configure("Green.TButton", background=GREEN, foreground=BG, font=FONT_BOLD)
    style.map("Green.TButton", background=[("active", "#b9f1b4")])
    style.configure("Red.TButton", background=RED, foreground=BG, font=FONT_BOLD)


# ── Toolbar ────────────────────────────────────────────────────────────────
class Toolbar(tk.Frame):
    def __init__(self, parent, editor):
        super().__init__(parent, bg=PANEL, pady=4)
        self.editor = editor

        sep_kw = {"bg": BORDER, "width": 1}

        ttk.Button(self, text="▶  Play", style="Green.TButton",
                   command=editor.play).pack(side="left", padx=4)
        ttk.Button(self, text="⏹  Stop", style="Red.TButton",
                   command=editor.stop).pack(side="left", padx=2)

        tk.Frame(self, **sep_kw, height=28).pack(side="left", padx=8, pady=2)

        ttk.Button(self, text="＋ Object",
                   command=editor.create_empty_object).pack(side="left", padx=2)
        ttk.Button(self, text="📷 Camera",
                   command=editor.create_camera).pack(side="left", padx=2)

        tk.Frame(self, **sep_kw, height=28).pack(side="left", padx=8, pady=2)

        ttk.Button(self, text="🎨 Sprite Editor",
                   style="Accent.TButton",
                   command=editor.open_sprite_editor).pack(side="left", padx=4)

        # Right side
        tk.Frame(self, bg=PANEL).pack(side="left", fill="x", expand=True)

        self.scene_label = tk.Label(self, bg=PANEL, fg=SUBTEXT,
                                    font=FONT_MONO, text="No project")
        self.scene_label.pack(side="right", padx=10)

        ttk.Button(self, text="💾 Save", command=editor.save_scene).pack(side="right", padx=2)
        ttk.Button(self, text="📂 Open", command=editor.open_scene).pack(side="right", padx=2)
        ttk.Button(self, text="📄 New",  command=editor.new_scene).pack(side="right", padx=2)


# ── Hierarchy Panel ────────────────────────────────────────────────────────
class HierarchyPanel(tk.Frame):
    def __init__(self, parent, editor):
        super().__init__(parent, bg=PANEL, width=220)
        self.editor = editor
        self.pack_propagate(False)

        hdr = tk.Frame(self, bg=SURFACE)
        hdr.pack(fill="x")
        tk.Label(hdr, text="  HIERARCHY", bg=SURFACE, fg=ACCENT,
                 font=FONT_BOLD, pady=6).pack(side="left")
        ttk.Button(hdr, text="＋", width=3,
                   command=editor.create_empty_object).pack(side="right", padx=4)

        self.tree = ttk.Treeview(self, selectmode="browse", show="tree")
        self.tree.pack(fill="both", expand=True)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        vsb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", self._on_rename)
        self.tree.bind("<Delete>", self._on_delete)

        # Right-click menu
        self.ctx = tk.Menu(self, tearoff=0, bg=SURFACE, fg=TEXT,
                           activebackground=ACCENT, activeforeground=BG)
        self.ctx.add_command(label="Rename",     command=self._begin_rename)
        self.ctx.add_command(label="Duplicate",  command=self._duplicate)
        self.ctx.add_separator()
        self.ctx.add_command(label="Delete",     command=self._delete_selected)
        self.tree.bind("<Button-3>", self._show_ctx)

    def refresh(self):
        sel_id = self._selected_id()
        self.tree.delete(*self.tree.get_children())
        for obj in self.editor.scene.objects:
            icon = self._icon(obj)
            iid = self.tree.insert("", "end", iid=obj.id,
                                   text=f" {icon}  {obj.name}",
                                   tags=("inactive",) if not obj.active else ())
        self.tree.tag_configure("inactive", foreground=SURFACE2)
        # restore selection
        if sel_id and self.tree.exists(sel_id):
            self.tree.selection_set(sel_id)

    def _icon(self, obj):
        if obj.has_component(Camera): return "📷"
        if obj.has_component(SpriteRenderer): return "🖼"
        if obj.has_component(BoxCollider) or obj.has_component(CircleCollider): return "⬜"
        return "○"

    def _selected_id(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def _on_select(self, _event=None):
        sid = self._selected_id()
        if sid:
            obj = self.editor.scene.find_by_id(sid)
            if obj:
                self.editor.select_object(obj)

    def _on_rename(self, _event=None):
        self._begin_rename()

    def _begin_rename(self):
        sid = self._selected_id()
        if not sid:
            return
        obj = self.editor.scene.find_by_id(sid)
        if not obj:
            return
        dlg = SimpleInputDialog(self, "Rename Object", "New name:", obj.name)
        new_name = dlg.result
        if new_name and new_name.strip():
            obj.name = new_name.strip()
            self.refresh()

    def _on_delete(self, _event=None):
        self._delete_selected()

    def _delete_selected(self):
        sid = self._selected_id()
        if not sid:
            return
        obj = self.editor.scene.find_by_id(sid)
        if obj and messagebox.askyesno("Delete", f"Delete '{obj.name}'?",
                                       parent=self):
            self.editor.scene.objects.remove(obj)
            if self.editor.selected_object is obj:
                self.editor.selected_object = None
                self.editor.inspector.clear()
            self.refresh()
            self.editor.viewport.refresh()

    def _duplicate(self):
        sid = self._selected_id()
        if not sid:
            return
        obj = self.editor.scene.find_by_id(sid)
        if obj:
            clone = GameObject.from_dict(obj.to_dict())
            import uuid
            clone.id = str(uuid.uuid4())[:8]
            clone.name = obj.name + " (copy)"
            clone.transform.x += 20
            clone.transform.y += 20
            self.editor.scene.objects.append(clone)
            clone.scene = self.editor.scene
            self.refresh()
            self.editor.viewport.refresh()

    def _show_ctx(self, event):
        sid = self.tree.identify_row(event.y)
        if sid:
            self.tree.selection_set(sid)
        try:
            self.ctx.tk_popup(event.x_root, event.y_root)
        finally:
            self.ctx.grab_release()


# ── Inspector Panel ────────────────────────────────────────────────────────
class InspectorPanel(tk.Frame):
    def __init__(self, parent, editor):
        super().__init__(parent, bg=PANEL, width=280)
        self.editor = editor
        self.pack_propagate(False)
        self._widgets = []
        self._vars = {}

        hdr = tk.Frame(self, bg=SURFACE)
        hdr.pack(fill="x")
        tk.Label(hdr, text="  INSPECTOR", bg=SURFACE, fg=ACCENT,
                 font=FONT_BOLD, pady=6).pack(side="left")

        self.scroll_frame = ScrollableFrame(self)
        self.scroll_frame.pack(fill="both", expand=True)
        self.inner = self.scroll_frame.inner

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self._vars = {}

    def show_object(self, obj: GameObject):
        self.clear()
        if obj is None:
            return

        # ── Object header ──
        row = tk.Frame(self.inner, bg=SURFACE2)
        row.pack(fill="x", pady=(0, 2))

        active_var = tk.BooleanVar(value=obj.active)
        def toggle_active():
            obj.active = active_var.get()
            self.editor.hierarchy.refresh()
        ttk.Checkbutton(row, variable=active_var, command=toggle_active).pack(side="left", padx=4)

        name_var = tk.StringVar(value=obj.name)
        name_entry = ttk.Entry(row, textvariable=name_var, font=FONT_BOLD, width=18)
        name_entry.pack(side="left", padx=4, pady=4, fill="x", expand=True)

        tag_var = tk.StringVar(value=obj.tag)
        tk.Label(row, text="Tag:", bg=SURFACE2, fg=SUBTEXT, font=FONT_UI).pack(side="left")
        tag_entry = ttk.Entry(row, textvariable=tag_var, width=10)
        tag_entry.pack(side="left", padx=4)

        def apply_header(_e=None):
            obj.name = name_var.get() or obj.name
            obj.tag = tag_var.get() or obj.tag
            self.editor.hierarchy.refresh()

        name_entry.bind("<FocusOut>", apply_header)
        tag_entry.bind("<FocusOut>", apply_header)
        name_entry.bind("<Return>", apply_header)

        # ── Components ──
        for comp in obj.components:
            self._add_component_section(obj, comp)

        # ── Add Component button ──
        add_btn = ttk.Button(self.inner, text="＋  Add Component",
                             command=lambda: self._add_component_dialog(obj))
        add_btn.pack(fill="x", padx=8, pady=8)

    def _add_component_section(self, obj, comp):
        cname = comp.__class__.__name__
        color = {
            "Transform": "#313244",
            "SpriteRenderer": "#1c2f3a",
            "BoxCollider": "#2a1e2e",
            "CircleCollider": "#2a1e2e",
            "Rigidbody": "#1e2a1e",
            "ScriptComponent": "#2e2a16",
            "Camera": "#1e2637",
        }.get(cname, SURFACE)

        section = tk.Frame(self.inner, bg=color, relief="flat", bd=0)
        section.pack(fill="x", padx=4, pady=2)

        # Header
        hdr = tk.Frame(section, bg=color)
        hdr.pack(fill="x")

        enabled_var = tk.BooleanVar(value=comp.enabled)
        def toggle(c=comp, v=enabled_var):
            c.enabled = v.get()
        if cname != "Transform":
            ttk.Checkbutton(hdr, variable=enabled_var, command=toggle).pack(side="left", padx=2)

        icon = {"Transform": "⟲", "SpriteRenderer": "🖼", "BoxCollider": "⬜",
                "CircleCollider": "◯", "Rigidbody": "⚙", "ScriptComponent": "📜",
                "Camera": "📷"}.get(cname, "⬡")
        lbl_color = {"Transform": ACCENT, "SpriteRenderer": "#89dceb",
                     "BoxCollider": ACCENT2, "CircleCollider": ACCENT2,
                     "Rigidbody": GREEN, "ScriptComponent": YELLOW,
                     "Camera": "#fab387"}.get(cname, TEXT)
        tk.Label(hdr, text=f" {icon}  {cname}", bg=color, fg=lbl_color,
                 font=FONT_BOLD).pack(side="left", pady=4, padx=2)

        if cname != "Transform":
            tk.Label(hdr, bg=color, fg=RED, text="✕", font=FONT_BOLD,
                     cursor="hand2").pack(side="right", padx=6)
            hdr.winfo_children()[-1].bind(
                "<Button-1>",
                lambda _e, o=obj, c=comp: self._remove_component(o, c)
            )

        # Fields
        fields = tk.Frame(section, bg=color)
        fields.pack(fill="x", padx=8, pady=(0, 6))

        self._build_component_fields(fields, obj, comp, color)

    def _build_component_fields(self, parent, obj, comp, bg):
        cname = comp.__class__.__name__

        def field_row(label, widget_factory, **kw):
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            w = widget_factory(row, **kw)
            w.pack(side="left", fill="x", expand=True, padx=2)
            return w

        def float_entry(parent, attr_obj, attr_name, **kw):
            var = tk.StringVar(value=str(getattr(attr_obj, attr_name)))
            e = ttk.Entry(parent, textvariable=var, width=8, font=FONT_MONO)
            def apply(_e=None):
                try:
                    setattr(attr_obj, attr_name, float(var.get()))
                    self.editor.viewport.refresh()
                except ValueError:
                    pass
            e.bind("<FocusOut>", apply)
            e.bind("<Return>", apply)
            return e

        def int_entry(parent, attr_obj, attr_name, **kw):
            var = tk.StringVar(value=str(getattr(attr_obj, attr_name)))
            e = ttk.Entry(parent, textvariable=var, width=8, font=FONT_MONO)
            def apply(_e=None):
                try:
                    setattr(attr_obj, attr_name, int(var.get()))
                    self.editor.viewport.refresh()
                except ValueError:
                    pass
            e.bind("<FocusOut>", apply)
            e.bind("<Return>", apply)
            return e

        def bool_check(parent, attr_obj, attr_name, **kw):
            var = tk.BooleanVar(value=getattr(attr_obj, attr_name))
            def apply(): setattr(attr_obj, attr_name, var.get())
            c = ttk.Checkbutton(parent, variable=var, command=apply)
            return c

        def str_entry(parent, attr_obj, attr_name, **kw):
            var = tk.StringVar(value=str(getattr(attr_obj, attr_name) or ""))
            e = ttk.Entry(parent, textvariable=var, font=FONT_MONO)
            def apply(_e=None): setattr(attr_obj, attr_name, var.get())
            e.bind("<FocusOut>", apply)
            e.bind("<Return>", apply)
            return e

        t = comp.transform or comp

        if cname == "Transform":
            c = comp
            field_row("X", lambda p: float_entry(p, c, "x"))
            field_row("Y", lambda p: float_entry(p, c, "y"))
            field_row("Rotation", lambda p: float_entry(p, c, "rotation"))
            field_row("Scale X", lambda p: float_entry(p, c, "scale_x"))
            field_row("Scale Y", lambda p: float_entry(p, c, "scale_y"))

        elif cname == "SpriteRenderer":
            c = comp
            # Sprite path with browse button
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="Sprite", bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            sp_var = tk.StringVar(value=c.sprite_path or "")
            sp_e = ttk.Entry(row, textvariable=sp_var, font=FONT_MONO, width=14)
            sp_e.pack(side="left", fill="x", expand=True, padx=2)
            def browse_sprite():
                p = filedialog.askopenfilename(
                    title="Select Sprite",
                    filetypes=[("Images", "*.png *.jpg *.bmp"), ("All", "*.*")])
                if p:
                    c.sprite_path = os.path.relpath(p)
                    sp_var.set(c.sprite_path)
                    self.editor.viewport.invalidate_sprite(c.sprite_path)
                    self.editor.viewport.refresh()
            ttk.Button(row, text="…", width=3, command=browse_sprite).pack(side="left")

            # Colour swatch
            row2 = tk.Frame(parent, bg=bg)
            row2.pack(fill="x", pady=1)
            tk.Label(row2, text="Color", bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            hex_col = "#{:02x}{:02x}{:02x}".format(*c.color)
            swatch = tk.Label(row2, bg=hex_col, width=4, relief="flat")
            swatch.pack(side="left", padx=4, pady=2)
            def pick_color():
                res = colorchooser.askcolor(color=swatch.cget("bg"), parent=self)
                if res[0]:
                    c.color = (int(res[0][0]), int(res[0][1]), int(res[0][2]))
                    swatch.config(bg=res[1])
                    self.editor.viewport.refresh()
            swatch.bind("<Button-1>", lambda _e: pick_color())

            field_row("Width",   lambda p: int_entry(p, c, "width"))
            field_row("Height",  lambda p: int_entry(p, c, "height"))
            field_row("Layer",   lambda p: int_entry(p, c, "layer"))
            field_row("Opacity", lambda p: int_entry(p, c, "opacity"))
            field_row("Flip X",  lambda p: bool_check(p, c, "flip_x"))
            field_row("Flip Y",  lambda p: bool_check(p, c, "flip_y"))

        elif cname in ("BoxCollider", "CircleCollider"):
            c = comp
            if cname == "BoxCollider":
                field_row("Width",    lambda p: float_entry(p, c, "width"))
                field_row("Height",   lambda p: float_entry(p, c, "height"))
            else:
                field_row("Radius",   lambda p: float_entry(p, c, "radius"))
            field_row("Offset X",     lambda p: float_entry(p, c, "offset_x"))
            field_row("Offset Y",     lambda p: float_entry(p, c, "offset_y"))
            field_row("Is Trigger",   lambda p: bool_check(p, c, "is_trigger"))
            # Collision mask
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="Mask (tags)", bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            mask_var = tk.StringVar(value=", ".join(c.collision_mask))
            e = ttk.Entry(row, textvariable=mask_var, font=FONT_MONO)
            e.pack(side="left", fill="x", expand=True, padx=2)
            def apply_mask(_e=None):
                c.collision_mask = [t.strip() for t in mask_var.get().split(",") if t.strip()]
            e.bind("<FocusOut>", apply_mask)
            e.bind("<Return>", apply_mask)

        elif cname == "Rigidbody":
            c = comp
            field_row("Gravity Scale", lambda p: float_entry(p, c, "gravity_scale"))
            field_row("Mass",          lambda p: float_entry(p, c, "mass"))
            field_row("Drag",          lambda p: float_entry(p, c, "drag"))
            field_row("Bounciness",    lambda p: float_entry(p, c, "bounciness"))
            field_row("Is Static",     lambda p: bool_check(p, c, "is_static"))
            field_row("Freeze Rot.",   lambda p: bool_check(p, c, "freeze_rotation"))

        elif cname == "ScriptComponent":
            c = comp
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="Script", bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            sp_var = tk.StringVar(value=c.script_path or "")
            ttk.Entry(row, textvariable=sp_var, font=FONT_MONO, width=14
                      ).pack(side="left", fill="x", expand=True, padx=2)
            def browse_script():
                p = filedialog.askopenfilename(
                    title="Select Script",
                    filetypes=[("Python", "*.py"), ("All", "*.*")])
                if p:
                    c.script_path = os.path.relpath(p)
                    sp_var.set(c.script_path)
            def open_vscode():
                path = c.script_path
                if not path:
                    # create new script
                    name = (obj.name.replace(" ", "_").lower() + "_script.py")
                    path = os.path.join("scripts", name)
                    os.makedirs("scripts", exist_ok=True)
                    if not os.path.exists(path):
                        with open(path, "w") as f:
                            f.write(self._default_script(obj.name))
                    c.script_path = path
                    sp_var.set(path)
                # Open in VS Code
                try:
                    subprocess.Popen(["code", path])
                except FileNotFoundError:
                    # fallback: open with system default
                    if sys.platform == "win32":
                        os.startfile(path)
                    else:
                        subprocess.Popen(["xdg-open", path])
            ttk.Button(row, text="…", width=3, command=browse_script).pack(side="left")
            ttk.Button(parent, text="✏️  Edit in VS Code",
                       command=open_vscode).pack(fill="x", pady=2)

        elif cname == "Camera":
            c = comp
            field_row("Zoom",        lambda p: float_entry(p, c, "zoom"))
            field_row("Follow",      lambda p: str_entry(p, c, "follow_target"))
            field_row("Follow Spd.", lambda p: float_entry(p, c, "follow_smoothing"))
            # Background color swatch
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="BG Color", bg=bg, fg=SUBTEXT,
                     font=FONT_UI, width=14, anchor="w").pack(side="left")
            hex_col = "#{:02x}{:02x}{:02x}".format(*c.background_color)
            swatch = tk.Label(row, bg=hex_col, width=4, relief="flat")
            swatch.pack(side="left", padx=4)
            def pick_bg():
                res = colorchooser.askcolor(color=swatch.cget("bg"), parent=self)
                if res[0]:
                    c.background_color = (int(res[0][0]), int(res[0][1]), int(res[0][2]))
                    swatch.config(bg=res[1])
            swatch.bind("<Button-1>", lambda _e: pick_bg())

    def _default_script(self, name):
        safe = name.replace(" ", "")
        return f'''"""Script for {name}."""
from engine.components.script_component import UserScript
import engine.input_manager as Input


class {safe}Script(UserScript):
    def start(self):
        """Called once when the game starts."""
        self.speed = 200
        print(f"[{name}] started!")

    def update(self, dt):
        """Called every frame. dt = delta time in seconds."""
        # Movement example
        move_x = Input.get_axis("a", "d")
        move_y = Input.get_axis("w", "s")
        self.transform.x += move_x * self.speed * dt
        self.transform.y += move_y * self.speed * dt

    def on_collision_enter(self, other):
        """Called when this object first collides with 'other'."""
        print(f"[{name}] collided with {{other.name}}")
'''

    def _remove_component(self, obj, comp):
        if messagebox.askyesno("Remove Component",
                               f"Remove {comp.__class__.__name__} from {obj.name}?",
                               parent=self):
            obj.remove_component(comp)
            self.show_object(obj)
            self.editor.viewport.refresh()

    def _add_component_dialog(self, obj):
        AddComponentDialog(self, obj, self.editor)


# ── Viewport ───────────────────────────────────────────────────────────────
class Viewport(tk.Frame):
    # Max cached PhotoImage objects — prevents unbounded growth
    _IMG_CACHE_MAX = 64

    def __init__(self, parent, editor):
        super().__init__(parent, bg=BG)
        self.editor = editor

        top = tk.Frame(self, bg=SURFACE)
        top.pack(fill="x")
        tk.Label(top, text="  SCENE VIEW", bg=SURFACE, fg=ACCENT,
                 font=FONT_BOLD, pady=5).pack(side="left")

        self.canvas = tk.Canvas(self, bg="#1a1a2e", highlightthickness=0,
                                cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)

        # Navigation state
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._zoom = 1.0
        self._drag_start = None
        self._drag_obj = None
        self._drag_offset = (0, 0)

        # ── Image cache: (path, w, h) → ImageTk.PhotoImage ──
        # Keyed by rendered size so resizing/zoom invalidates cleanly.
        # Capped at _IMG_CACHE_MAX entries — oldest evicted first (LRU-ish).
        self._img_cache: dict = {}   # key → PhotoImage
        self._img_order: list = []   # insertion order for eviction

        self.canvas.bind("<ButtonPress-2>",   self._pan_start)
        self.canvas.bind("<B2-Motion>",       self._pan_move)
        self.canvas.bind("<ButtonPress-1>",   self._click)
        self.canvas.bind("<B1-Motion>",       self._drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._drag_end)
        self.canvas.bind("<MouseWheel>",      self._wheel)
        self.canvas.bind("<Button-4>",        self._wheel)
        self.canvas.bind("<Button-5>",        self._wheel)
        self.canvas.bind("<Configure>",       lambda _e: self.refresh())

        # Grid
        self._show_grid = True
        tk.BooleanVar().set(True)

        chk_var = tk.BooleanVar(value=True)
        def toggle_grid():
            self._show_grid = chk_var.get()
            self.refresh()
        ttk.Checkbutton(top, text="Grid", variable=chk_var,
                        command=toggle_grid).pack(side="right", padx=8)

        # Reset view button
        ttk.Button(top, text="⌂ Reset View",
                   command=self._reset_view).pack(side="right", padx=4)

    def invalidate_sprite(self, path: str):
        """Drop cached PhotoImage for a sprite path (call when user picks new sprite)."""
        stale = [k for k in self._img_cache if k[0] == path]
        for k in stale:
            self._img_cache.pop(k, None)
            try: self._img_order.remove(k)
            except ValueError: pass

    def _reset_view(self):
        self._pan_x = 0; self._pan_y = 0; self._zoom = 1
        self.refresh()

    def _world_to_canvas(self, wx, wy):
        cw = self.canvas.winfo_width() or 800
        ch = self.canvas.winfo_height() or 600
        sx = (wx + self._pan_x) * self._zoom + cw / 2
        sy = (wy + self._pan_y) * self._zoom + ch / 2
        return sx, sy

    def _canvas_to_world(self, sx, sy):
        cw = self.canvas.winfo_width() or 800
        ch = self.canvas.winfo_height() or 600
        wx = (sx - cw / 2) / self._zoom - self._pan_x
        wy = (sy - ch / 2) / self._zoom - self._pan_y
        return wx, wy

    def refresh(self):
        c = self.canvas
        c.delete("all")
        cw = c.winfo_width() or 800
        ch = c.winfo_height() or 600

        # Background
        c.create_rectangle(0, 0, cw, ch, fill="#1a1a2e", outline="")

        # Grid
        if self._show_grid:
            self._draw_grid(cw, ch)

        # Origin cross
        ox, oy = self._world_to_canvas(0, 0)
        c.create_line(ox - 10, oy, ox + 10, oy, fill="#444466", width=2)
        c.create_line(ox, oy - 10, ox, oy + 10, fill="#444466", width=2)

        # Game objects (sorted by layer)
        objects = sorted(self.editor.scene.objects,
                         key=lambda o: (o.get_component(SpriteRenderer).layer
                                        if o.get_component(SpriteRenderer) else 0))
        for obj in objects:
            self._draw_object(obj)

        # Selected object highlight
        sel = self.editor.selected_object
        if sel:
            self._draw_selection(sel)

        # Info
        c.create_text(8, ch - 8, anchor="sw",
                      text=f"Zoom: {self._zoom:.2f}x  |  Objects: {len(self.editor.scene.objects)}",
                      fill=SUBTEXT, font=FONT_MONO)

    def _draw_grid(self, cw, ch):
        c = self.canvas
        grid_size = max(4, int(32 * self._zoom))
        ox, oy = self._world_to_canvas(0, 0)
        start_x = ox % grid_size
        start_y = oy % grid_size
        col = "#252540"
        for x in range(int(start_x), cw, grid_size):
            c.create_line(x, 0, x, ch, fill=col)
        for y in range(int(start_y), ch, grid_size):
            c.create_line(0, y, cw, y, fill=col)
        # Bold every 4 cells
        bold_col = "#2d2d55"
        big = grid_size * 4
        for x in range(int(ox % big), cw, big):
            c.create_line(x, 0, x, ch, fill=bold_col)
        for y in range(int(oy % big), ch, big):
            c.create_line(0, y, cw, y, fill=bold_col)

    def _draw_object(self, obj):
        c = self.canvas
        if not obj.active:
            return
        t = obj.transform
        sx, sy = self._world_to_canvas(t.x, t.y)
        sr = obj.get_component(SpriteRenderer)

        if sr and sr.enabled:
            w = sr.width * t.scale_x * self._zoom
            h = sr.height * t.scale_y * self._zoom
            col = "#{:02x}{:02x}{:02x}".format(*sr.color)
            # If sprite file exists, show preview using the shared cache
            if sr.sprite_path and os.path.exists(sr.sprite_path):
                try:
                    from PIL import Image, ImageTk
                    iw, ih = max(1, int(w)), max(1, int(h))
                    cache_key = (sr.sprite_path, iw, ih)
                    photo = self._img_cache.get(cache_key)
                    if photo is None:
                        img   = Image.open(sr.sprite_path).convert("RGBA")
                        img   = img.resize((iw, ih), Image.NEAREST)
                        photo = ImageTk.PhotoImage(img)
                        # Evict oldest if over limit
                        if len(self._img_cache) >= self._IMG_CACHE_MAX:
                            old_key = self._img_order.pop(0)
                            self._img_cache.pop(old_key, None)
                        self._img_cache[cache_key] = photo
                        self._img_order.append(cache_key)
                    c.create_image(sx, sy, image=photo, anchor="center")
                except Exception:
                    c.create_rectangle(sx - w/2, sy - h/2, sx + w/2, sy + h/2,
                                       fill=col, outline="")
            else:
                # Solid colour rect — no image object needed
                c.create_rectangle(sx - w/2, sy - h/2, sx + w/2, sy + h/2,
                                   fill=col, outline="")

            # Rotation indicator
            if t.rotation:
                import math
                rad = math.radians(t.rotation)
                ex = sx + math.cos(rad) * (w / 2 + 6)
                ey = sy + math.sin(rad) * (h / 2 + 6)
                c.create_line(sx, sy, ex, ey, fill=ACCENT, width=2)
        else:
            # Empty object dot
            r = max(4, 5 * self._zoom)
            c.create_oval(sx - r, sy - r, sx + r, sy + r,
                          fill=SURFACE2, outline=SUBTEXT)

        # Camera indicator
        cam = obj.get_component(Camera)
        if cam:
            cw_s = self.canvas.winfo_width() or 800
            ch_s = self.canvas.winfo_height() or 600
            vw = 200 * self._zoom
            vh = 120 * self._zoom
            c.create_rectangle(sx - vw/2, sy - vh/2, sx + vw/2, sy + vh/2,
                               outline="#fab387", width=1, dash=(4, 3))
            c.create_text(sx, sy - vh/2 - 8, text="📷 Camera",
                         fill="#fab387", font=FONT_MONO)

        # Name label
        c.create_text(sx, sy + max(16, (sr.height * t.scale_y * self._zoom / 2 + 12) if sr else 16),
                     text=obj.name, fill=SUBTEXT, font=FONT_MONO, anchor="n")

        # Collider outline
        bc = obj.get_component(BoxCollider)
        if bc and bc.enabled:
            l, top, r, bot = bc.get_rect()
            sl, st = self._world_to_canvas(l, top)
            sr2, sb = self._world_to_canvas(r, bot)
            col = "#a6e3a1" if not bc.is_trigger else "#f9e2af"
            c.create_rectangle(sl, st, sr2, sb, outline=col, width=1, dash=(3, 2))

        cc = obj.get_component(CircleCollider)
        if cc and cc.enabled:
            import math
            cx2, cy2 = self._world_to_canvas(t.x + cc.offset_x, t.y + cc.offset_y)
            rad = cc.radius * self._zoom
            col = "#a6e3a1" if not cc.is_trigger else "#f9e2af"
            c.create_oval(cx2 - rad, cy2 - rad, cx2 + rad, cy2 + rad,
                         outline=col, width=1, dash=(3, 2))

    def _draw_selection(self, obj):
        c = self.canvas
        t = obj.transform
        sx, sy = self._world_to_canvas(t.x, t.y)
        sr = obj.get_component(SpriteRenderer)
        if sr:
            w = sr.width * t.scale_x * self._zoom
            h = sr.height * t.scale_y * self._zoom
        else:
            w, h = 20 * self._zoom, 20 * self._zoom
        # Dashed selection rect
        c.create_rectangle(sx - w/2 - 3, sy - h/2 - 3,
                           sx + w/2 + 3, sy + h/2 + 3,
                           outline=ACCENT, width=2, dash=(6, 3))
        # Corner handles
        hs = 6
        for hx, hy in [(sx - w/2, sy - h/2), (sx + w/2, sy - h/2),
                        (sx - w/2, sy + h/2), (sx + w/2, sy + h/2)]:
            c.create_rectangle(hx - hs/2, hy - hs/2,
                               hx + hs/2, hy + hs/2,
                               fill=ACCENT, outline=BG, width=1)

    def _hit_test(self, sx, sy):
        """Return the topmost object at canvas position (sx, sy)."""
        wx, wy = self._canvas_to_world(sx, sy)
        hit = None
        for obj in reversed(self.editor.scene.objects):
            t = obj.transform
            sr = obj.get_component(SpriteRenderer)
            if sr:
                hw = sr.width * t.scale_x / 2
                hh = sr.height * t.scale_y / 2
                if abs(wx - t.x) <= hw and abs(wy - t.y) <= hh:
                    hit = obj
                    break
            else:
                if abs(wx - t.x) <= 10 and abs(wy - t.y) <= 10:
                    hit = obj
                    break
        return hit

    def _click(self, event):
        obj = self._hit_test(event.x, event.y)
        if obj:
            self._drag_obj = obj
            self._drag_offset = (obj.transform.x - self._canvas_to_world(event.x, event.y)[0],
                                  obj.transform.y - self._canvas_to_world(event.x, event.y)[1])
            self.editor.select_object(obj)
        else:
            self.editor.select_object(None)
        self.refresh()

    def _drag_move(self, event):
        if self._drag_obj:
            wx, wy = self._canvas_to_world(event.x, event.y)
            self._drag_obj.transform.x = wx + self._drag_offset[0]
            self._drag_obj.transform.y = wy + self._drag_offset[1]
            self.refresh()
            self.editor.inspector.show_object(self._drag_obj)

    def _drag_end(self, _event):
        self._drag_obj = None

    def _pan_start(self, event):
        self._drag_start = (event.x, event.y, self._pan_x, self._pan_y)

    def _pan_move(self, event):
        if self._drag_start:
            dx = (event.x - self._drag_start[0]) / self._zoom
            dy = (event.y - self._drag_start[1]) / self._zoom
            self._pan_x = self._drag_start[2] + dx
            self._pan_y = self._drag_start[3] + dy
            self.refresh()

    def _wheel(self, event):
        delta = 0
        if event.num == 4: delta = 1
        elif event.num == 5: delta = -1
        else: delta = 1 if event.delta > 0 else -1
        factor = 1.1 if delta > 0 else 0.9
        self._zoom = max(0.1, min(10.0, self._zoom * factor))
        self.refresh()


# ── Console Panel ──────────────────────────────────────────────────────────
class ConsolePanel(tk.Frame):
    MAX_LINES = 2000

    def __init__(self, parent):
        super().__init__(parent, bg=PANEL)

        hdr = tk.Frame(self, bg=SURFACE)
        hdr.pack(fill="x")
        tk.Label(hdr, text="  CONSOLE", bg=SURFACE, fg=ACCENT,
                 font=FONT_BOLD, pady=5).pack(side="left")
        ttk.Button(hdr, text="Clear",
                   command=self.clear).pack(side="right", padx=4)

        self.text = tk.Text(self, height=8, bg="#0d0d1a", fg=TEXT,
                            font=FONT_MONO, state="disabled",
                            relief="flat", padx=6, pady=4,
                            selectbackground=SURFACE2)
        self.text.pack(fill="both", expand=True)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        vsb.pack(side="right", fill="y")
        self.text.config(yscrollcommand=vsb.set)

        self.text.tag_config("info",  foreground=TEXT)
        self.text.tag_config("warn",  foreground=YELLOW)
        self.text.tag_config("error", foreground=RED)
        self.text.tag_config("ok",    foreground=GREEN)

        # Redirect stdout/stderr
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr
        sys.stdout = ConsoleRedirect(self, "info")
        sys.stderr = ConsoleRedirect(self, "error")

    def log(self, msg: str, level="info"):
        self.text.config(state="normal")
        self.text.insert("end", msg + "\n", level)

        line_count = int(self.text.index("end-1c").split(".")[0])
        overflow = line_count - self.MAX_LINES
        if overflow > 0:
            self.text.delete("1.0", f"{overflow + 1}.0")

        self.text.see("end")
        self.text.config(state="disabled")

    def restore_streams(self):
        if sys.stdout is not self._orig_stdout:
            sys.stdout = self._orig_stdout
        if sys.stderr is not self._orig_stderr:
            sys.stderr = self._orig_stderr

    def clear(self):
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.config(state="disabled")


class ConsoleRedirect:
    def __init__(self, console: ConsolePanel, level="info"):
        self.console = console
        self.level = level
        self._orig = sys.__stdout__ if level == "info" else sys.__stderr__

    def write(self, msg):
        if msg.strip():
            try:
                self.console.log(msg.rstrip(), self.level)
            except Exception:
                pass
        if self._orig:
            try:
                self._orig.write(msg)
            except Exception:
                pass

    def flush(self): pass


# ── Utility widgets ────────────────────────────────────────────────────────
class ScrollableFrame(tk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=PANEL, **kw)
        canvas = tk.Canvas(self, bg=PANEL, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(canvas, bg=PANEL)
        window = canvas.create_window(0, 0, anchor="nw", window=self.inner)

        def _on_configure(_e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(window, width=canvas.winfo_width())
        self.inner.bind("<Configure>", _on_configure)
        canvas.bind("<Configure>", _on_configure)
        self.inner.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))


class SimpleInputDialog(tk.Toplevel):
    def __init__(self, parent, title, prompt, initial=""):
        super().__init__(parent)
        self.title(title)
        self.result = None
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()

        tk.Label(self, text=prompt, bg=BG, fg=TEXT, font=FONT_UI).pack(padx=16, pady=(12, 4))
        self._var = tk.StringVar(value=initial)
        e = ttk.Entry(self, textvariable=self._var, font=FONT_MONO, width=30)
        e.pack(padx=16, pady=4)
        e.select_range(0, "end")
        e.focus_set()
        e.bind("<Return>", lambda _: self._ok())

        btn_row = tk.Frame(self, bg=BG)
        btn_row.pack(pady=8)
        ttk.Button(btn_row, text="OK",     command=self._ok).pack(side="left", padx=4)
        ttk.Button(btn_row, text="Cancel", command=self.destroy).pack(side="left", padx=4)
        self.wait_window()

    def _ok(self):
        self.result = self._var.get()
        self.destroy()


class AddComponentDialog(tk.Toplevel):
    CATEGORIES = {
        "Rendering":  ["SpriteRenderer"],
        "Physics":    ["BoxCollider", "CircleCollider", "Rigidbody"],
        "Scripting":  ["ScriptComponent"],
        "Scene":      ["Camera"],
    }

    def __init__(self, parent, obj, editor):
        super().__init__(parent)
        self.title("Add Component")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self.obj = obj
        self.editor = editor

        tk.Label(self, text="Add Component", bg=BG, fg=ACCENT,
                 font=FONT_H, pady=8).pack()

        for cat, comps in self.CATEGORIES.items():
            tk.Label(self, text=f"  {cat}", bg=SURFACE, fg=SUBTEXT,
                     font=FONT_BOLD, anchor="w", pady=2).pack(fill="x")
            for cname in comps:
                btn = tk.Button(self, text=f"    {cname}", bg=BG, fg=TEXT,
                                font=FONT_UI, anchor="w", relief="flat",
                                activebackground=SURFACE, activeforeground=ACCENT,
                                command=lambda n=cname: self._add(n))
                btn.pack(fill="x", padx=4, pady=1)

        ttk.Button(self, text="Cancel", command=self.destroy).pack(pady=8)

    def _add(self, cname):
        cls = COMPONENT_REGISTRY.get(cname)
        if cls:
            # Check for duplicates on some components
            if cls in (Camera,) and self.obj.has_component(cls):
                messagebox.showwarning("Duplicate", f"{cname} already on object.", parent=self)
                return
            self.obj.add_component(cls())
            self.editor.inspector.show_object(self.obj)
            self.editor.viewport.refresh()
        self.destroy()


# ── Main Editor ────────────────────────────────────────────────────────────
class MainEditor:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PyEngine Editor")
        self.root.geometry("1400x850")
        self.root.configure(bg=BG)
        apply_dark_theme(self.root)

        self.scene = Scene("Untitled Scene")
        self.scene_path: str | None = None
        self.selected_object: GameObject | None = None
        self._play_process = None
        self._project_root = os.getcwd()

        self._build_ui()
        self._create_default_scene()

    def _build_ui(self):
        # Toolbar
        self.toolbar = Toolbar(self.root, self)
        self.toolbar.pack(fill="x", side="top")
        ttk.Separator(self.root, orient="horizontal").pack(fill="x")

        # Main content
        self.paned = tk.PanedWindow(self.root, orient="horizontal",
                                    bg=BORDER, sashwidth=4,
                                    sashrelief="flat")
        self.paned.pack(fill="both", expand=True)

        # Left: Hierarchy
        self.hierarchy = HierarchyPanel(self.paned, self)
        self.paned.add(self.hierarchy, minsize=160)

        # Center+Bottom
        center_paned = tk.PanedWindow(self.paned, orient="vertical",
                                       bg=BORDER, sashwidth=4)
        self.paned.add(center_paned, minsize=400)

        self.viewport = Viewport(center_paned, self)
        center_paned.add(self.viewport, minsize=200)

        self.console = ConsolePanel(center_paned)
        center_paned.add(self.console, minsize=100)

        # Right: Inspector
        self.inspector = InspectorPanel(self.paned, self)
        self.paned.add(self.inspector, minsize=240)

        # Menu bar
        self._build_menu()

    def _build_menu(self):
        mb = tk.Menu(self.root, bg=SURFACE, fg=TEXT, activebackground=ACCENT,
                     activeforeground=BG, tearoff=0)

        file_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, activebackground=ACCENT,
                         activeforeground=BG, tearoff=0)
        file_m.add_command(label="New Scene",    command=self.new_scene,   accelerator="Ctrl+N")
        file_m.add_command(label="Open Scene…",  command=self.open_scene,  accelerator="Ctrl+O")
        file_m.add_command(label="Save Scene",   command=self.save_scene,  accelerator="Ctrl+S")
        file_m.add_command(label="Save Scene As…", command=self.save_scene_as)
        file_m.add_separator()
        file_m.add_command(label="Exit",         command=self.root.quit)
        mb.add_cascade(label="File", menu=file_m)

        go_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, activebackground=ACCENT,
                       activeforeground=BG, tearoff=0)
        go_m.add_command(label="Empty Object",    command=self.create_empty_object)
        go_m.add_command(label="Sprite Object",   command=self.create_sprite_object)
        go_m.add_command(label="Camera",          command=self.create_camera)
        go_m.add_separator()
        go_m.add_command(label="Platform (static)", command=self.create_platform)
        go_m.add_command(label="Player (rigidbody)", command=self.create_player)
        mb.add_cascade(label="GameObject", menu=go_m)

        run_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, activebackground=ACCENT,
                        activeforeground=BG, tearoff=0)
        run_m.add_command(label="▶  Play",  command=self.play,  accelerator="F5")
        run_m.add_command(label="⏹  Stop",  command=self.stop,  accelerator="Shift+F5")
        mb.add_cascade(label="Run", menu=run_m)

        win_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, activebackground=ACCENT,
                        activeforeground=BG, tearoff=0)
        win_m.add_command(label="Sprite Editor", command=self.open_sprite_editor)
        mb.add_cascade(label="Window", menu=win_m)

        self.root.config(menu=mb)

        # Keyboard shortcuts
        self.root.bind("<Control-n>", lambda _: self.new_scene())
        self.root.bind("<Control-o>", lambda _: self.open_scene())
        self.root.bind("<Control-s>", lambda _: self.save_scene())
        self.root.bind("<F5>",        lambda _: self.play())
        self.root.bind("<Shift-F5>",  lambda _: self.stop())
        self.root.bind("<Delete>",    lambda _: self._delete_selected())

    def _create_default_scene(self):
        # Camera
        cam_obj = GameObject("Main Camera")
        cam_obj.add_component(Camera(background_color=(20, 20, 35)))
        cam_obj.transform.x = 0
        cam_obj.transform.y = 0
        self.scene.objects.append(cam_obj)
        cam_obj.scene = self.scene

        print("[PyEngine] Welcome! Create GameObjects from the GameObject menu or toolbar.")
        print("[PyEngine] Press F5 to play. Hold F1 during play to see colliders.")
        self._refresh_all()

    def _refresh_all(self):
        self.hierarchy.refresh()
        self.viewport.refresh()
        self.toolbar.scene_label.config(
            text=self.scene.name + (" *" if not self.scene_path else ""))

    def select_object(self, obj: GameObject | None):
        self.selected_object = obj
        self.inspector.show_object(obj)
        self.hierarchy.refresh()
        self.viewport.refresh()

    # ── Object creation helpers ──────────────────────────────────────────
    def create_empty_object(self):
        obj = GameObject("GameObject")
        self.scene.objects.append(obj)
        obj.scene = self.scene
        self._refresh_all()
        self.select_object(obj)

    def create_sprite_object(self):
        obj = GameObject("Sprite")
        obj.add_component(SpriteRenderer(color=(100, 149, 237), width=64, height=64))
        self.scene.objects.append(obj)
        obj.scene = self.scene
        self._refresh_all()
        self.select_object(obj)

    def create_camera(self):
        obj = GameObject("Camera")
        obj.add_component(Camera())
        self.scene.objects.append(obj)
        obj.scene = self.scene
        self._refresh_all()
        self.select_object(obj)

    def create_platform(self):
        obj = GameObject("Platform")
        obj.tag = "Ground"
        obj.add_component(SpriteRenderer(color=(74, 74, 104), width=200, height=32))
        bc = BoxCollider(width=200, height=32)
        obj.add_component(bc)
        rb = Rigidbody(is_static=True)
        obj.add_component(rb)
        obj.transform.y = 150
        self.scene.objects.append(obj)
        obj.scene = self.scene
        self._refresh_all()
        self.select_object(obj)
        print(f"[Editor] Created Platform at y=150. Tag=Ground, static Rigidbody.")

    def create_player(self):
        obj = GameObject("Player")
        obj.tag = "Player"
        obj.add_component(SpriteRenderer(color=(137, 180, 250), width=32, height=48))
        obj.add_component(BoxCollider(width=28, height=46))
        obj.add_component(Rigidbody(gravity_scale=1.0, freeze_rotation=True))
        sc = ScriptComponent()
        obj.add_component(sc)
        obj.transform.y = 0
        self.scene.objects.append(obj)
        obj.scene = self.scene
        self._refresh_all()
        self.select_object(obj)
        # Create default player script
        os.makedirs("scripts", exist_ok=True)
        spath = os.path.join("scripts", "player_script.py")
        if not os.path.exists(spath):
            with open(spath, "w") as f:
                f.write(self._default_player_script())
        sc.script_path = spath
        self.inspector.show_object(obj)
        print(f"[Editor] Created Player with script at '{spath}'. Click 'Edit in VS Code' to customize.")

    def _default_player_script(self):
        return '''"""Player controller script."""
from engine.components.script_component import UserScript
from engine.components.collider import Rigidbody
import engine.input_manager as Input


class PlayerScript(UserScript):
    def start(self):
        self.speed = 300
        self.jump_force = -500
        self.rb = self.get_component(Rigidbody)
        self.on_ground = False

    def update(self, dt):
        # Horizontal movement
        h = Input.get_axis("a", "d")
        if not h:
            h = Input.get_axis("left", "right")
        if self.rb:
            self.rb.velocity_x = h * self.speed

        # Jump
        if self.on_ground and (Input.get_key_down("space") or
                               Input.get_key_down("up") or
                               Input.get_key_down("w")):
            if self.rb:
                self.rb.velocity_y = self.jump_force
            self.on_ground = False

        # Sprite flip
        from engine.components.sprite_renderer import SpriteRenderer
        sr = self.get_component(SpriteRenderer)
        if sr:
            if h < 0:  sr.flip_x = True
            elif h > 0: sr.flip_x = False

    def on_collision_enter(self, other):
        if other.tag == "Ground":
            self.on_ground = True

    def on_collision_exit(self, other):
        if other.tag == "Ground":
            self.on_ground = False
'''

    def _delete_selected(self):
        if self.selected_object and self.selected_object in self.scene.objects:
            self.scene.objects.remove(self.selected_object)
            self.selected_object = None
            self.inspector.clear()
            self._refresh_all()

    # ── Play / Stop ──────────────────────────────────────────────────────
    def play(self):
        if self._play_process and self._play_process.poll() is None:
            print("[Editor] Game already running.")
            return
        # Save temp scene
        tmp = os.path.join(self._project_root, ".tmp_scene.json")
        self.scene.save(tmp)
        print(f"[Editor] ▶ Starting game...")
        engine_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "engine", "core.py")
        cmd = [sys.executable, engine_path,
               "--scene", tmp,
               "--title", self.scene.name,
               "--project-root", self._project_root]
        self._play_process = subprocess.Popen(cmd, cwd=self._project_root)

    def stop(self):
        if self._play_process:
            self._play_process.terminate()
            self._play_process = None
            print("[Editor] ⏹ Game stopped.")

    # ── Scene I/O ────────────────────────────────────────────────────────
    def new_scene(self):
        if messagebox.askyesno("New Scene", "Create new scene? Unsaved changes will be lost."):
            self.scene = Scene("Untitled Scene")
            self.scene_path = None
            self.selected_object = None
            self.inspector.clear()
            self._create_default_scene()

    def save_scene(self):
        if self.scene_path:
            self.scene.save(self.scene_path)
            print(f"[Editor] 💾 Saved: {self.scene_path}")
            self.toolbar.scene_label.config(text=self.scene.name)
        else:
            self.save_scene_as()

    def save_scene_as(self):
        path = filedialog.asksaveasfilename(
            title="Save Scene", defaultextension=".json",
            filetypes=[("Scene", "*.json"), ("All", "*.*")])
        if path:
            self.scene_path = path
            self.scene.name = os.path.splitext(os.path.basename(path))[0]
            self.scene.save(path)
            print(f"[Editor] 💾 Saved: {path}")
            self.toolbar.scene_label.config(text=self.scene.name)

    def open_scene(self):
        path = filedialog.askopenfilename(
            title="Open Scene",
            filetypes=[("Scene", "*.json"), ("All", "*.*")])
        if path:
            try:
                self.scene = Scene.load(path)
                self.scene_path = path
                self.selected_object = None
                self.inspector.clear()
                self._refresh_all()
                print(f"[Editor] 📂 Opened: {path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load scene:\n{e}")
                print(f"[Editor] ERROR: {e}")

    # ── Sprite Editor ────────────────────────────────────────────────────
    def open_sprite_editor(self):
        from editor.sprite_editor import SpriteEditorWindow
        SpriteEditorWindow(self.root)

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _on_close(self):
        self.stop()
        self.console.restore_streams()
        self.root.destroy()
