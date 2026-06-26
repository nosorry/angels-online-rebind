"""PyInstaller entry point for Angels Online Rebind.

Kept at the repo root so the build is `pyinstaller main.py`. All real code
lives in the `rebind` package; this only starts the UI.
"""
from rebind.ui.app import main

if __name__ == "__main__":
    main()
