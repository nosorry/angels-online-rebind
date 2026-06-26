"""Resident WASD engine: a daemon poll loop that walks the character.

While armed and the game window is foreground, each tick polls the held WASD
keys, resolves them to a screen steer point via wasd_geometry, and parks the
cursor there with the left mouse button held, so the click-to-walk character
moves continuously toward it. Releasing all keys releases the button and the
character stops. All Win32 access is behind an injected `port`, so the engine
runs under fakes in tests; `sleep` is injected for the same reason.

Stuck-button safety: the held button MUST be released on every exit path
(disarm, not-foreground, no window, no direction, tick exception, stop). All of
those funnel through `_stop_moving`, and `port.release()` is idempotent. Only
the daemon thread touches the port; the UI button just flips `_armed`, and
`stop()` releases once after the thread has joined.
"""
import threading
import time

from rebind.assist import wasd_geometry as geo


class WasdEngine:
    def __init__(self, port, cfg, sleep=time.sleep, clock=time.monotonic):
        self._port = port
        self._cfg = cfg
        self._sleep = sleep
        self._clock = clock
        self._lock = threading.Lock()
        self._armed = False
        self._moving = False
        self._toggle_was_down = False
        self._hold_start = None     # monotonic time the current hold began (cap)
        self._thread = None
        self._stop = threading.Event()

    @property
    def armed(self):
        with self._lock:
            return self._armed

    @property
    def cfg(self):
        with self._lock:
            return self._cfg

    def set_config(self, cfg):
        with self._lock:
            self._cfg = cfg

    def toggle(self):
        """Flip armed (used by the UI button). Thread-safe. The actual button
        release on disarm happens on the next daemon tick via _stop_moving, so
        the UI thread never touches the port."""
        with self._lock:
            self._armed = not self._armed
        return self.armed

    def set_armed(self, value):
        with self._lock:
            self._armed = bool(value)

    def _stop_moving(self):
        """Stop walking and release the held button. Idempotent. Daemon-only.
        Clears the hold timer so the next walk starts a fresh cap window."""
        self._moving = False
        self._hold_start = None
        self._port.release()

    def tick(self):
        """One poll cycle. All side effects go through the injected port."""
        cfg = self.cfg
        down = self._port.toggle_down(cfg.toggle_vk)
        if down and not self._toggle_was_down:
            with self._lock:
                self._armed = not self._armed
        self._toggle_was_down = down

        if not self.armed or not self._port.game_foreground():
            self._stop_moving()
            return
        rect = self._port.game_rect()
        if rect is None:
            self._stop_moving()
            return
        held = self._port.directions_down()
        target = geo.resolve_target(rect, held, cfg)
        if target is None:
            self._stop_moving()
            return
        now = self._clock()
        if self._hold_start is None:
            self._hold_start = now
        self._port.steer(target[0], target[1])
        self._moving = True
        # Hard cap: never let a single continuous hold reach the client's ~2s
        # self-walk latch. Once past the cap, pulse (lift the button in place);
        # the next tick re-presses at the same steer point, so the character keeps
        # walking but the client's continuous-hold timer is reset.
        if (now - self._hold_start) * 1000.0 >= cfg.max_hold_ms:
            self._port.pulse()
            self._hold_start = None

    def _run(self):
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                # A failed Win32 call must never kill the loop, the UI, or leave
                # the button stuck down.
                try:
                    self._stop_moving()
                except Exception:
                    pass
            try:
                self._sleep(self.cfg.tick_ms / 1000.0)
            except Exception:
                # Nothing in the loop body may kill the daemon thread.
                pass

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=1.0)
        self._thread = None
        # Thread has joined (or was never started): safe to touch the port here
        # and guarantee the button is not left held.
        self._port.release()
