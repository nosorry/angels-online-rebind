"""Persist the WASD arm/disarm toggle key (a Windows VK) to assist.json.

assist.json is local runtime state (gitignored). Only the toggle VK is stored
today; save_toggle_vk merges into any existing dict so future keys survive. Load
is defensive: a missing file, malformed JSON, an absent/non-int/out-of-range
value all fall back to the default (Home).
"""
import json
import os
import sys

from rebind.assist.assist_config import VK_HOME


def default_store_path():
    """assist.json next to the executable when frozen (PyInstaller onefile),
    else next to the repo root in a dev checkout."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    return os.path.join(base, "assist.json")


def load_toggle_vk(path, default=VK_HOME):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        vk = data["toggle_vk"]
    except (OSError, ValueError, KeyError, TypeError):
        return default
    if isinstance(vk, int) and not isinstance(vk, bool) and 0 < vk <= 0xFF:
        return vk
    return default


def save_toggle_vk(path, vk):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["toggle_vk"] = int(vk)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
