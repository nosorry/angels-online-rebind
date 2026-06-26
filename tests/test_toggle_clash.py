from rebind.assist import toggle_clash as tc
from rebind import dik_table


def test_movement_key_clashes():
    for vk, letter in ((0x57, "W"), (0x41, "A"), (0x53, "S"), (0x44, "D")):
        reason = tc.toggle_clash(vk, {})
        assert reason is not None
        assert letter in reason and "movement" in reason.lower()


def test_game_hotkey_clash_named():
    # VK 'G' (0x47) -> DIK G (0x22). If a game action is staged on DIK G, clash.
    staged = {"menu_bag": dik_table.DIK["G"]}
    reason = tc.toggle_clash(0x47, staged)
    assert reason is not None
    assert "Bag" in reason  # menu_bag.display = "Bag / Album"


def test_no_clash_for_unused_mappable_key():
    # VK 'G' maps to DIK G, but nothing is staged on it -> free.
    assert tc.toggle_clash(0x47, {"skill_1": 0x3B}) is None


def test_no_clash_for_unmappable_key():
    # VK_SCROLL (0x91) has no DIK equivalent -> can never clash with game keys.
    assert tc.toggle_clash(0x91, {"skill_1": 0x3B}) is None


def test_default_home_is_free():
    # The default toggle (VK_HOME 0x24 -> DIK HOME) clashes with no game key in a
    # typical staged map (no action binds Home).
    staged = {"skill_1": 0x3B, "menu_bag": 0x30}
    assert tc.toggle_clash(0x24, staged) is None
