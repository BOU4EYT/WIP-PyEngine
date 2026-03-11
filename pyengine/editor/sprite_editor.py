"""
PyEngine Sprite Editor — pixel art drawing tool.
Supports multiple resolutions, drawing tools, layers, and PNG export.
"""
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

try:
    from PIL import Image, ImageTk, ImageDraw
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ── Palette ────────────────────────────────────────────────────────────────
BG       = "#1e1e2e"
PANEL    = "#181825"
SURFACE  = "#313244"
SURFACE2 = "#45475a"
ACCENT   = "#89b4fa"
TEXT     = "#cdd6f4"
SUBTEXT  = "#a6adc8"
BORDER   = "#45475a"
FONT_UI  = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_MONO = ("Consolas", 10)

DEFAULT_PALETTE = [
    "#000000", "#ffffff", "#ff0000", "#00ff00", "#0000ff",
    "#ffff00", "#ff00ff", "#00ffff", "#ff8800", "#8800ff",
    "#ff6699", "#66ff99", "#6699ff", "#ffcc00", "#00ccff",
    "#ff3300", "#33ff00", "#0033ff", "#884400", "#448800",
    "#004488", "#aaaaaa", "#555555", "#cccccc", "#333333",
    "#89b4fa", "#a6e3a1", "#f38ba8", "#fab387", "#f9e2af",
    "#cba6f7", "#89dceb", "#313244", "#45475a", "#1e1e2e",
    "#b4befe", "#f5c2e7", "#eba0ac", "#74c7ec", "#94e2d5",
]


def hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple:
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return (r, g, b, alpha)


def rgba_to_hex(rgba: tuple) -> str:
    return "#{:02x}{:02x}{:02x}".format(rgba[0], rgba[1], rgba[2])


class SpriteEditorWindow(tk.Toplevel):
    RESOLUTIONS = [
        ("8×8",    8,   8),
        ("16×16",  16,  16),
        ("32×32",  32,  32),
        ("48×48",  48,  48),
        ("64×64",  64,  64),
        ("128×128",128, 128),
        ("256×256",256, 256),
        ("Custom…",0,   0),
    ]
    TOOLS = ["Pencil", "Eraser", "Fill", "Line", "Rect", "Ellipse", "Eyedropper", "Select"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.title("PyEngine — Sprite Editor")
        self.geometry("1100x780")
        self.configure(bg=BG)
        self.resizable(True, True)

        if not PIL_AVAILABLE:
            messagebox.showerror("Missing Dependency",
                                 "Pillow is required for the Sprite Editor.\n"
                                 "Run: pip install pillow",
                                 parent=self)
            self.destroy()
            return

        # State
        self.canvas_w = 32
        self.canvas_h = 32
        self.zoom = 12
        self._current_tool = "Pencil"
        self._primary_color = (0, 0, 0, 255)
        self._secondary_color = (255, 255, 255, 255)
        self._layers: list[dict] = []
        self._current_layer = 0
        self._undo_stack = []
        self._redo_stack = []
        self._saved_path: str | None = None
        self._drawing = False
        self._last_px = None
        self._line_start = None
        self._rect_start = None
        self._ellipse_start = None
        self._preview_image = None
        self._checkerboard = None

        self._build_ui()
        self._new_canvas(32, 32)
        self.lift()

    # ── UI ─────────────────────────────────────────────────────────────────
    def _build_ui(self):
        # Menu
        mb = tk.Menu(self, bg=SURFACE, fg=TEXT, tearoff=0,
                     activebackground=ACCENT, activeforeground=BG)
        file_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, tearoff=0,
                         activebackground=ACCENT, activeforeground=BG)
        file_m.add_command(label="New…",          command=self._cmd_new,   accelerator="Ctrl+N")
        file_m.add_command(label="Open PNG…",     command=self._cmd_open,  accelerator="Ctrl+O")
        file_m.add_command(label="Save",          command=self._cmd_save,  accelerator="Ctrl+S")
        file_m.add_command(label="Save As PNG…",  command=self._cmd_save_as)
        file_m.add_separator()
        file_m.add_command(label="Close",         command=self.destroy)
        mb.add_cascade(label="File", menu=file_m)

        edit_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, tearoff=0,
                         activebackground=ACCENT, activeforeground=BG)
        edit_m.add_command(label="Undo", command=self._undo, accelerator="Ctrl+Z")
        edit_m.add_command(label="Redo", command=self._redo, accelerator="Ctrl+Y")
        edit_m.add_separator()
        edit_m.add_command(label="Clear Canvas",    command=self._clear)
        edit_m.add_command(label="Fill with Color", command=self._fill_all)
        mb.add_cascade(label="Edit", menu=edit_m)

        img_m = tk.Menu(mb, bg=SURFACE, fg=TEXT, tearoff=0,
                        activebackground=ACCENT, activeforeground=BG)
        img_m.add_command(label="Flip Horizontal", command=self._flip_h)
        img_m.add_command(label="Flip Vertical",   command=self._flip_v)
        img_m.add_command(label="Rotate 90° CW",   command=lambda: self._rotate(90))
        img_m.add_command(label="Rotate 90° CCW",  command=lambda: self._rotate(-90))
        mb.add_cascade(label="Image", menu=img_m)
        self.config(menu=mb)

        # Keyboard shortcuts
        self.bind("<Control-z>", lambda _: self._undo())
        self.bind("<Control-y>", lambda _: self._redo())
        self.bind("<Control-s>", lambda _: self._cmd_save())
        self.bind("<Control-n>", lambda _: self._cmd_new())
        self.bind("<Control-o>", lambda _: self._cmd_open())
        for i, tool in enumerate(self.TOOLS[:9]):
            self.bind(str(i + 1), lambda _e, t=tool: self._set_tool(t))

        # Main layout
        top = tk.Frame(self, bg=PANEL)
        top.pack(fill="x", padx=0, pady=0)
        self._build_toolbar(top)

        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True)

        # Left toolbar (tools)
        self._build_tool_panel(main)

        # Center (canvas + scrollbars)
        center = tk.Frame(main, bg=BG)
        center.pack(side="left", fill="both", expand=True)

        self._build_canvas_area(center)

        # Right panel
        self._build_right_panel(main)

    def _build_toolbar(self, parent):
        tk.Label(parent, text="  🎨 Sprite Editor", bg=PANEL, fg=ACCENT,
                 font=FONT_BOLD, pady=6).pack(side="left")

        for label, cmd in [("New", self._cmd_new), ("Open", self._cmd_open),
                            ("Save", self._cmd_save)]:
            ttk.Button(parent, text=label, command=cmd).pack(side="left", padx=2, pady=4)

        tk.Frame(parent, bg=BORDER, width=1, height=28).pack(side="left", padx=8, pady=2)

        # Zoom controls
        tk.Label(parent, text="Zoom:", bg=PANEL, fg=SUBTEXT, font=FONT_UI).pack(side="left")
        self._zoom_label = tk.Label(parent, text="12x", bg=PANEL, fg=TEXT,
                                     font=FONT_BOLD, width=4)
        self._zoom_label.pack(side="left")
        ttk.Button(parent, text="−", width=2,
                   command=lambda: self._set_zoom(self.zoom - 2)).pack(side="left")
        ttk.Button(parent, text="＋", width=2,
                   command=lambda: self._set_zoom(self.zoom + 2)).pack(side="left", padx=(0, 8))

        # Canvas size
        tk.Label(parent, text="Size:", bg=PANEL, fg=SUBTEXT, font=FONT_UI).pack(side="left")
        self._size_label = tk.Label(parent, text="32×32", bg=PANEL, fg=TEXT, font=FONT_BOLD)
        self._size_label.pack(side="left", padx=(2, 8))

        # Resolution presets
        for name, w, h in self.RESOLUTIONS:
            if w == 0:
                ttk.Button(parent, text=name,
                           command=self._custom_size).pack(side="left", padx=1, pady=4)
            else:
                ttk.Button(parent, text=name,
                           command=lambda _w=w, _h=h: self._new_canvas(_w, _h)
                           ).pack(side="left", padx=1, pady=4)

    def _build_tool_panel(self, parent):
        panel = tk.Frame(parent, bg=PANEL, width=54)
        panel.pack(side="left", fill="y", padx=0)
        panel.pack_propagate(False)

        tk.Label(panel, text="Tools", bg=PANEL, fg=SUBTEXT,
                 font=FONT_UI, pady=4).pack()

        tool_icons = {
            "Pencil":     ("✏️", "Draw pixels"),
            "Eraser":     ("◻", "Erase pixels"),
            "Fill":       ("🪣", "Flood fill"),
            "Line":       ("╱", "Draw line"),
            "Rect":       ("▭", "Draw rectangle"),
            "Ellipse":    ("◯", "Draw ellipse"),
            "Eyedropper": ("💉", "Pick color"),
            "Select":     ("⬚", "Select region"),
        }

        self._tool_buttons = {}
        for tool_name, (icon, tip) in tool_icons.items():
            btn = tk.Button(panel, text=icon, font=("Segoe UI Emoji", 14),
                            bg=SURFACE if tool_name != "Pencil" else ACCENT,
                            fg=BG if tool_name == "Pencil" else TEXT,
                            width=3, height=1, relief="flat",
                            cursor="hand2",
                            command=lambda t=tool_name: self._set_tool(t))
            btn.pack(pady=2, padx=4)
            self._tool_buttons[tool_name] = btn
            self._tooltip(btn, tip)

    def _build_canvas_area(self, parent):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="both", expand=True, padx=4, pady=4)

        self.canvas = tk.Canvas(frame, bg="#2a2a3e",
                                 highlightthickness=1,
                                 highlightbackground=BORDER,
                                 cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>",   self._on_press)
        self.canvas.bind("<B1-Motion>",       self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>",   self._on_right_press)
        self.canvas.bind("<B3-Motion>",       self._on_right_drag)
        self.canvas.bind("<MouseWheel>",      self._on_wheel)
        self.canvas.bind("<Button-4>",        self._on_wheel)
        self.canvas.bind("<Button-5>",        self._on_wheel)
        self.canvas.bind("<Motion>",          self._on_hover)

        self._pos_label = tk.Label(frame, text="", bg=BG, fg=SUBTEXT, font=FONT_MONO, anchor="w")
        self._pos_label.pack(fill="x", padx=4)

    def _build_right_panel(self, parent):
        panel = tk.Frame(parent, bg=PANEL, width=220)
        panel.pack(side="right", fill="y", padx=0)
        panel.pack_propagate(False)

        # ── Color swatches ──
        col_frame = tk.LabelFrame(panel, text=" Colors ", bg=PANEL, fg=ACCENT,
                                   font=FONT_BOLD, labelanchor="n")
        col_frame.pack(fill="x", padx=6, pady=6)

        swatches = tk.Frame(col_frame, bg=PANEL)
        swatches.pack(padx=6, pady=6)

        # Secondary (behind)
        self._sec_swatch = tk.Label(swatches, bg=rgba_to_hex(self._secondary_color),
                                     width=3, height=2, relief="raised",
                                     cursor="hand2")
        self._sec_swatch.place(x=22, y=18)
        self._sec_swatch.bind("<Button-1>", self._pick_secondary)

        # Primary (front)
        self._pri_swatch = tk.Label(swatches, bg=rgba_to_hex(self._primary_color),
                                     width=3, height=2, relief="raised",
                                     cursor="hand2")
        self._pri_swatch.grid(row=0, column=0, padx=(0, 30), pady=(0, 16))
        self._pri_swatch.bind("<Button-1>", self._pick_primary)

        # Swap button
        swap_btn = tk.Label(swatches, text="⇄", bg=PANEL, fg=SUBTEXT,
                            font=FONT_BOLD, cursor="hand2")
        swap_btn.grid(row=0, column=1)
        swap_btn.bind("<Button-1>", self._swap_colors)

        # Alpha sliders
        alpha_frame = tk.Frame(col_frame, bg=PANEL)
        alpha_frame.pack(fill="x", padx=6, pady=(0, 4))
        tk.Label(alpha_frame, text="Alpha:", bg=PANEL, fg=SUBTEXT, font=FONT_UI).pack(side="left")
        self._alpha_var = tk.IntVar(value=255)
        alpha_slider = ttk.Scale(alpha_frame, from_=0, to=255,
                                  variable=self._alpha_var, orient="horizontal",
                                  command=lambda _: self._update_alpha())
        alpha_slider.pack(side="left", fill="x", expand=True, padx=4)
        self._alpha_lbl = tk.Label(alpha_frame, text="255", bg=PANEL, fg=TEXT,
                                    font=FONT_MONO, width=3)
        self._alpha_lbl.pack(side="left")

        # Hex input
        hex_frame = tk.Frame(col_frame, bg=PANEL)
        hex_frame.pack(fill="x", padx=6, pady=(0, 6))
        tk.Label(hex_frame, text="#", bg=PANEL, fg=SUBTEXT, font=FONT_MONO).pack(side="left")
        self._hex_var = tk.StringVar(value="000000")
        hex_e = ttk.Entry(hex_frame, textvariable=self._hex_var, width=8, font=FONT_MONO)
        hex_e.pack(side="left", padx=2)
        hex_e.bind("<Return>",    lambda _: self._apply_hex())
        hex_e.bind("<FocusOut>",  lambda _: self._apply_hex())

        # ── Palette ──
        pal_frame = tk.LabelFrame(panel, text=" Palette ", bg=PANEL, fg=ACCENT,
                                   font=FONT_BOLD, labelanchor="n")
        pal_frame.pack(fill="x", padx=6, pady=4)

        grid = tk.Frame(pal_frame, bg=PANEL)
        grid.pack(padx=4, pady=4)
        self._pal_buttons = []
        cols = 8
        for i, hex_c in enumerate(DEFAULT_PALETTE):
            btn = tk.Label(grid, bg=hex_c, width=2, height=1,
                           relief="flat", cursor="hand2")
            btn.grid(row=i // cols, column=i % cols, padx=1, pady=1)
            btn.bind("<Button-1>", lambda e, c=hex_c: self._set_primary_hex(c))
            btn.bind("<Button-3>", lambda e, c=hex_c: self._set_secondary_hex(c))
            self._pal_buttons.append(btn)

        # Custom color add button
        ttk.Button(pal_frame, text="＋ Add to Palette",
                   command=self._add_to_palette).pack(pady=4)

        # ── Layers ──
        lay_frame = tk.LabelFrame(panel, text=" Layers ", bg=PANEL, fg=ACCENT,
                                   font=FONT_BOLD, labelanchor="n")
        lay_frame.pack(fill="x", padx=6, pady=4)

        lay_btn_row = tk.Frame(lay_frame, bg=PANEL)
        lay_btn_row.pack(fill="x", padx=4, pady=2)
        ttk.Button(lay_btn_row, text="＋", width=3,
                   command=self._add_layer).pack(side="left", padx=2)
        ttk.Button(lay_btn_row, text="🗑", width=3,
                   command=self._delete_layer).pack(side="left", padx=2)
        ttk.Button(lay_btn_row, text="↑", width=3,
                   command=lambda: self._move_layer(-1)).pack(side="left", padx=2)
        ttk.Button(lay_btn_row, text="↓", width=3,
                   command=lambda: self._move_layer(1)).pack(side="left", padx=2)

        self._layer_listbox = tk.Listbox(lay_frame, height=4, bg=SURFACE,
                                          fg=TEXT, selectbackground=ACCENT,
                                          selectforeground=BG, font=FONT_UI,
                                          relief="flat", borderwidth=0)
        self._layer_listbox.pack(fill="x", padx=4, pady=4)
        self._layer_listbox.bind("<<ListboxSelect>>", self._on_layer_select)

        # ── Preview ──
        prev_frame = tk.LabelFrame(panel, text=" Preview ", bg=PANEL, fg=ACCENT,
                                    font=FONT_BOLD, labelanchor="n")
        prev_frame.pack(fill="x", padx=6, pady=4)
        self._preview_canvas = tk.Canvas(prev_frame, width=128, height=128,
                                          bg="#333344", highlightthickness=0)
        self._preview_canvas.pack(padx=8, pady=8)

    # ── Canvas creation ────────────────────────────────────────────────────
    def _new_canvas(self, w, h):
        self.canvas_w = w
        self.canvas_h = h
        self._layers = [{"name": "Layer 1", "visible": True,
                         "data": Image.new("RGBA", (w, h), (0, 0, 0, 0))}]
        self._current_layer = 0
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._saved_path = None
        self._size_label.config(text=f"{w}×{h}")

        # Auto-fit zoom
        max_dim = max(w, h)
        if max_dim <= 8:    self._set_zoom(48)
        elif max_dim <= 16: self._set_zoom(24)
        elif max_dim <= 32: self._set_zoom(14)
        elif max_dim <= 64: self._set_zoom(8)
        elif max_dim <= 128:self._set_zoom(5)
        else:               self._set_zoom(3)

        self._refresh_layer_list()
        self._render()

    def _custom_size(self):
        dlg = tk.Toplevel(self)
        dlg.title("Custom Canvas Size")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(dlg, text="Width:", bg=BG, fg=TEXT, font=FONT_UI).grid(row=0, column=0, padx=8, pady=4)
        tk.Label(dlg, text="Height:", bg=BG, fg=TEXT, font=FONT_UI).grid(row=1, column=0, padx=8, pady=4)
        w_var = tk.IntVar(value=64)
        h_var = tk.IntVar(value=64)
        ttk.Entry(dlg, textvariable=w_var, width=8).grid(row=0, column=1, padx=8, pady=4)
        ttk.Entry(dlg, textvariable=h_var, width=8).grid(row=1, column=1, padx=8, pady=4)

        def ok():
            try:
                w = max(1, min(1024, int(w_var.get())))
                h = max(1, min(1024, int(h_var.get())))
                dlg.destroy()
                self._new_canvas(w, h)
            except ValueError:
                pass
        ttk.Button(dlg, text="Create", command=ok).grid(row=2, column=0, columnspan=2, pady=8)
        dlg.wait_window()

    # ── Rendering ─────────────────────────────────────────────────────────
    def _render(self):
        c = self.canvas
        z = self.zoom
        cw = self.canvas_w
        ch = self.canvas_h

        img_w = cw * z
        img_h = ch * z

        # Composite all visible layers
        composite = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        for layer in self._layers:
            if layer["visible"]:
                composite = Image.alpha_composite(composite, layer["data"])

        # Scale up with NEAREST for crisp pixels
        scaled = composite.resize((img_w, img_h), Image.NEAREST)

        # Draw checkerboard background first
        checker = self._make_checker(img_w, img_h)
        checker.paste(scaled, (0, 0), scaled)

        self._tk_image = ImageTk.PhotoImage(checker)
        c.config(scrollregion=(0, 0, img_w, img_h))

        c.delete("all")
        c.create_image(0, 0, anchor="nw", image=self._tk_image)

        # Grid overlay
        if z >= 4:
            for x in range(0, img_w + 1, z):
                c.create_line(x, 0, x, img_h, fill="#ffffff22")
            for y in range(0, img_h + 1, z):
                c.create_line(0, y, img_w, y, fill="#ffffff22")

        # Current layer indicator
        if self._current_layer < len(self._layers):
            lname = self._layers[self._current_layer]["name"]
            c.create_text(4, img_h + 2, anchor="nw",
                         text=f"Layer: {lname}  |  {cw}×{ch}",
                         fill=SUBTEXT, font=FONT_MONO)

        # Update preview
        self._update_preview(composite)

    def _make_checker(self, w, h, size=8):
        img = Image.new("RGB", (w, h), (180, 180, 180))
        draw = ImageDraw.Draw(img)
        for y in range(0, h, size):
            for x in range(0, w, size):
                if (x // size + y // size) % 2:
                    draw.rectangle([x, y, x + size - 1, y + size - 1],
                                   fill=(140, 140, 140))
        return img.convert("RGBA")

    def _update_preview(self, composite):
        prev = composite.resize((128, 128), Image.NEAREST)
        checker = self._make_checker(128, 128, 8)
        checker.paste(prev, (0, 0), prev)
        self._prev_tk = ImageTk.PhotoImage(checker)
        self._preview_canvas.create_image(0, 0, anchor="nw", image=self._prev_tk)

    # ── Canvas event handling ──────────────────────────────────────────────
    def _canvas_to_pixel(self, cx, cy):
        px = int(cx / self.zoom)
        py = int(cy / self.zoom)
        return max(0, min(self.canvas_w - 1, px)), max(0, min(self.canvas_h - 1, py))

    def _on_press(self, event):
        self._drawing = True
        px, py = self._canvas_to_pixel(event.x, event.y)
        self._push_undo()
        tool = self._current_tool

        if tool == "Pencil":
            self._draw_pixel(px, py, self._primary_color)
            self._last_px = (px, py)
        elif tool == "Eraser":
            self._draw_pixel(px, py, (0, 0, 0, 0))
            self._last_px = (px, py)
        elif tool == "Fill":
            self._flood_fill(px, py, self._primary_color)
        elif tool == "Eyedropper":
            self._pick_color_at(px, py)
        elif tool in ("Line", "Rect", "Ellipse"):
            self._line_start = (px, py)
            self._rect_start = (px, py)
            self._ellipse_start = (px, py)

        self._render()

    def _on_drag(self, event):
        if not self._drawing:
            return
        px, py = self._canvas_to_pixel(event.x, event.y)
        tool = self._current_tool

        if tool == "Pencil":
            if self._last_px and self._last_px != (px, py):
                self._draw_line_pixels(self._last_px[0], self._last_px[1],
                                        px, py, self._primary_color)
            self._last_px = (px, py)
            self._render()
        elif tool == "Eraser":
            if self._last_px and self._last_px != (px, py):
                self._draw_line_pixels(self._last_px[0], self._last_px[1],
                                        px, py, (0, 0, 0, 0))
            self._last_px = (px, py)
            self._render()
        elif tool in ("Line", "Rect", "Ellipse"):
            # Show preview
            self._render_preview(px, py)

    def _on_release(self, event):
        if not self._drawing:
            return
        self._drawing = False
        px, py = self._canvas_to_pixel(event.x, event.y)
        tool = self._current_tool
        layer_img = self._layers[self._current_layer]["data"]
        draw = ImageDraw.Draw(layer_img)

        if tool == "Line" and self._line_start:
            x0, y0 = self._line_start
            draw.line([x0, y0, px, py], fill=self._primary_color, width=1)
            self._line_start = None
        elif tool == "Rect" and self._rect_start:
            x0, y0 = self._rect_start
            x1, y1 = px, py
            if x0 > x1: x0, x1 = x1, x0
            if y0 > y1: y0, y1 = y1, y0
            draw.rectangle([x0, y0, x1, y1], outline=self._primary_color)
            self._rect_start = None
        elif tool == "Ellipse" and self._ellipse_start:
            x0, y0 = self._ellipse_start
            x1, y1 = px, py
            if x0 > x1: x0, x1 = x1, x0
            if y0 > y1: y0, y1 = y1, y0
            draw.ellipse([x0, y0, x1, y1], outline=self._primary_color)
            self._ellipse_start = None

        self._last_px = None
        self._render()

    def _render_preview(self, cur_x, cur_y):
        """Render with a tool preview overlay."""
        self._render()
        z = self.zoom
        c = self.canvas
        tool = self._current_tool
        col = rgba_to_hex(self._primary_color)

        if tool == "Line" and self._line_start:
            x0, y0 = self._line_start
            c.create_line(x0 * z + z//2, y0 * z + z//2,
                          cur_x * z + z//2, cur_y * z + z//2,
                          fill=col, width=1, dash=(2, 2))
        elif tool in ("Rect",) and self._rect_start:
            x0, y0 = self._rect_start
            c.create_rectangle(x0 * z, y0 * z, (cur_x + 1) * z, (cur_y + 1) * z,
                               outline=col, dash=(2, 2))
        elif tool == "Ellipse" and self._ellipse_start:
            x0, y0 = self._ellipse_start
            c.create_oval(x0 * z, y0 * z, (cur_x + 1) * z, (cur_y + 1) * z,
                         outline=col, dash=(2, 2))

    def _on_right_press(self, event):
        px, py = self._canvas_to_pixel(event.x, event.y)
        self._push_undo()
        if self._current_tool in ("Pencil", "Line", "Rect", "Ellipse"):
            self._draw_pixel(px, py, self._secondary_color)
        elif self._current_tool == "Eraser":
            self._draw_pixel(px, py, (0, 0, 0, 0))
        elif self._current_tool == "Eyedropper":
            self._pick_color_at_secondary(px, py)
        self._last_px = (px, py)
        self._render()

    def _on_right_drag(self, event):
        if self._current_tool in ("Pencil",):
            px, py = self._canvas_to_pixel(event.x, event.y)
            if self._last_px and self._last_px != (px, py):
                self._draw_line_pixels(self._last_px[0], self._last_px[1],
                                        px, py, self._secondary_color)
            self._last_px = (px, py)
            self._render()

    def _on_wheel(self, event):
        delta = 0
        if event.num == 4: delta = 1
        elif event.num == 5: delta = -1
        else: delta = 1 if event.delta > 0 else -1
        self._set_zoom(self.zoom + delta * 2)

    def _on_hover(self, event):
        px, py = self._canvas_to_pixel(event.x, event.y)
        if 0 <= px < self.canvas_w and 0 <= py < self.canvas_h:
            layer = self._layers[self._current_layer]["data"]
            col = layer.getpixel((px, py))
            self._pos_label.config(
                text=f"  ({px}, {py})  rgba{col}")

    # ── Drawing primitives ─────────────────────────────────────────────────
    def _draw_pixel(self, px, py, color):
        if not (0 <= px < self.canvas_w and 0 <= py < self.canvas_h):
            return
        layer = self._layers[self._current_layer]["data"]
        layer.putpixel((px, py), color)

    def _draw_line_pixels(self, x0, y0, x1, y1, color):
        """Bresenham line between two pixels."""
        dx = abs(x1 - x0); dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self._draw_pixel(x0, y0, color)
            if x0 == x1 and y0 == y1: break
            e2 = 2 * err
            if e2 > -dy: err -= dy; x0 += sx
            if e2 < dx:  err += dx; y0 += sy

    def _flood_fill(self, px, py, new_color):
        layer = self._layers[self._current_layer]["data"]
        target = layer.getpixel((px, py))
        if target == new_color:
            return
        stack = [(px, py)]
        visited = set()
        while stack:
            x, y = stack.pop()
            if (x, y) in visited:
                continue
            if not (0 <= x < self.canvas_w and 0 <= y < self.canvas_h):
                continue
            if layer.getpixel((x, y)) != target:
                continue
            visited.add((x, y))
            layer.putpixel((x, y), new_color)
            stack.extend([(x+1,y),(x-1,y),(x,y+1),(x,y-1)])

    def _pick_color_at(self, px, py):
        composite = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0,0,0,0))
        for layer in self._layers:
            if layer["visible"]:
                composite = Image.alpha_composite(composite, layer["data"])
        col = composite.getpixel((px, py))
        self._set_primary_color(col)

    def _pick_color_at_secondary(self, px, py):
        composite = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0,0,0,0))
        for layer in self._layers:
            if layer["visible"]:
                composite = Image.alpha_composite(composite, layer["data"])
        col = composite.getpixel((px, py))
        self._set_secondary_color(col)

    # ── Color management ───────────────────────────────────────────────────
    def _set_primary_color(self, rgba):
        self._primary_color = tuple(rgba)
        self._pri_swatch.config(bg=rgba_to_hex(rgba))
        self._hex_var.set("{:02x}{:02x}{:02x}".format(rgba[0], rgba[1], rgba[2]))
        self._alpha_var.set(rgba[3] if len(rgba) > 3 else 255)
        self._alpha_lbl.config(text=str(self._alpha_var.get()))

    def _set_secondary_color(self, rgba):
        self._secondary_color = tuple(rgba)
        self._sec_swatch.config(bg=rgba_to_hex(rgba))

    def _set_primary_hex(self, hex_c):
        self._set_primary_color(hex_to_rgba(hex_c, self._alpha_var.get()))

    def _set_secondary_hex(self, hex_c):
        self._set_secondary_color(hex_to_rgba(hex_c))

    def _pick_primary(self, _event=None):
        result = colorchooser.askcolor(color=rgba_to_hex(self._primary_color), parent=self)
        if result[0]:
            r, g, b = int(result[0][0]), int(result[0][1]), int(result[0][2])
            self._set_primary_color((r, g, b, self._alpha_var.get()))

    def _pick_secondary(self, _event=None):
        result = colorchooser.askcolor(color=rgba_to_hex(self._secondary_color), parent=self)
        if result[0]:
            r, g, b = int(result[0][0]), int(result[0][1]), int(result[0][2])
            self._set_secondary_color((r, g, b, 255))

    def _swap_colors(self, _event=None):
        self._primary_color, self._secondary_color = self._secondary_color, self._primary_color
        self._pri_swatch.config(bg=rgba_to_hex(self._primary_color))
        self._sec_swatch.config(bg=rgba_to_hex(self._secondary_color))

    def _apply_hex(self):
        try:
            hex_val = self._hex_var.get().lstrip("#")
            if len(hex_val) == 6:
                rgba = hex_to_rgba(hex_val, self._alpha_var.get())
                self._set_primary_color(rgba)
        except Exception:
            pass

    def _update_alpha(self):
        a = self._alpha_var.get()
        self._alpha_lbl.config(text=str(a))
        r, g, b = self._primary_color[:3]
        self._primary_color = (r, g, b, a)

    def _add_to_palette(self):
        hex_c = rgba_to_hex(self._primary_color)
        DEFAULT_PALETTE.append(hex_c)
        # Rebuild palette (simple: just add one more button)
        # For simplicity, refresh is handled on next open

    # ── Layers ────────────────────────────────────────────────────────────
    def _refresh_layer_list(self):
        self._layer_listbox.delete(0, "end")
        for i, layer in reversed(list(enumerate(self._layers))):
            vis = "👁 " if layer["visible"] else "   "
            active = "►" if i == self._current_layer else " "
            self._layer_listbox.insert("end", f"{active} {vis}{layer['name']}")
        # Select current
        n = len(self._layers)
        idx = n - 1 - self._current_layer
        if 0 <= idx < n:
            self._layer_listbox.selection_set(idx)
            self._layer_listbox.see(idx)

    def _on_layer_select(self, _event=None):
        sel = self._layer_listbox.curselection()
        if sel:
            idx = len(self._layers) - 1 - sel[0]
            self._current_layer = max(0, min(len(self._layers) - 1, idx))
            self._refresh_layer_list()

    def _add_layer(self):
        n = len(self._layers) + 1
        self._layers.append({
            "name": f"Layer {n}",
            "visible": True,
            "data": Image.new("RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        })
        self._current_layer = len(self._layers) - 1
        self._refresh_layer_list()
        self._render()

    def _delete_layer(self):
        if len(self._layers) <= 1:
            messagebox.showwarning("Can't Delete", "Need at least one layer.", parent=self)
            return
        del self._layers[self._current_layer]
        self._current_layer = max(0, self._current_layer - 1)
        self._refresh_layer_list()
        self._render()

    def _move_layer(self, direction):
        i = self._current_layer
        j = i + direction
        if 0 <= j < len(self._layers):
            self._layers[i], self._layers[j] = self._layers[j], self._layers[i]
            self._current_layer = j
            self._refresh_layer_list()
            self._render()

    # ── Tools ──────────────────────────────────────────────────────────────
    def _set_tool(self, tool):
        self._current_tool = tool
        for name, btn in self._tool_buttons.items():
            btn.config(bg=ACCENT if name == tool else SURFACE,
                       fg=BG if name == tool else TEXT)

    # ── Zoom ──────────────────────────────────────────────────────────────
    def _set_zoom(self, z):
        self.zoom = max(1, min(64, z))
        self._zoom_label.config(text=f"{self.zoom}x")
        self._render()

    # ── Undo/Redo ─────────────────────────────────────────────────────────
    def _push_undo(self):
        snapshot = [{"name": l["name"], "visible": l["visible"],
                     "data": l["data"].copy()} for l in self._layers]
        self._undo_stack.append((snapshot, self._current_layer))
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _undo(self):
        if not self._undo_stack:
            return
        # Push current to redo
        snap = [{"name": l["name"], "visible": l["visible"],
                 "data": l["data"].copy()} for l in self._layers]
        self._redo_stack.append((snap, self._current_layer))
        layers, idx = self._undo_stack.pop()
        self._layers = layers
        self._current_layer = min(idx, len(self._layers) - 1)
        self._refresh_layer_list()
        self._render()

    def _redo(self):
        if not self._redo_stack:
            return
        snap = [{"name": l["name"], "visible": l["visible"],
                 "data": l["data"].copy()} for l in self._layers]
        self._undo_stack.append((snap, self._current_layer))
        layers, idx = self._redo_stack.pop()
        self._layers = layers
        self._current_layer = min(idx, len(self._layers) - 1)
        self._refresh_layer_list()
        self._render()

    # ── Image operations ──────────────────────────────────────────────────
    def _clear(self):
        self._push_undo()
        self._layers[self._current_layer]["data"] = Image.new(
            "RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        self._render()

    def _fill_all(self):
        self._push_undo()
        layer = self._layers[self._current_layer]["data"]
        draw = ImageDraw.Draw(layer)
        draw.rectangle([0, 0, self.canvas_w - 1, self.canvas_h - 1],
                        fill=self._primary_color)
        self._render()

    def _flip_h(self):
        self._push_undo()
        for layer in self._layers:
            layer["data"] = layer["data"].transpose(Image.FLIP_LEFT_RIGHT)
        self._render()

    def _flip_v(self):
        self._push_undo()
        for layer in self._layers:
            layer["data"] = layer["data"].transpose(Image.FLIP_TOP_BOTTOM)
        self._render()

    def _rotate(self, degrees):
        self._push_undo()
        method = Image.ROTATE_90 if degrees == 90 else Image.ROTATE_270
        for layer in self._layers:
            layer["data"] = layer["data"].transpose(method)
        self._render()

    # ── File I/O ──────────────────────────────────────────────────────────
    def _composite(self):
        composite = Image.new("RGBA", (self.canvas_w, self.canvas_h), (0, 0, 0, 0))
        for layer in self._layers:
            if layer["visible"]:
                composite = Image.alpha_composite(composite, layer["data"])
        return composite

    def _cmd_new(self):
        NewCanvasDialog(self)

    def _cmd_open(self):
        path = filedialog.askopenfilename(
            title="Open PNG",
            filetypes=[("PNG", "*.png"), ("Images", "*.png *.jpg *.bmp"), ("All", "*.*")],
            parent=self)
        if path:
            try:
                img = Image.open(path).convert("RGBA")
                self._new_canvas(img.width, img.height)
                self._layers[0]["data"] = img
                self._saved_path = path
                self.title(f"Sprite Editor — {os.path.basename(path)}")
                self._render()
            except Exception as e:
                messagebox.showerror("Error", f"Could not open:\n{e}", parent=self)

    def _cmd_save(self):
        if self._saved_path:
            self._composite().save(self._saved_path, "PNG")
            print(f"[SpriteEditor] Saved: {self._saved_path}")
        else:
            self._cmd_save_as()

    def _cmd_save_as(self):
        path = filedialog.asksaveasfilename(
            title="Save Sprite", defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("All", "*.*")],
            initialdir="assets/sprites",
            parent=self)
        if path:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            self._composite().save(path, "PNG")
            self._saved_path = path
            self.title(f"Sprite Editor — {os.path.basename(path)}")
            print(f"[SpriteEditor] Saved: {path}")

    # ── Tooltip helper ────────────────────────────────────────────────────
    def _tooltip(self, widget, text):
        tip = None
        def enter(_e):
            nonlocal tip
            x = widget.winfo_rootx() + 40
            y = widget.winfo_rooty()
            tip = tk.Toplevel(widget)
            tip.wm_overrideredirect(True)
            tip.wm_geometry(f"+{x}+{y}")
            tk.Label(tip, text=text, bg=SURFACE, fg=TEXT,
                     font=FONT_UI, relief="flat", padx=4, pady=2).pack()
        def leave(_e):
            nonlocal tip
            if tip:
                tip.destroy()
                tip = None
        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)


class NewCanvasDialog(tk.Toplevel):
    PRESETS = [("8×8", 8, 8), ("16×16", 16, 16), ("32×32", 32, 32),
               ("64×64", 64, 64), ("128×128", 128, 128), ("256×256", 256, 256)]

    def __init__(self, editor: SpriteEditorWindow):
        super().__init__(editor)
        self.editor = editor
        self.title("New Sprite")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()

        tk.Label(self, text="New Sprite Canvas", bg=BG, fg=ACCENT,
                 font=FONT_BOLD, pady=8).pack()

        tk.Label(self, text="Quick presets:", bg=BG, fg=SUBTEXT, font=FONT_UI).pack()
        grid = tk.Frame(self, bg=BG)
        grid.pack(pady=4)
        for i, (name, w, h) in enumerate(self.PRESETS):
            ttk.Button(grid, text=name, width=8,
                       command=lambda _w=w, _h=h: self._create(_w, _h)
                       ).grid(row=i//3, column=i%3, padx=4, pady=2)

        sep = ttk.Separator(self, orient="horizontal")
        sep.pack(fill="x", padx=8, pady=8)

        custom = tk.Frame(self, bg=BG)
        custom.pack(pady=4)
        tk.Label(custom, text="Custom:", bg=BG, fg=TEXT, font=FONT_UI).grid(row=0, column=0, padx=4)
        self._w = tk.IntVar(value=32)
        self._h = tk.IntVar(value=32)
        ttk.Entry(custom, textvariable=self._w, width=5).grid(row=0, column=1, padx=2)
        tk.Label(custom, text="×", bg=BG, fg=TEXT).grid(row=0, column=2)
        ttk.Entry(custom, textvariable=self._h, width=5).grid(row=0, column=3, padx=2)
        ttk.Button(custom, text="Create", command=lambda: self._create(self._w.get(), self._h.get())
                   ).grid(row=0, column=4, padx=4)

        ttk.Button(self, text="Cancel", command=self.destroy).pack(pady=8)

    def _create(self, w, h):
        self.destroy()
        self.editor._new_canvas(max(1, min(1024, w)), max(1, min(1024, h)))
