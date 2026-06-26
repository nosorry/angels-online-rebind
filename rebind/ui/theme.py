"""Glass-morphism theme for the rebind UI.

Pure presentation: a colour palette plus reusable Tk widgets and a preview/
confirm dialog. No game logic lives here.
"""
import tkinter as tk

APP_BG = "#08111f"
APP_BG_ALT = "#0d1b2f"
GLASS_BG = "#13243a"
GLASS_BG_ALT = "#182c45"
GLASS_BORDER = "#36506f"
TEXT_MAIN = "#f3f8ff"
TEXT_MUTED = "#9fb3c9"
ACCENT_CYAN = "#6ee7f9"
ACCENT_MINT = "#8cf5c6"
ACCENT_AMBER = "#f8d77a"
ACCENT_ROSE = "#ff8ea3"
BUTTON_DARK = "#203653"
DISCORD_BLURPLE = "#5865f2"
DISCORD_BLURPLE_HI = "#727df3"


def glass_button(parent, text, command, accent=ACCENT_CYAN, *, padx=12, pady=10,
                 font=("Segoe UI Semibold", 10)):
    """A flat dark button with an accent active colour.

    padx/pady/font are overridable so callers can render a more compact button
    (e.g. the per-row Rebind buttons) without affecting the large action buttons.
    """
    return tk.Button(
        parent, text=text, command=command, bg=BUTTON_DARK, fg=TEXT_MAIN,
        activebackground=accent, activeforeground=APP_BG, relief="flat", bd=0,
        padx=padx, pady=pady, cursor="hand2", font=font,
        highlightthickness=1, highlightbackground=GLASS_BORDER,
    )


def discord_button(parent, text, command):
    """A fancy Discord-blurple contact button with a hover lift.

    Visually distinct from the dark glass action buttons so the 'reach me'
    affordance stands out in the corner of the footer.
    """
    btn = tk.Button(
        parent, text=text, command=command, bg=DISCORD_BLURPLE, fg="#ffffff",
        activebackground=DISCORD_BLURPLE_HI, activeforeground="#ffffff",
        relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
        font=("Segoe UI Semibold", 9), highlightthickness=1,
        highlightbackground=DISCORD_BLURPLE_HI,
    )
    btn.bind("<Enter>", lambda _e: btn.config(bg=DISCORD_BLURPLE_HI), add="+")
    btn.bind("<Leave>", lambda _e: btn.config(bg=DISCORD_BLURPLE), add="+")
    return btn


def add_tooltip(widget, text, delay=450):
    """Attach a small hover tooltip to a widget.

    Binds with add='+' so it never clobbers a widget's own <Enter>/<Leave>
    handlers. The tip is a borderless Toplevel shown after a short hover.
    """
    state = {"tip": None, "after": None}

    def cancel_pending():
        if state["after"] is not None:
            widget.after_cancel(state["after"])
            state["after"] = None

    def show():
        state["after"] = None
        if state["tip"] is not None or not text:
            return
        try:
            x = widget.winfo_rootx() + 14
            y = widget.winfo_rooty() + widget.winfo_height() + 6
        except tk.TclError:
            return
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.configure(bg=GLASS_BORDER)
        tip.wm_geometry(f"+{x}+{y}")
        tk.Label(tip, text=text, bg=GLASS_BG_ALT, fg=TEXT_MAIN, font=("Segoe UI", 9),
                 justify="left", wraplength=280, padx=10, pady=6).pack(padx=1, pady=1)
        state["tip"] = tip

    def hide(_event=None):
        cancel_pending()
        if state["tip"] is not None:
            state["tip"].destroy()
            state["tip"] = None

    def schedule(_event=None):
        cancel_pending()
        state["after"] = widget.after(delay, show)

    widget.bind("<Enter>", schedule, add="+")
    widget.bind("<Leave>", hide, add="+")
    widget.bind("<ButtonPress>", hide, add="+")


def glass_card(parent, title):
    """A bordered panel with a cyan accent bar and title; returns (outer, body)."""
    outer = tk.Frame(parent, bg=GLASS_BG, highlightthickness=1,
                     highlightbackground=GLASS_BORDER)
    tk.Frame(outer, bg=ACCENT_CYAN, height=2, bd=0).pack(fill="x", side="top")
    tk.Label(outer, text=title, bg=GLASS_BG, fg=ACCENT_CYAN,
             font=("Segoe UI Semibold", 11), anchor="w").pack(
        fill="x", padx=14, pady=(8, 3))
    body = tk.Frame(outer, bg=GLASS_BG)
    body.pack(fill="both", expand=True, padx=14, pady=(0, 9))
    return outer, body


def confirm_and_run(root, title, summary, steps, requirements, run, run_label="Proceed"):
    """Glass-themed preview modal shown before an impactful action runs.

    requirements is a list of (label, met) pairs shown with a green check or a
    red cross. Unmet requirements are a warning, not a block: Proceed stays
    available so the user always sees the explanation first.
    """
    all_met = all(met for _label, met in requirements)
    dialog = tk.Toplevel(root)
    dialog.title(title)
    dialog.configure(bg=APP_BG)
    dialog.resizable(False, False)
    dialog.transient(root)
    dialog.grab_set()

    tk.Frame(dialog, bg=ACCENT_CYAN, height=2, bd=0).pack(fill="x", side="top")
    body = tk.Frame(dialog, bg=APP_BG, padx=20, pady=18)
    body.pack(fill="both", expand=True)

    tk.Label(body, text=title, bg=APP_BG, fg=TEXT_MAIN,
             font=("Segoe UI Semibold", 14), anchor="w", justify="left").pack(fill="x")
    tk.Label(body, text=summary, bg=APP_BG, fg=TEXT_MUTED, font=("Segoe UI", 10),
             anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(4, 14))

    if steps:
        tk.Label(body, text="What will happen", bg=APP_BG, fg=ACCENT_CYAN,
                 font=("Segoe UI Semibold", 10), anchor="w").pack(fill="x")
        for number, step in enumerate(steps, start=1):
            tk.Label(body, text=f"{number}. {step}", bg=APP_BG, fg=TEXT_MAIN,
                     font=("Segoe UI", 9), anchor="w", justify="left",
                     wraplength=440).pack(fill="x", pady=1)

    if requirements:
        tk.Label(body, text="Requirements", bg=APP_BG, fg=ACCENT_CYAN,
                 font=("Segoe UI Semibold", 10), anchor="w").pack(fill="x", pady=(12, 2))
        for label, met in requirements:
            row = tk.Frame(body, bg=APP_BG)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="✓" if met else "✗", bg=APP_BG,
                     fg=ACCENT_MINT if met else ACCENT_ROSE,
                     font=("Segoe UI Semibold", 10), width=2, anchor="w").pack(side="left")
            tk.Label(row, text=label, bg=APP_BG, fg=TEXT_MAIN, font=("Segoe UI", 9),
                     anchor="w", justify="left", wraplength=410).pack(
                side="left", fill="x", expand=True)

    if all_met:
        status_text = "All requirements met. Click " + run_label + " to start."
        status_color = ACCENT_MINT
        proceed_accent = ACCENT_MINT
    else:
        status_text = ("Heads up: items marked with a red cross are not met, so this "
                       "may not work. You can still proceed if you want to try.")
        status_color = ACCENT_AMBER
        proceed_accent = ACCENT_AMBER
    tk.Label(body, text=status_text, bg=APP_BG, fg=status_color, font=("Segoe UI", 9),
             anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(14, 12))

    button_row = tk.Frame(body, bg=APP_BG)
    button_row.pack(fill="x")

    def proceed():
        dialog.destroy()
        run()

    glass_button(button_row, run_label, proceed, proceed_accent).pack(side="right")
    glass_button(button_row, "Cancel", dialog.destroy, GLASS_BORDER).pack(
        side="right", padx=(0, 8))
