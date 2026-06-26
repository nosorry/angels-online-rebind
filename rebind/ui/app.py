"""Main window for Angels Online Rebind (Patcher).

Wiring only: decisions are delegated to the backend modules.
"""
import os
import tkinter as tk
from tkinter import filedialog

from rebind import binding_map as bm
from rebind import capture
from rebind import client_file as cf
from rebind import conflict
from rebind import dik_table
from rebind import paths
from rebind.ui import theme

WINDOW_TITLE = "Angels Online Rebind"
GAME_POLL_MS = 1500  # how often we re-check whether the game is running
DISCORD_USERNAME = "no.sorry"  # contact for bug reports / missing hotkeys


def _apply_window_icon(root):
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    ico = os.path.join(repo_root, "angel.ico")
    try:
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except tk.TclError:
        pass


class RebindApp:
    def __init__(self, root, parent=None):
        self.root = root
        self.host = parent if parent is not None else root
        self.path = paths.find_angel_dat() or paths.default_angel_dat()
        self.verify_result = None
        self.contexts = bm.context_map()  # action_id -> "skill" / "menu"
        self.original = {}            # action_id -> dik currently on disk
        self.staged = {}              # action_id -> dik being edited
        self.row_value_labels = {}    # action_id -> tk.Label
        self.rebind_buttons = []      # per-row Rebind buttons (rebuilt each render)
        self.tweak_state = {}         # tweak_id -> "on" / "off" / "unknown"
        self.tweak_vars = {}          # tweak_id -> tk.BooleanVar
        self.tweak_checkboxes = []    # list of (Checkbutton, tweak_id)
        self.apply_button = None
        self.restore_button = None
        self.game_running = False

        if self.host is root:
            root.title(WINDOW_TITLE)
            root.configure(bg=theme.APP_BG)
            root.geometry("640x780")
            _apply_window_icon(root)
        self._build_header()
        self._build_banner()
        self._build_scroll_body()
        self._build_footer()
        self.reload()
        self._refresh_game_state()

    def _build_header(self):
        header = tk.Frame(self.host, bg=theme.APP_BG_ALT)
        header.pack(fill="x")
        self.header = header
        tk.Label(header, text=WINDOW_TITLE, bg=theme.APP_BG_ALT, fg=theme.TEXT_MAIN,
                 font=("Segoe UI Semibold", 16), anchor="w").pack(
            fill="x", padx=16, pady=(12, 0))
        tk.Label(header, text="Remap the game's locked hotkeys, then close and play.",
                 bg=theme.APP_BG_ALT, fg=theme.TEXT_MUTED, font=("Segoe UI", 9),
                 anchor="w").pack(fill="x", padx=16, pady=(0, 6))
        self.chip = tk.Label(header, text="", bg=theme.APP_BG_ALT,
                             font=("Segoe UI Semibold", 9), anchor="w")
        self.chip.pack(fill="x", padx=16, pady=(0, 10))
        theme.add_tooltip(
            self.chip,
            "Green: pristine client. Cyan: already rebinded. Rose: this isn't the "
            "client this tool knows - use Browse angel.dat to point at the right file.")

    def _build_banner(self):
        # A full-width warning strip, shown only when something needs attention
        # (e.g. the game is running). Packed/unpacked on demand by _set_banner.
        self.banner = tk.Label(self.host, text="", bg=theme.ACCENT_ROSE,
                               fg=theme.APP_BG, font=("Segoe UI Semibold", 10),
                               anchor="w", justify="left", wraplength=600,
                               padx=16, pady=8)

    def _set_banner(self, text):
        if text:
            self.banner.config(text=text)
            self.banner.pack(fill="x", after=self.header)
        else:
            self.banner.pack_forget()

    def _build_scroll_body(self):
        container = tk.Frame(self.host, bg=theme.APP_BG)
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, bg=theme.APP_BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self.body = tk.Frame(canvas, bg=theme.APP_BG)
        self.body.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=self.body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.scroll_canvas = canvas

        # Wheel scrolling. The inner frame is packed full of child widgets, so
        # binding <Enter>/<Leave> on the canvas is unreliable (moving onto a
        # child fires <Leave>). Bind globally and gate on whether this canvas is
        # actually visible, so the wheel only scrolls the list while its tab is
        # shown and never touches the hidden tab.
        def _on_mousewheel(event):
            try:
                if canvas.winfo_ismapped():
                    canvas.yview_scroll(int(-event.delta / 120), "units")
            except tk.TclError:
                pass

        canvas.bind_all("<MouseWheel>", _on_mousewheel)

    def _build_footer(self):
        footer = tk.Frame(self.host, bg=theme.APP_BG_ALT)
        footer.pack(fill="x", side="bottom")
        self.status = tk.Label(footer, text="", bg=theme.APP_BG_ALT,
                               fg=theme.TEXT_MUTED, font=("Segoe UI", 9), anchor="w",
                               justify="left", wraplength=600)
        self.status.pack(fill="x", padx=16, pady=(8, 4))
        row = tk.Frame(footer, bg=theme.APP_BG_ALT)
        row.pack(fill="x", padx=16, pady=(0, 12))
        self.apply_button = theme.glass_button(row, "Apply changes", self.on_apply,
                                               theme.ACCENT_MINT)
        self.apply_button.pack(side="right")
        self.restore_button = theme.glass_button(row, "Restore backup", self.on_restore,
                                                 theme.GLASS_BORDER)
        self.restore_button.pack(side="right", padx=(0, 8))
        browse = theme.glass_button(row, "Browse angel.dat", self.on_browse,
                                    theme.GLASS_BORDER)
        browse.pack(side="right", padx=(0, 8))
        self.discord_button = theme.discord_button(
            row, f"Discord: {DISCORD_USERNAME}", self._copy_discord)
        self.discord_button.pack(side="left")
        theme.add_tooltip(
            self.discord_button,
            "Found a bug, or a missing / incorrect hotkey? Click to copy my "
            "Discord username and message me.")
        theme.add_tooltip(self.apply_button,
                          "Back up angel.dat, write your new keys, then re-verify. "
                          "The game must be closed.")
        theme.add_tooltip(self.restore_button,
                          "Put a previous .bak backup back in place. The game must "
                          "be closed.")
        theme.add_tooltip(browse,
                          "Locate angel.dat if it isn't in the default install folder.")

    def _copy_discord(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(DISCORD_USERNAME)
        except tk.TclError:
            return
        self.status.config(
            text=f"Copied Discord username '{DISCORD_USERNAME}' to the clipboard "
                 "- message me about any bug or missing hotkey.")

    # ---- data / rendering ----
    def reload(self):
        if os.path.exists(self.path):
            try:
                self.verify_result = cf.verify(self.path, bm.FINGERPRINT)
            except OSError as exc:
                self.verify_result = cf.VerifyResult(
                    cf.MISMATCH, f"Could not read the client ({exc}).")
        else:
            self.verify_result = cf.VerifyResult(cf.MISMATCH, "File not found.")
        if self.verify_result.patchable:
            try:
                self.original = cf.read_current_bindings(self.path, bm.ACTIONS)
            except OSError:
                self.original = {a.id: a.default_dik for a in bm.ACTIONS if a.offsets}
                self.verify_result = cf.VerifyResult(
                    cf.MISMATCH, "The client is locked - is the game running?")
        else:
            self.original = {a.id: a.default_dik for a in bm.ACTIONS if a.offsets}
        self.staged = dict(self.original)
        self._read_tweak_states()
        self._render_chip()
        self._render_rows()
        self._render_status_default()

    def _read_tweak_states(self):
        self.tweak_state = {}
        for tweak in bm.TWEAKS:
            try:
                self.tweak_state[tweak.id] = cf.read_tweak_state(self.path, tweak)
            except OSError:
                self.tweak_state[tweak.id] = "unknown"

    def _render_chip(self):
        status = self.verify_result.status
        if status == cf.FACTORY:
            text, color = "● Client verified (pristine)", theme.ACCENT_MINT
        elif status == cf.PATCHED_KNOWN:
            text, color = "● Client verified (already patched)", theme.ACCENT_CYAN
        else:
            text, color = "● Unrecognised client - patching disabled", theme.ACCENT_ROSE
        self.chip.config(text=f"{text}   {self.path}", fg=color)

    def _render_rows(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.row_value_labels = {}
        self.rebind_buttons = []
        # Chat fix first: enabling it can be required for rebinds/WASD to work,
        # so it sits at the very top of the scroll body, above the hotkey groups.
        self._render_tweaks(self.body)
        for group in bm.MENU_GROUPS:
            actions = [a for a in bm.ACTIONS if a.group == group]
            if not actions:
                continue
            outer, body = theme.glass_card(self.body, group)
            outer.pack(fill="x", padx=16, pady=5)
            for action in actions:
                self._render_row(body, action)
        self._highlight_conflicts()
        self._apply_button_states()

    def _value_text(self, action, dik):
        key = dik_table.label_for_dik(dik)
        if action.modifier:
            return f"{action.modifier} + {key}"
        return key

    def _render_row(self, parent, action):
        row = tk.Frame(parent, bg=theme.GLASS_BG)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=action.display, bg=theme.GLASS_BG, fg=theme.TEXT_MAIN,
                 font=("Segoe UI", 10), anchor="w", width=26,
                 justify="left").pack(side="left")
        dik = self.staged.get(action.id, action.default_dik)
        value = tk.Label(row, text=self._value_text(action, dik),
                         bg=theme.GLASS_BG_ALT,
                         fg=theme.ACCENT_CYAN if action.rebindable else theme.TEXT_MUTED,
                         font=("Segoe UI Semibold", 10), width=16)
        value.pack(side="left", padx=8)
        self.row_value_labels[action.id] = value
        if action.rebindable:
            button = theme.glass_button(row, "Rebind",
                                        lambda a=action: self.capture_key(a),
                                        padx=8, pady=3, font=("Segoe UI Semibold", 9))
            button.pack(side="right")
            self.rebind_buttons.append(button)
            theme.add_tooltip(button,
                              f"Click, then press the key you want for {action.display}.")
        else:
            tk.Label(row, text="read-only", bg=theme.GLASS_BG, fg=theme.TEXT_MUTED,
                     font=("Segoe UI", 8), anchor="e").pack(side="right", padx=6)

    def _render_tweaks(self, parent):
        self.tweak_vars = {}
        self.tweak_checkboxes = []
        if not bm.TWEAKS:
            return
        outer, body = theme.glass_card(parent, "Chat")
        outer.pack(fill="x", padx=16, pady=5)
        tk.Label(body,
                 text="Turn this on so your rebinds and WASD movement work. "
                      "Why: by default the game's chat box quietly grabs every "
                      "keystroke, so your hotkeys (and held W/A/S/D) get typed "
                      "into chat instead of acting in-game. How the fix works: "
                      "the chat box accepts typing only while your mouse is "
                      "hovering over it - the rest of the time your keys act "
                      "in-game. So to chat: hover the mouse over the chat box, "
                      "type, then move the mouse away. Fully reversible.",
                 bg=theme.GLASS_BG, fg=theme.ACCENT_AMBER, font=("Segoe UI", 9),
                 anchor="w", justify="left", wraplength=520).pack(
            fill="x", pady=(0, 5))
        patchable = bool(self.verify_result and self.verify_result.patchable)
        for tweak in bm.TWEAKS:
            state = self.tweak_state.get(tweak.id, "unknown")
            # Pre-tick: "on" and "stale" (an older version of the fix is already
            # live) start ticked; "off" pre-ticks only when patchable so the user
            # just presses Apply; "unknown"/not-patchable stays unticked (disabled).
            initial = state in ("on", "stale") or (state == "off" and patchable)
            var = tk.BooleanVar(value=initial)
            self.tweak_vars[tweak.id] = var
            row = tk.Frame(body, bg=theme.GLASS_BG)
            row.pack(fill="x", pady=2)
            checkbox = tk.Checkbutton(
                row, text=tweak.display, variable=var,
                bg=theme.GLASS_BG, fg=theme.TEXT_MAIN,
                activebackground=theme.GLASS_BG, activeforeground=theme.TEXT_MAIN,
                selectcolor=theme.GLASS_BG_ALT, font=("Segoe UI", 10),
                anchor="w", justify="left", wraplength=520,
                highlightthickness=0, bd=0)
            checkbox.pack(side="left", fill="x", expand=True)
            self.tweak_checkboxes.append((checkbox, tweak.id))
            if state == "unknown":
                theme.add_tooltip(
                    checkbox,
                    "This build isn't recognised at the chat-fix site, so the "
                    "toggle is disabled. Restore a known client to enable it.")
            elif state == "stale":
                theme.add_tooltip(
                    checkbox,
                    "An older version of this fix is installed. Leave it ticked "
                    "and press Apply changes to update it to the latest version "
                    "(or untick to remove it).")
            else:
                theme.add_tooltip(
                    checkbox,
                    "Off = vanilla chat. On = typed keys act in-game and only "
                    "reach the chat box while your mouse hovers over it. "
                    "Reversible; applied with Apply changes.")

    def _refresh_row(self, action_id):
        action = bm.action_by_id(action_id)
        dik = self.staged.get(action_id, action.default_dik)
        self.row_value_labels[action_id].config(text=self._value_text(action, dik))
        self._highlight_conflicts()

    def _highlight_conflicts(self):
        conflicted = set()
        for ids in conflict.find_conflicts(self.staged, self.contexts).values():
            conflicted.update(ids)
        for action_id, label in self.row_value_labels.items():
            if action_id not in self.staged:
                continue  # read-only rows keep their muted colour
            label.config(fg=theme.ACCENT_ROSE if action_id in conflicted
                         else theme.ACCENT_CYAN)

    # ---- game-running gate ----
    def _rebinding_allowed(self):
        return bool(self.verify_result and self.verify_result.patchable
                    and not self.game_running)

    def _apply_button_states(self):
        allowed = self._rebinding_allowed()
        state = "normal" if allowed else "disabled"
        for button in self.rebind_buttons:
            button.config(state=state)
        if self.apply_button is not None:
            self.apply_button.config(state=state)
        if self.restore_button is not None:
            self.restore_button.config(state=state)
        for checkbox, tweak_id in self.tweak_checkboxes:
            if self.tweak_state.get(tweak_id) == "unknown":
                checkbox.config(state="disabled")
            else:
                checkbox.config(state=state)

    def _refresh_game_state(self, reschedule=True):
        try:
            running = paths.is_game_running(paths.running_processes())
        except OSError:
            running = self.game_running
        was_running = self.game_running
        self.game_running = running
        if running:
            self._set_banner(
                "Angels Online is running - rebinding is disabled. Close the game "
                "first: the client file is locked while it runs, and your new keys "
                "load on the next launch.")
        else:
            self._set_banner("")
        if was_running and not running:
            # Game just closed: the file is unlocked again, so re-read it. reload()
            # rebuilds the rows and re-applies button states for us.
            self.reload()
        else:
            self._apply_button_states()
        if reschedule and self.root.winfo_exists():
            self.root.after(GAME_POLL_MS, self._refresh_game_state)

    # ---- key capture ----
    def capture_key(self, action):
        if not self._rebinding_allowed():
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Press a key")
        dialog.configure(bg=theme.APP_BG)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        tk.Frame(dialog, bg=theme.ACCENT_CYAN, height=2).pack(fill="x")
        tk.Label(dialog, text=f"Press a key for {action.display}", bg=theme.APP_BG,
                 fg=theme.TEXT_MAIN, font=("Segoe UI Semibold", 12),
                 padx=24).pack(pady=(18, 6))
        if action.modifier:
            info_text = (f"Press the new key. It keeps the {action.modifier} "
                         f"modifier. Esc cancels.")
            if action.modifier == "Alt / Ctrl":
                info_text += (" This key drives both its Alt and Ctrl actions; "
                              "both move together.")
        else:
            info_text = "Press the key you want to use. Esc cancels."
        info = tk.Label(dialog, text=info_text,
                        bg=theme.APP_BG, fg=theme.TEXT_MUTED, font=("Segoe UI", 9),
                        padx=24, wraplength=340, justify="left")
        info.pack()
        pending = {"dik": None}
        button_row = tk.Frame(dialog, bg=theme.APP_BG)
        button_row.pack(fill="x", padx=24, pady=14)
        use_anyway = theme.glass_button(
            button_row, "Use anyway",
            lambda: self._commit_key(action, pending["dik"], dialog),
            theme.ACCENT_AMBER)

        def on_key(event):
            decision = capture.decide(self.staged, self.contexts, action.id,
                                      event.keysym, wide=action.wide)
            if decision.kind == capture.CANCEL:
                dialog.destroy()
            elif decision.kind == capture.UNSUPPORTED:
                info.config(text="That key isn't supported by the game. Try another.",
                            fg=theme.ACCENT_AMBER)
                use_anyway.pack_forget()
            elif decision.kind == capture.UNSUPPORTED_EXTENDED:
                info.config(
                    text="Navigation keys (Insert, Delete, Home, End, Page Up/Down, "
                         "and the arrow keys) can't be used for rebinding. Pick a "
                         "letter, number, or F-key.",
                    fg=theme.ACCENT_AMBER)
                use_anyway.pack_forget()
            elif decision.kind == capture.MODIFIER:
                info.config(
                    text="Modifier keys (Ctrl/Alt/Shift) can't be the target key. "
                         "Pick a letter, number, or F-key.",
                    fg=theme.ACCENT_AMBER)
                use_anyway.pack_forget()
            elif decision.kind == capture.CONFLICT:
                names = ", ".join(bm.action_by_id(c).display for c in decision.clashing)
                info.config(
                    text=f"{dik_table.label_for_dik(decision.dik)} is already used by "
                         f"{names}. Press another key, or Use anyway.",
                    fg=theme.ACCENT_AMBER)
                pending["dik"] = decision.dik
                use_anyway.pack(side="right")
            else:  # capture.OK
                self._commit_key(action, decision.dik, dialog)

        dialog.bind("<KeyPress>", on_key)
        # Make the dialog modal AND reliably take keyboard focus. focus_set() alone
        # is unreliable for a freshly-mapped Toplevel on Windows (the OS keeps focus
        # on the main window, so key presses never reach this dialog). focus_force()
        # actually moves the keyboard focus here.
        dialog.update_idletasks()
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        dialog.lift()
        dialog.focus_force()

    def _commit_key(self, action, dik, dialog):
        if dik is None:
            return
        self.staged[action.id] = dik
        self._refresh_row(action.id)
        dialog.destroy()

    # ---- apply / restore / browse ----
    def _changes(self):
        return {aid: dik for aid, dik in self.staged.items()
                if dik != self.original.get(aid)}

    def _tweak_changes(self):
        """List of (tweak, enable) whose desired state differs from disk."""
        changes = []
        for tweak in bm.TWEAKS:
            var = self.tweak_vars.get(tweak.id)
            if var is None:
                continue
            current = self.tweak_state.get(tweak.id)
            if current == "unknown":
                continue  # unrecognised build: never toggled from the UI
            if current == "stale":
                # An older version of this tweak is live, so the on-disk bytes
                # match neither the current patched nor the original form:
                # whatever the user wants - tick to upgrade, untick to remove -
                # is a write that differs from disk.
                changes.append((tweak, var.get()))
                continue
            desired = "on" if var.get() else "off"
            if desired != current:
                changes.append((tweak, var.get()))
        return changes

    def on_apply(self):
        changes = self._changes()
        tweak_changes = self._tweak_changes()
        running = paths.is_game_running(paths.running_processes())
        duplicates = conflict.find_conflicts(self.staged, self.contexts)
        requirements = [
            ("Client recognised and patchable", self.verify_result.patchable),
            ("At least one change staged", bool(changes) or bool(tweak_changes)),
            ("Game is closed", not running),
            ("No duplicate keys", not duplicates),
        ]
        parts = []
        if changes:
            parts.append(f"{len(changes)} key(s)")
        for tweak, enable in tweak_changes:
            parts.append(f"{'enable' if enable else 'disable'} '{tweak.display}'")
        what = ", ".join(parts) if parts else "no changes"
        summary = (f"Patch {what} in angel.dat. A timestamped backup is written "
                   f"first.")
        steps = [
            "Back up angel.dat next to itself (.bak).",
            "Write the new key byte(s) and any chat-fix change into the client.",
            "Re-verify the client and report the result.",
        ]
        theme.confirm_and_run(self.root, "Apply hotkey changes", summary, steps,
                              requirements,
                              lambda: self._do_apply(changes, tweak_changes),
                              run_label="Apply")

    def _do_apply(self, changes, tweak_changes):
        try:
            backup_path = cf.backup(self.path)
            if changes:
                cf.apply_bindings(self.path, changes, bm.ACTIONS)
            for tweak, enable in tweak_changes:
                cf.apply_tweak(self.path, tweak, enable)
            self.verify_result = cf.verify(self.path, bm.FINGERPRINT)
            if not self.verify_result.patchable:
                cf.restore(backup_path, self.path)
                self.reload()
                self.status.config(
                    text="Verify failed after writing; restored from backup. "
                         "No changes were kept.", fg=theme.ACCENT_ROSE)
                return
            self.original = cf.read_current_bindings(self.path, bm.ACTIONS)
            self.staged = dict(self.original)
            self._read_tweak_states()
            self._render_rows()
            total = len(changes) + len(tweak_changes)
            self.status.config(
                text=f"Applied {total} change(s). Backup: {backup_path}",
                fg=theme.ACCENT_MINT)
        except (OSError, ValueError) as exc:
            self.status.config(text=f"Could not write angel.dat: {exc}",
                               fg=theme.ACCENT_ROSE)

    def on_restore(self):
        chosen = filedialog.askopenfilename(
            title="Choose a backup to restore",
            initialdir=os.path.dirname(self.path),
            filetypes=[("Backups", "*.bak"), ("All files", "*.*")])
        if not chosen:
            return
        try:
            cf.restore(chosen, self.path)
            self.reload()
            self.status.config(text=f"Restored from {chosen}", fg=theme.ACCENT_MINT)
        except OSError as exc:
            self.status.config(text=f"Restore failed: {exc}", fg=theme.ACCENT_ROSE)

    def on_browse(self):
        chosen = filedialog.askopenfilename(
            title="Locate angel.dat",
            filetypes=[("Game client", "*.dat"), ("All files", "*.*")])
        if chosen:
            self.path = chosen
            self.reload()

    def _render_status_default(self):
        if self.verify_result.patchable:
            self.status.config(
                text="Click Rebind on an action, press a new key, then Apply changes. "
                     "Close Angels Online before applying.",
                fg=theme.TEXT_MUTED)
        else:
            self.status.config(
                text=f"This file isn't the recognised client: "
                     f"{self.verify_result.detail} Use Browse to locate angel.dat.",
                fg=theme.ACCENT_ROSE)


def _build_tabs(parent, labels):
    """A custom tab strip whose tabs are exactly equal width, plus body frames.

    We deliberately avoid ttk.Notebook: on the clam theme it draws unselected
    tabs ~20px wider than the selected one, and that delta survives every style
    lever (expand map, per-state padding, layout overrides, fixed width). Here
    each tab is a cell in a row of `uniform`, equal-`weight` grid columns, so the
    header is split into mathematically equal halves regardless of label length
    or which tab is active. Bodies share one grid cell and are switched with
    tkraise. Returns (buttons, bodies); clicking a button raises its body and
    moves the active styling (cyan underline + lifted background) to it.
    """
    header = tk.Frame(parent, bg=theme.APP_BG_ALT)
    header.pack(fill="x", side="top")
    content = tk.Frame(parent, bg=theme.APP_BG)
    content.pack(fill="both", expand=True)
    content.grid_rowconfigure(0, weight=1)
    content.grid_columnconfigure(0, weight=1)

    buttons, bars, bodies = [], [], []

    def select(index):
        for i in range(len(buttons)):
            active = i == index
            buttons[i].configure(bg=theme.GLASS_BG if active else theme.APP_BG_ALT,
                                  fg=theme.TEXT_MAIN if active else theme.TEXT_MUTED)
            bars[i].configure(bg=theme.ACCENT_CYAN if active else theme.GLASS_BORDER)
            if active:
                bodies[i].tkraise()

    for index, label in enumerate(labels):
        header.grid_columnconfigure(index, weight=1, uniform="tabs")
        cell = tk.Frame(header, bg=theme.APP_BG_ALT)
        cell.grid(row=0, column=index, sticky="nsew")
        button = tk.Label(cell, text=label, bg=theme.APP_BG_ALT, fg=theme.TEXT_MUTED,
                          font=("Segoe UI Semibold", 10), pady=7, cursor="hand2",
                          anchor="center")
        button.pack(fill="x")
        bar = tk.Frame(cell, bg=theme.GLASS_BORDER, height=2)
        bar.pack(fill="x", side="bottom")
        button.bind("<Button-1>", lambda _e, i=index: select(i))
        buttons.append(button)
        bars.append(bar)

        body = tk.Frame(content, bg=theme.APP_BG)
        body.grid(row=0, column=0, sticky="nsew")
        bodies.append(body)

    select(0)
    return buttons, bodies


def main():
    from rebind.assist import assist_config
    from rebind.assist import assist_store
    from rebind.assist.wasd_walk import WasdEngine
    from rebind.assist.win32_input import Win32InputPort
    from rebind.ui.wasd_panel import WasdPanel

    root = tk.Tk()
    root.title(WINDOW_TITLE)
    root.configure(bg=theme.APP_BG)
    root.geometry("640x740")
    root.resizable(False, False)
    _apply_window_icon(root)

    _buttons, bodies = _build_tabs(root, ["Hotkeys", "WASD Movement"])
    hotkeys_tab, wasd_tab = bodies

    app = RebindApp(root, parent=hotkeys_tab)

    store_path = assist_store.default_store_path()
    toggle_vk = assist_store.load_toggle_vk(store_path)
    port = Win32InputPort()
    engine = WasdEngine(port, assist_config.WasdConfig(toggle_vk=toggle_vk))

    WasdPanel(wasd_tab, engine, port,
              staged_provider=lambda: app.staged,
              store_path=store_path,
              game_running_provider=lambda: paths.is_game_running(
                  paths.running_processes()))
    engine.start()

    def on_close():
        engine.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
