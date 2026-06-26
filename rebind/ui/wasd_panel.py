"""WASD Movement tab: arm/disarm, a rebindable toggle hotkey, plus a notice.

Pure wiring over an injected engine + port, mirroring the Hotkeys tab's
separation. No Win32 or geometry logic lives here. Movement is fully automatic
(hold-to-move); the only configurable item is which key arms/disarms it.
"""
from dataclasses import replace

import tkinter as tk

from rebind.assist import assist_config
from rebind.assist import assist_store
from rebind.assist import toggle_clash
from rebind import dik_table
from rebind.ui import theme

_STATUS_MS = 500  # how often the armed/detected labels refresh


class WasdPanel:
    def __init__(self, parent, engine, port, *, staged_provider=None,
                 store_path=None, game_running_provider=None):
        self.parent = parent
        self.engine = engine
        self.port = port
        self._after_id = None
        self._staged_provider = staged_provider or (lambda: {})
        self._store_path = store_path or assist_store.default_store_path()
        self._game_running_provider = game_running_provider or (lambda: False)
        self.last_clash = None

        outer, body = theme.glass_card(parent, "WASD Movement")
        outer.pack(fill="both", expand=True, padx=16, pady=12)
        self.body = body

        self.status = tk.Label(body, text="", bg=theme.GLASS_BG,
                               fg=theme.TEXT_MUTED, font=("Segoe UI Semibold", 10),
                               anchor="w", justify="left")
        self.status.pack(fill="x", pady=(0, 8))

        controls = tk.Frame(body, bg=theme.GLASS_BG)
        controls.pack(fill="x", pady=(0, 8))
        self.arm_button = theme.glass_button(controls, "Arm", self._toggle,
                                             theme.ACCENT_MINT)
        self.arm_button.pack(side="left")
        self.toggle_label = tk.Label(controls, text="", bg=theme.GLASS_BG,
                                     fg=theme.TEXT_MUTED, font=("Segoe UI", 9),
                                     anchor="w")
        self.toggle_label.pack(side="left", padx=12)
        self.change_button = theme.glass_button(controls, "Change toggle key",
                                                self._capture_toggle,
                                                theme.GLASS_BORDER)
        self.change_button.pack(side="left")

        tk.Label(body,
                 text="Hold W/A/S/D to walk; release to stop. Emulates live mouse "
                      "input - use at your own risk. Keys are not suppressed: "
                      "disarm before typing in chat.",
                 bg=theme.GLASS_BG, fg=theme.ACCENT_AMBER, font=("Segoe UI", 9),
                 anchor="w", justify="left", wraplength=520).pack(fill="x")

        self.warning = tk.Label(
            body,
            text="Heads up - movement may feel choppy or buggy. Angels Online "
                 "has no real keyboard movement: this works by rapidly faking "
                 "point-and-click mouse input toward the direction you hold, so "
                 "it is less smooth than native walking and can stutter near "
                 "obstacles, on terrain edges, or when the camera turns.",
            bg=theme.GLASS_BG, fg=theme.ACCENT_ROSE, font=("Segoe UI Semibold", 9),
            anchor="w", justify="left", wraplength=520)
        self.warning.pack(fill="x", pady=(8, 0))

        self._refresh_toggle_label()
        self._refresh_status()

    # ---- current toggle key ----
    def _current_vk(self):
        cfg = getattr(self.engine, "cfg", None)
        return getattr(cfg, "toggle_vk", assist_config.VK_HOME)

    def _refresh_toggle_label(self):
        label = dik_table.label_for_vk(self._current_vk())
        if self.last_clash:
            self.toggle_label.config(
                text=f"Toggle hotkey: {label}  -  {self.last_clash}",
                fg=theme.ACCENT_AMBER)
        else:
            self.toggle_label.config(text=f"Toggle hotkey: {label}",
                                     fg=theme.TEXT_MUTED)

    # ---- capture / apply ----
    def _capture_toggle(self):
        if self._game_running_provider():
            return
        dialog = tk.Toplevel(self.parent)
        dialog.title("Press a key")
        dialog.configure(bg=theme.APP_BG)
        dialog.resizable(False, False)
        dialog.transient(self.parent.winfo_toplevel())
        tk.Frame(dialog, bg=theme.ACCENT_CYAN, height=2).pack(fill="x")
        tk.Label(dialog, text="Press the new arm/disarm key", bg=theme.APP_BG,
                 fg=theme.TEXT_MAIN, font=("Segoe UI Semibold", 12),
                 padx=24).pack(pady=(18, 6))
        tk.Label(dialog, text="Esc cancels.", bg=theme.APP_BG,
                 fg=theme.TEXT_MUTED, font=("Segoe UI", 9), padx=24).pack(
            pady=(0, 14))

        def on_key(event):
            if event.keysym == "Escape":
                dialog.destroy()
                return
            # On Windows, a KeyPress event.keycode IS the Win32 virtual-key code.
            self._apply_captured_vk(event.keycode)
            dialog.destroy()

        dialog.bind("<KeyPress>", on_key)
        dialog.update_idletasks()
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        dialog.lift()
        dialog.focus_force()

    def _apply_captured_vk(self, vk):
        reason = toggle_clash.toggle_clash(vk, self._staged_provider())
        if reason:
            self.last_clash = reason
            self._refresh_toggle_label()
            return
        # Apply in-session even if persistence fails, so the key works now and
        # the capture dialog still closes; only the on-disk save is best-effort.
        try:
            assist_store.save_toggle_vk(self._store_path, vk)
            self.last_clash = None
        except OSError:
            self.last_clash = "could not save - applies this session only"
        self.engine.set_config(replace(self.engine.cfg, toggle_vk=vk))
        self._refresh_toggle_label()

    # ---- arm/disarm + periodic refresh ----
    def _toggle(self):
        self.engine.toggle()
        self._refresh_status()

    def _refresh_status(self):
        if not self.parent.winfo_exists():
            self._after_id = None
            return
        if self._after_id is not None:
            try:
                self.parent.after_cancel(self._after_id)
            except (tk.TclError, ValueError):
                pass
            self._after_id = None
        armed = self.engine.armed
        detected = self.port.game_rect() is not None
        self.arm_button.config(text="Disarm" if armed else "Arm")
        self.change_button.config(
            state="disabled" if self._game_running_provider() else "normal")
        if armed:
            text, color = "Armed", theme.ACCENT_MINT
        elif detected:
            text, color = "Disarmed", theme.ACCENT_CYAN
        else:
            text, color = "Disarmed", theme.ACCENT_ROSE
        detected_text = "game detected" if detected else "game not detected"
        self.status.config(text=f"{text}  -  {detected_text}", fg=color)
        if self.parent.winfo_exists():
            self._after_id = self.parent.after(_STATUS_MS, self._refresh_status)
