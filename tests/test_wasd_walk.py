import time

from rebind.assist import wasd_geometry as geo
from rebind.assist.assist_config import WasdConfig
from rebind.assist.wasd_walk import WasdEngine


class FakePort:
    """Stand-in for Win32InputPort: records steers/releases, scriptable inputs.

    `pressed` mirrors the real port's held-button state so tests can assert the
    button is never left stuck down."""

    def __init__(self, rect=(0, 0, 800, 600), foreground=True):
        self.toggle = False
        self.directions = set()
        self.rect = rect
        self.foreground = foreground
        self.steers = []
        self.release_calls = 0
        self.pulse_calls = 0
        self.pressed = False

    def toggle_down(self, vk):
        return self.toggle

    def directions_down(self):
        return set(self.directions)

    def game_rect(self):
        return self.rect

    def game_foreground(self):
        return self.foreground

    def steer(self, x, y):
        self.steers.append((x, y))
        self.pressed = True

    def release(self):
        self.release_calls += 1
        self.pressed = False

    def pulse(self):
        # Mirror the real port: lift the button in place; a later steer re-presses.
        self.pulse_calls += 1
        self.pressed = False


class FakeClock:
    """Manually advanced monotonic clock so cap timing is deterministic."""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def _engine(port, **cfg):
    return WasdEngine(port, WasdConfig(**cfg))


def test_starts_disarmed():
    assert _engine(FakePort()).armed is False


def test_toggle_edge_arms_then_disarms():
    port = FakePort()
    eng = _engine(port)
    port.toggle = True
    eng.tick()
    assert eng.armed is True
    eng.tick()                 # key still held -> no new edge
    assert eng.armed is True
    port.toggle = False
    eng.tick()
    port.toggle = True
    eng.tick()                 # second press edge -> disarm
    assert eng.armed is False


def test_disarmed_never_steers():
    port = FakePort()
    port.directions = {geo.UP}
    _engine(port).tick()
    assert port.steers == []


def test_not_foreground_never_steers():
    port = FakePort(foreground=False)
    port.directions = {geo.UP}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    assert port.steers == []


def test_no_window_never_steers():
    port = FakePort()
    port.rect = None
    port.directions = {geo.UP}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    assert port.steers == []


def test_armed_held_key_steers_offset():
    port = FakePort(rect=(0, 0, 800, 600))  # centre x=400, y=300
    port.directions = {geo.DOWN}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    cfg = eng.cfg
    assert port.steers == [(400, 300 + cfg.center_y_bias + cfg.reach)]
    assert port.pressed is True


def test_diagonal_steers_summed_offset():
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.DOWN, geo.RIGHT}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    cfg = eng.cfg
    h = round(cfg.reach * cfg.hv_ratio)
    assert port.steers == [(400 + h, 300 + cfg.center_y_bias + cfg.reach)]


def test_releasing_keys_releases_button():
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()                 # moving: button held
    assert port.pressed is True
    steers_while_moving = len(port.steers)
    port.directions = set()
    eng.tick()                 # release all keys -> stop
    assert port.pressed is False
    assert port.release_calls >= 1
    assert len(port.steers) == steers_while_moving  # no extra steer on stop


def test_direction_change_keeps_button_held():
    # The whole point of hold-to-move: changing direction must NOT release and
    # re-press (that caused the freeze in the old point-click model).
    port = FakePort(rect=(0, 0, 800, 600))
    eng = _engine(port)
    eng.set_armed(True)
    for direction in (geo.UP, geo.DOWN, geo.LEFT, geo.RIGHT):
        port.directions = {direction}
        eng.tick()
    assert port.release_calls == 0
    assert port.pressed is True
    assert len(port.steers) == 4


def test_not_foreground_releases_held_button():
    # Stuck-button safety: losing foreground while walking must release.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    assert port.pressed is True
    port.foreground = False
    eng.tick()
    assert port.pressed is False


def test_disarming_releases_held_button():
    # Pressing the hotkey to disarm mid-walk must release on the same tick.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    assert port.pressed is True
    port.toggle = True         # hotkey edge -> disarm
    eng.tick()
    assert eng.armed is False
    assert port.pressed is False


def test_idle_when_no_keys_held():
    port = FakePort()
    eng = _engine(port)
    eng.set_armed(True)
    eng.tick()
    assert port.steers == []
    assert port.pressed is False


def test_toggle_method_flips_armed():
    eng = _engine(FakePort())
    assert eng.toggle() is True
    assert eng.armed is True
    assert eng.toggle() is False
    assert eng.armed is False


def test_set_config_swaps_cfg():
    eng = _engine(FakePort())
    eng.set_config(WasdConfig(reach=70))
    assert eng.cfg.reach == 70


def test_start_then_stop_runs_and_joins():
    port = FakePort()
    eng = WasdEngine(port, WasdConfig(), sleep=lambda _s: time.sleep(0.001))
    eng.start()
    assert eng._thread is not None and eng._thread.is_alive()
    eng.stop()
    assert eng._thread is None


def test_stop_releases_held_button():
    # If the loop is mid-walk when we stop, the button must come up after join.
    port = FakePort()
    port.directions = {geo.UP}
    eng = WasdEngine(port, WasdConfig(), sleep=lambda _s: time.sleep(0.001))
    eng.set_armed(True)
    eng.start()
    for _ in range(200):       # spin until the loop has pressed at least once
        if port.pressed:
            break
        time.sleep(0.001)
    eng.stop()
    assert port.pressed is False
    assert eng._thread is None


def test_run_loop_survives_tick_exception():
    class BoomPort(FakePort):
        def toggle_down(self, vk):
            raise RuntimeError("simulated Win32 failure")

    port = BoomPort()
    eng = WasdEngine(port, WasdConfig())
    ticks = {"n": 0}

    def fake_sleep(_seconds):
        ticks["n"] += 1
        if ticks["n"] >= 3:
            eng._stop.set()

    eng._sleep = fake_sleep
    eng._run()  # must return cleanly even though every tick raises
    assert ticks["n"] == 3


def test_no_pulse_while_under_hold_cap():
    # Walking for less than the cap must never pulse - holding is the whole point.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    clock = FakeClock()
    eng = WasdEngine(port, WasdConfig(), clock=clock)
    eng.set_armed(True)
    eng.tick()                 # t=0: press, start hold window
    clock.advance(1.0)
    eng.tick()                 # t=1.0s: still under 1.8s cap
    assert port.pulse_calls == 0
    assert port.pressed is True


def test_hold_cap_pulses_before_latch_then_represses():
    # Crossing the cap pulses the button (so the client never sees a >2s hold),
    # and the next tick re-presses so the character keeps walking.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    clock = FakeClock()
    eng = WasdEngine(port, WasdConfig(), clock=clock)
    eng.set_armed(True)
    eng.tick()                 # t=0: press
    clock.advance(1.0)
    eng.tick()                 # t=1.0s: no pulse yet
    assert port.pulse_calls == 0
    clock.advance(0.85)
    eng.tick()                 # t=1.85s >= 1.8s cap: pulse, button lifted
    assert port.pulse_calls == 1
    assert port.pressed is False
    eng.tick()                 # next tick re-presses at the steer point
    assert port.pressed is True
    assert port.pulse_calls == 1


def test_hold_window_resets_after_each_pulse():
    # After a pulse the timer restarts, so pulses recur about one cap apart - not
    # every tick once the first cap is exceeded.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    clock = FakeClock()
    eng = WasdEngine(port, WasdConfig(), clock=clock)
    eng.set_armed(True)
    eng.tick()                 # t=0
    clock.advance(1.85)
    eng.tick()                 # t=1.85: first pulse
    eng.tick()                 # re-press, fresh window starts at t=1.85
    assert port.pulse_calls == 1
    clock.advance(1.0)
    eng.tick()                 # t=2.85: only 1.0s into the new window -> no pulse
    assert port.pulse_calls == 1
    clock.advance(0.85)
    eng.tick()                 # t=3.70: 1.85s into the window -> second pulse
    assert port.pulse_calls == 2


def test_stop_moving_resets_hold_window():
    # Releasing keys (or any stop) must reset the hold timer, so a fresh walk
    # starts a brand-new cap window rather than pulsing immediately.
    port = FakePort(rect=(0, 0, 800, 600))
    port.directions = {geo.UP}
    clock = FakeClock()
    eng = WasdEngine(port, WasdConfig(), clock=clock)
    eng.set_armed(True)
    eng.tick()                 # t=0: press
    clock.advance(1.5)
    port.directions = set()
    eng.tick()                 # stop (resets window)
    clock.advance(1.5)
    port.directions = {geo.UP}
    eng.tick()                 # new walk at t=3.0; window started now, not at t=0
    assert port.pulse_calls == 0
    assert port.pressed is True
