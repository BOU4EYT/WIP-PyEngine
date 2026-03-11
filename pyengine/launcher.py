#!/usr/bin/env python3
"""
PyEngine Launcher — start the editor.

Usage:
    python launcher.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def check_deps():
    missing = []
    try:
        import pygame
    except ImportError:
        missing.append("pygame")
    try:
        from PIL import Image
    except ImportError:
        missing.append("pillow")
    return missing


def main():
    missing = check_deps()
    if missing:
        print("=" * 55)
        print("PyEngine — Missing dependencies!")
        print("Please install them with:")
        print(f"    pip install {' '.join(missing)}")
        print("=" * 55)

        # Try to install automatically
        import subprocess
        print("\nAttempting auto-install...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install"] + missing)
            print("✓ Dependencies installed. Restarting...")
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except Exception as e:
            print(f"Auto-install failed: {e}")
            print("Please install manually, then run launcher.py again.")
            sys.exit(1)

    print("=" * 55)
    print("  PyEngine — 2D Game Engine")
    print("  Version 1.0.0")
    print("=" * 55)

    os.makedirs("scripts", exist_ok=True)
    os.makedirs("assets/sprites", exist_ok=True)
    os.makedirs("projects", exist_ok=True)

    from editor.main_editor import MainEditor
    app = MainEditor()
    app.run()


if __name__ == "__main__":
    main()
