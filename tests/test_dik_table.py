from rebind import dik_table as dt


def test_name_for_dik_f1():
    assert dt.name_for_dik(0x3B) == "F1"


def test_dik_for_name_v():
    assert dt.dik_for_name("V") == 0x2F


def test_keysym_letter():
    assert dt.dik_from_keysym("w") == 0x11


def test_keysym_digit():
    assert dt.dik_from_keysym("1") == 0x02


def test_keysym_function_key():
    assert dt.dik_from_keysym("F5") == 0x3F


def test_keysym_arrow_is_extended():
    assert dt.dik_from_keysym("Up") == 0xC8


def test_keysym_unsupported_returns_none():
    assert dt.dik_from_keysym("Menu") is None


def test_scancode_roundtrip_for_every_known_dik():
    for code in dt.NAME_BY_DIK:
        sc, ext = dt.scancode_for_dik(code)
        assert dt.dik_from_scancode(sc, ext) == code


def test_is_known_dik():
    assert dt.is_known_dik(0x3B) is True
    assert dt.is_known_dik(0x00) is False


def test_label_friendly():
    assert dt.label_for_dik(0x1C) == "Enter"
    assert dt.label_for_dik(0x3B) == "F1"
    assert dt.label_for_dik(0x2F) == "V"


def test_dik_from_vk_letter():
    # Windows VK 'G' (0x47) -> DIK G (0x22).
    assert dt.dik_from_vk(0x47) == dt.DIK["G"]


def test_dik_from_vk_digit():
    # Windows VK '1' (0x31) -> DIK "1" (0x02).
    assert dt.dik_from_vk(0x31) == dt.DIK["1"]


def test_dik_from_vk_function_key():
    # VK_F5 (0x74) -> DIK F5 (0x3F).
    assert dt.dik_from_vk(0x74) == dt.DIK["F5"]


def test_dik_from_vk_home_is_nav():
    # VK_HOME (0x24) -> DIK HOME (0xC7); must NOT collide with DIK J (also 0x24).
    assert dt.dik_from_vk(0x24) == dt.DIK["HOME"]


def test_dik_from_vk_unmappable_returns_none():
    # VK_SCROLL (0x91) has no game-key equivalent.
    assert dt.dik_from_vk(0x91) is None


def test_label_for_vk():
    assert dt.label_for_vk(0x24) == "Home"   # VK_HOME -> DIK HOME -> "Home"
    assert dt.label_for_vk(0x47) == "G"      # VK 'G'
    assert dt.label_for_vk(0x91) == "Key 0x91"  # unmappable fallback
