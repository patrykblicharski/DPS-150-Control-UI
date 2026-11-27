"""Build a single-file executable with PyInstaller.

    python build_exe.py            # → dist/DPS150-Control(.exe)

Used both locally and by the GitHub Actions release workflow.
"""
import os
import subprocess
import sys

from dps150 import __version__

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "DPS150-Control"


def main() -> int:
    sep = os.pathsep  # PyInstaller --add-data separator (";" on Windows, ":" elsewhere)
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", NAME,
        "--icon", os.path.join(ROOT, "assets", "icon.ico"),
        "--add-data", f"{os.path.join(ROOT, 'assets')}{sep}assets",
        # Qt modules the app never uses – keeps the binary smaller
        "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets",
        "--exclude-module", "PySide6.Qt3DCore",
        "--exclude-module", "PySide6.QtQuick",
        "--exclude-module", "PySide6.QtQml",
        "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtPdf",
        "--exclude-module", "tkinter",
        "--exclude-module", "matplotlib",
        os.path.join(ROOT, "main.py"),
    ]
    print(f"Building {NAME} {__version__} …")
    return subprocess.call(args, cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
