from rebind.assist import assist_config as ac


def test_defaults():
    cfg = ac.WasdConfig()
    assert cfg.reach == 120
    assert cfg.tick_ms == 30
    assert cfg.toggle_vk == ac.VK_HOME
    assert cfg.center_y_bias == 18


def test_home_is_the_toggle_hotkey():
    # Home (0x24): Insert was moved off the toggle so it can bind in-game Rest/Sit.
    assert ac.VK_HOME == 0x24
    assert ac.WasdConfig().toggle_vk == 0x24


def test_config_has_no_user_tunables():
    # The redesign removed every option (reach/tick/click-to-stop) from the UI;
    # these fields remain only as fixed internal constants, and there is no
    # click_to_stop field at all anymore.
    cfg = ac.WasdConfig()
    assert not hasattr(cfg, "click_to_stop")


def test_hold_cap_below_game_latch():
    # The client latches into self-walking if the left button is held longer than
    # ~2s. The cap keeps every continuous hold strictly under that, with margin
    # for tick granularity and OS scheduler jitter.
    cfg = ac.WasdConfig()
    assert cfg.max_hold_ms == 1800
    assert cfg.max_hold_ms < 2000
