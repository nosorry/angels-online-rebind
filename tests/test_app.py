import hashlib
import tkinter as tk

import pytest

from rebind import binding_map as bm
from rebind import dik_table
from rebind import paths
from rebind.ui import app as app_module
from rebind.ui import theme


def _root_or_skip():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    root.withdraw()
    return root


def _factory_fixture(tmp_path, monkeypatch):
    data = bytearray(bm.EXPECTED_SIZE)
    for action in bm.ACTIONS:
        for off in action.offsets:
            data[off - 1] = 0x6A
            data[off] = action.default_dik
    # Seed every region's original bytes so read_tweak_state reports "off" (not
    # "unknown") in the synthetic client.
    for tweak in bm.TWEAKS:
        for patch in tweak.patches:
            data[patch.offset:patch.offset + len(patch.original)] = patch.original
    path = tmp_path / "angel.dat"
    path.write_bytes(bytes(data))
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    monkeypatch.setattr(
        bm, "FINGERPRINT", bm.Fingerprint(bm.EXPECTED_SIZE, md5, bm.all_offsets())
    )
    monkeypatch.setattr(paths, "find_angel_dat", lambda: str(path))
    return path


def test_app_loads_current_bindings(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    assert instance.verify_result.patchable
    assert instance.staged["skill_1"] == 0x3B
    # Every action (including the read-only System row) gets a value label.
    assert len(instance.row_value_labels) == len(bm.ACTIONS)
    # Only rebindable rows get a Rebind button.
    assert len(instance.rebind_buttons) == sum(1 for a in bm.ACTIONS if a.rebindable)
    assert instance._rebinding_allowed() is True
    assert all(str(b["state"]) == "normal" for b in instance.rebind_buttons)
    root.destroy()


def test_read_only_row_has_no_staged_entry(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    # System (Esc) is read-only: present as a label, absent from staged/original.
    assert "menu_system_esc" in instance.row_value_labels
    assert "menu_system_esc" not in instance.staged
    assert "menu_system_esc" not in instance.original
    root.destroy()


def test_discord_button_copies_username(tmp_path, monkeypatch):
    # A fancy bottom-left contact button copies the Discord username so users
    # can report bugs / missing hotkeys.
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    assert app_module.DISCORD_USERNAME in instance.discord_button["text"]
    instance._copy_discord()
    root.update()
    assert root.clipboard_get() == app_module.DISCORD_USERNAME
    root.destroy()


def test_all_three_groups_and_chat_card_render(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    for action_id in ("skill_1", "menu_quests", "menu_unv_d", "menu_system_esc"):
        assert action_id in instance.row_value_labels
    # Menu rows display the live modifier + key combo.
    assert instance.row_value_labels["menu_quests"]["text"] == "Alt + Q"
    assert "chat_no_leak" in instance.tweak_vars
    root.destroy()


def test_menu_value_updates_on_rebind(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    instance.staged["menu_quests"] = dik_table.DIK["1"]
    instance._refresh_row("menu_quests")
    assert instance.row_value_labels["menu_quests"]["text"] == "Alt + 1"
    root.destroy()


def test_tweak_checkbox_stages_change(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    # Disk still reads "off"...
    assert instance.tweak_state["chat_no_leak"] == "off"
    # ...but a patchable client pre-ticks the box, staging the enable so the user
    # only has to press Apply.
    assert instance.tweak_vars["chat_no_leak"].get() is True
    assert instance._tweak_changes() == [(bm.TWEAKS[0], True)]
    # Un-ticking returns to the on-disk state (no change staged).
    instance.tweak_vars["chat_no_leak"].set(False)
    assert instance._tweak_changes() == []
    root.destroy()


def _seed_chat_state(path, mapping):
    """Overwrite chat-tweak regions on disk: {offset: bytes}."""
    data = bytearray(path.read_bytes())
    for offset, blob in mapping.items():
        data[offset:offset + len(blob)] = blob
    path.write_bytes(bytes(data))


def test_stale_chat_toggle_enabled_and_stages_upgrade(tmp_path, monkeypatch):
    # A client still carrying the OLD hover-only chat patch must NOT grey the
    # toggle out (the reported bug): it reads as "stale", the box is enabled and
    # pre-ticked, and leaving it ticked stages an upgrade to the current form.
    path = _factory_fixture(tmp_path, monkeypatch)
    chat = next(t for t in bm.TWEAKS if t.id == "chat_no_leak")
    by_off = {p.offset: p for p in chat.patches}
    # Region 1's bytes are shared between old and new (patched); region 2 holds
    # the prior (stale) cave encoding.
    _seed_chat_state(path, {
        0x22A6A4: by_off[0x22A6A4].patched,
        0x3CC7D2: by_off[0x3CC7D2].stale[0],
    })
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    assert instance.tweak_state["chat_no_leak"] == "stale"
    checkbox = instance.tweak_checkboxes[0][0]
    assert str(checkbox["state"]) == "normal"          # enabled, not greyed
    assert instance.tweak_vars["chat_no_leak"].get() is True  # pre-ticked
    assert instance._tweak_changes() == [(bm.TWEAKS[0], True)]  # stages upgrade
    # Un-ticking stages a clean removal - still a change vs the stale disk bytes.
    instance.tweak_vars["chat_no_leak"].set(False)
    assert instance._tweak_changes() == [(bm.TWEAKS[0], False)]
    root.destroy()


def test_rebinding_disabled_while_game_running(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: {"angel.dat"})
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    assert instance.game_running is True
    assert instance._rebinding_allowed() is False
    assert all(str(b["state"]) == "disabled" for b in instance.rebind_buttons)
    assert str(instance.apply_button["state"]) == "disabled"
    assert str(instance.restore_button["state"]) == "disabled"
    assert all(str(cb["state"]) == "disabled" for cb, _ in instance.tweak_checkboxes)
    # The Discord contact button is never gated - users can reach out anytime.
    assert str(instance.discord_button["state"]) == "normal"
    root.destroy()


def test_capture_dialog_commits_pressed_key(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    root.deiconify()
    try:
        instance = app_module.RebindApp(root)
        action = bm.ACTIONS[0]  # skill_1
        instance.capture_key(action)
        root.update()
        dialogs = [w for w in instance.root.winfo_children()
                   if isinstance(w, tk.Toplevel)]
        assert dialogs, "capture dialog did not open"
        dialog = dialogs[-1]
        dialog.event_generate("<KeyPress>", keysym="g")
        root.update()
        assert instance.staged[action.id] == dik_table.DIK["G"]
    finally:
        root.destroy()


def test_embedded_into_parent_frame(tmp_path, monkeypatch):
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    frame = tk.Frame(root)
    instance = app_module.RebindApp(root, parent=frame)
    # Embedded: host is the frame, widgets build inside it, root is untouched.
    assert instance.host is frame
    assert instance.root is root
    assert instance.header.master is frame
    root.destroy()


def test_custom_tabs_equal_width_and_switching():
    # ttk.Notebook on clam draws unselected tabs ~20px wider than the selected
    # one, with no stable style lever to equalize them. We render our own two-tab
    # header instead: uniform grid columns make the halves equal by construction,
    # so the tabs measure the same width despite very different label lengths.
    # (One root for both concerns: rapid tk.Tk()+deiconify cycles flake on
    # Windows, so we avoid a second root.)
    root = _root_or_skip()
    root.deiconify()
    root.geometry("600x200")
    try:
        buttons, bodies = app_module._build_tabs(root, ["Hotkeys", "WASD Movement"])
        root.update()
        # Equal width despite unequal label lengths.
        w0, w1 = buttons[0].winfo_width(), buttons[1].winfo_width()
        assert w0 > 1 and w1 > 1               # actually mapped
        assert abs(w0 - w1) <= 1, (w0, w1)     # equal halves
        assert len(bodies) == 2
        # First tab active on build; clicking the second moves the active styling.
        assert str(buttons[0]["bg"]) == theme.GLASS_BG
        assert str(buttons[1]["bg"]) == theme.APP_BG_ALT
        buttons[1].event_generate("<Button-1>")
        root.update()
        assert str(buttons[1]["bg"]) == theme.GLASS_BG
        assert str(buttons[0]["bg"]) == theme.APP_BG_ALT
    finally:
        root.destroy()


def test_chat_card_renders_first(tmp_path, monkeypatch):
    # The Chat fix must sit at the very top of the scroll body, above the
    # hotkey group cards, because enabling it can be required for the rest of
    # the tool to work.
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    first_card = instance.body.pack_slaves()[0]
    checkbox = instance.tweak_checkboxes[0][0]
    chat_card = checkbox.master.master.master  # checkbox->row->card body->outer
    assert first_card is chat_card
    root.destroy()


def test_rebind_buttons_are_compact(tmp_path, monkeypatch):
    # Per-row Rebind buttons should be visually smaller than the big footer
    # action buttons (Apply changes, etc.).
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    rebind = instance.rebind_buttons[0]
    assert int(rebind["padx"]) < int(instance.apply_button["padx"])
    assert int(rebind["pady"]) < int(instance.apply_button["pady"])
    root.destroy()


def test_scroll_body_binds_mousewheel(tmp_path, monkeypatch):
    # The list must scroll with the mouse wheel, not only by dragging the bar.
    _factory_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(paths, "running_processes", lambda: set())
    root = _root_or_skip()
    instance = app_module.RebindApp(root)
    assert instance.scroll_canvas.bind_all("<MouseWheel>")  # non-empty binding
    root.destroy()
