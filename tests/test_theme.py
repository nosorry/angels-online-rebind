import tkinter as tk

import pytest

from rebind.ui import theme


def _root_or_skip():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    root.withdraw()
    return root


def test_palette_constants_are_hex():
    for value in (theme.APP_BG, theme.GLASS_BG, theme.ACCENT_CYAN, theme.TEXT_MAIN):
        assert value.startswith("#") and len(value) == 7


def test_glass_card_builds():
    root = _root_or_skip()
    outer, body = theme.glass_card(root, "Skill Bar")
    assert isinstance(outer, tk.Frame) and isinstance(body, tk.Frame)
    root.destroy()


def test_glass_button_builds():
    root = _root_or_skip()
    button = theme.glass_button(root, "Apply", lambda: None)
    assert isinstance(button, tk.Button)
    root.destroy()
