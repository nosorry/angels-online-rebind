from rebind.assist import wasd_geometry as geo
from rebind.assist import win32_input as wi


def test_vk_codes():
    assert wi.VK_W == 0x57
    assert wi.VK_A == 0x41
    assert wi.VK_S == 0x53
    assert wi.VK_D == 0x44


def test_vk_direction_map_covers_all_four():
    directions = {direction for _vk, direction in wi._VK_DIRECTION}
    assert directions == {geo.UP, geo.DOWN, geo.LEFT, geo.RIGHT}


def test_port_exposes_engine_interface():
    port = wi.Win32InputPort()
    for name in ("toggle_down", "directions_down", "game_rect",
                 "game_foreground", "steer", "release", "pulse"):
        assert callable(getattr(port, name))


def test_pulse_then_steer_repress_preserves_saved_cursor(monkeypatch):
    # pulse() lifts the held button without moving the cursor or forgetting the
    # user's original position, so the next steer() re-presses at the same steer
    # point and only the final release() restores the cursor.
    events = []
    calls = {"get": 0}

    def fake_get():
        calls["get"] += 1
        return (7, 9)

    monkeypatch.setattr(wi, "get_cursor", fake_get)
    monkeypatch.setattr(wi, "set_cursor", lambda x, y: events.append(("move", x, y)))
    monkeypatch.setattr(wi, "mouse_down", lambda: events.append(("down",)))
    monkeypatch.setattr(wi, "mouse_up", lambda: events.append(("up",)))

    port = wi.Win32InputPort()
    port.steer(100, 200)   # capture origin (7,9), move there, press
    port.pulse()           # lift; cursor stays, origin preserved
    port.steer(110, 210)   # re-press at the new steer point
    port.release()         # lift and restore the user's cursor

    assert events == [
        ("move", 100, 200), ("down",),
        ("up",),
        ("move", 110, 210), ("down",),
        ("up",), ("move", 7, 9),
    ]
    assert calls["get"] == 1          # origin captured exactly once
    assert port._pressed is False
    assert port._saved is None


def test_pulse_is_noop_when_not_pressed(monkeypatch):
    events = []
    monkeypatch.setattr(wi, "mouse_up", lambda: events.append("up"))
    port = wi.Win32InputPort()
    port.pulse()
    assert events == []
    assert port._pressed is False
