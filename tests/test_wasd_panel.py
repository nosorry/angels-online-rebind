import tkinter as tk

import pytest

from rebind.ui import wasd_panel as wp
from rebind.ui import theme
from rebind.assist.assist_config import WasdConfig, VK_HOME
from rebind.assist import assist_store


def _root_or_skip():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    root.withdraw()
    return root


class FakeEngine:
    def __init__(self):
        self._armed = False

    @property
    def armed(self):
        return self._armed

    def toggle(self):
        self._armed = not self._armed
        return self._armed


class FakePort:
    def __init__(self, detected=True):
        self.detected = detected

    def game_rect(self):
        return (0, 0, 800, 600) if self.detected else None


class CfgEngine:
    """Engine fake that carries a WasdConfig and records set_config calls."""
    def __init__(self, vk=VK_HOME):
        self._cfg = WasdConfig(toggle_vk=vk)
        self._armed = False
        self.set_calls = []

    @property
    def armed(self):
        return self._armed

    def toggle(self):
        self._armed = not self._armed
        return self._armed

    @property
    def cfg(self):
        return self._cfg

    def set_config(self, cfg):
        self._cfg = cfg
        self.set_calls.append(cfg)


def test_panel_builds_and_shows_disarmed():
    root = _root_or_skip()
    panel = wp.WasdPanel(root, FakeEngine(), FakePort())
    assert "Disarmed" in panel.status["text"]
    assert panel.arm_button["text"] == "Arm"
    root.destroy()


def test_shows_red_choppy_warning():
    # The WASD tab must carry a red (not amber) caveat that movement can be
    # choppy/buggy, and say why - it fakes point-and-click mouse input rather
    # than using native keyboard movement (the game has none).
    root = _root_or_skip()
    panel = wp.WasdPanel(root, FakeEngine(), FakePort())
    assert str(panel.warning["fg"]) == theme.ACCENT_ROSE
    text = panel.warning["text"].lower()
    assert "choppy" in text or "buggy" in text
    assert "mouse" in text  # explains the why
    root.destroy()


def test_arm_button_toggles_engine():
    root = _root_or_skip()
    engine = FakeEngine()
    panel = wp.WasdPanel(root, engine, FakePort())
    panel._toggle()
    assert engine.armed is True
    assert panel.arm_button["text"] == "Disarm"
    assert "Armed" in panel.status["text"]
    root.destroy()


def test_status_shows_game_not_detected():
    root = _root_or_skip()
    panel = wp.WasdPanel(root, FakeEngine(), FakePort(detected=False))
    assert "not detected" in panel.status["text"]
    root.destroy()


def test_refresh_survives_destroyed_parent():
    # When the panel lives in a notebook tab that gets torn down, a queued
    # 500ms tick must bail cleanly instead of configuring dead widgets.
    root = _root_or_skip()
    frame = tk.Frame(root)
    panel = wp.WasdPanel(frame, FakeEngine(), FakePort())
    frame.destroy()
    panel._refresh_status()  # simulates the pending tick firing post-destroy
    assert panel._after_id is None
    root.destroy()


def test_status_reflects_external_arm():
    # The Home hotkey flips armed on the engine thread; the periodic refresh
    # must pick that up without any button press.
    root = _root_or_skip()
    engine = FakeEngine()
    panel = wp.WasdPanel(root, engine, FakePort())
    engine._armed = True
    panel._refresh_status()
    assert panel.arm_button["text"] == "Disarm"
    assert "Armed" in panel.status["text"]
    root.destroy()


def test_toggle_label_shows_current_key():
    root = _root_or_skip()
    panel = wp.WasdPanel(root, CfgEngine(vk=VK_HOME), FakePort())
    assert "Home" in panel.toggle_label["text"]
    root.destroy()


def test_apply_clean_toggle_key_persists_and_sets_config(tmp_path):
    root = _root_or_skip()
    engine = CfgEngine(vk=VK_HOME)
    store_path = str(tmp_path / "assist.json")
    panel = wp.WasdPanel(root, engine, FakePort(),
                         staged_provider=lambda: {"skill_1": 0x3B},
                         store_path=store_path)
    panel._apply_captured_vk(0x47)  # VK 'G' - free
    assert engine.cfg.toggle_vk == 0x47
    assert engine.set_calls and engine.set_calls[-1].toggle_vk == 0x47
    assert assist_store.load_toggle_vk(store_path) == 0x47
    assert "G" in panel.toggle_label["text"]
    assert panel.last_clash is None
    root.destroy()


def test_apply_clashing_toggle_key_is_rejected(tmp_path):
    root = _root_or_skip()
    engine = CfgEngine(vk=VK_HOME)
    store_path = str(tmp_path / "assist.json")
    # Stage a game hotkey on DIK G so VK 'G' clashes.
    panel = wp.WasdPanel(root, engine, FakePort(),
                         staged_provider=lambda: {"menu_bag": 0x22},  # DIK G
                         store_path=store_path)
    panel._apply_captured_vk(0x47)  # VK 'G'
    assert engine.cfg.toggle_vk == VK_HOME       # unchanged
    assert engine.set_calls == []                # no set_config
    assert assist_store.load_toggle_vk(store_path) == VK_HOME  # nothing written
    assert panel.last_clash is not None
    root.destroy()


def test_movement_key_toggle_is_rejected(tmp_path):
    root = _root_or_skip()
    engine = CfgEngine(vk=VK_HOME)
    store_path = str(tmp_path / "assist.json")
    panel = wp.WasdPanel(root, engine, FakePort(),
                         staged_provider=lambda: {},
                         store_path=store_path)
    panel._apply_captured_vk(0x57)  # VK 'W'
    assert engine.cfg.toggle_vk == VK_HOME
    assert panel.last_clash is not None
    root.destroy()


def test_apply_survives_save_failure_applies_in_session_and_warns(tmp_path):
    # If assist.json can't be written (read-only dir, disk full), the key must
    # still take effect for this session and the user must see a warning -
    # never an uncaught exception that leaves the capture dialog stuck open.
    root = _root_or_skip()
    engine = CfgEngine(vk=VK_HOME)
    # Parent dir does not exist, so save_toggle_vk's write raises OSError.
    store_path = str(tmp_path / "no_such_dir" / "assist.json")
    panel = wp.WasdPanel(root, engine, FakePort(),
                         staged_provider=lambda: {},
                         store_path=store_path)
    panel._apply_captured_vk(0x47)  # VK 'G' - free, but the write will fail
    assert engine.cfg.toggle_vk == 0x47          # applied in-session
    assert engine.set_calls and engine.set_calls[-1].toggle_vk == 0x47
    assert panel.last_clash is not None          # warning surfaced
    assert "G" in panel.toggle_label["text"]
    root.destroy()
