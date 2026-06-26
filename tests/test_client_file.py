import hashlib
import os

import pytest

from rebind import client_file as cf
from rebind.binding_map import Action, Fingerprint, Patch, Tweak

SIZE = 1024
OFFS = (100, 200, 350)
DEFAULTS = (0x3B, 0x2F, 0x02)


def _actions():
    return (
        Action("a", "g", "A", 0x3B, (100,)),
        Action("b", "g", "B", 0x2F, (200,)),
        Action("c", "g", "C", 0x02, (350,)),
    )


def _build_fixture(tmp_path, diks=DEFAULTS):
    data = bytearray(SIZE)
    for off, dik in zip(OFFS, diks):
        data[off - 1] = 0x6A
        data[off] = dik
    path = tmp_path / "angel.dat"
    path.write_bytes(bytes(data))
    return path


def _fingerprint_for(path):
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    return Fingerprint(SIZE, md5, OFFS)


def test_verify_factory(tmp_path):
    path = _build_fixture(tmp_path)
    result = cf.verify(str(path), _fingerprint_for(path))
    assert result.status == cf.FACTORY
    assert result.patchable is True


def test_verify_patched_known(tmp_path):
    path = _build_fixture(tmp_path)
    pristine_fp = _fingerprint_for(path)         # md5 of the pristine file
    cf.apply_bindings(str(path), {"a": 0x11}, _actions())  # mutate one byte
    result = cf.verify(str(path), pristine_fp)
    assert result.status == cf.PATCHED_KNOWN
    assert result.patchable is True


def test_verify_mismatch_size(tmp_path):
    path = _build_fixture(tmp_path)
    bad = Fingerprint(SIZE + 1, "deadbeef", OFFS)
    assert cf.verify(str(path), bad).status == cf.MISMATCH


def test_verify_mismatch_missing_opcode(tmp_path):
    path = _build_fixture(tmp_path)
    fp = _fingerprint_for(path)
    data = bytearray(path.read_bytes())
    data[OFFS[0] - 1] = 0x00            # break the 0x6A anchor
    path.write_bytes(bytes(data))
    assert cf.verify(str(path), fp).status == cf.MISMATCH


def test_verify_mismatch_unknown_key_byte(tmp_path):
    path = _build_fixture(tmp_path)
    fp = _fingerprint_for(path)
    data = bytearray(path.read_bytes())
    data[OFFS[0]] = 0x00               # 0x00 is not a known DIK
    path.write_bytes(bytes(data))
    assert cf.verify(str(path), fp).status == cf.MISMATCH


def test_read_current_bindings(tmp_path):
    path = _build_fixture(tmp_path)
    assert cf.read_current_bindings(str(path), _actions()) == {
        "a": 0x3B, "b": 0x2F, "c": 0x02,
    }


def test_apply_then_read_roundtrip(tmp_path):
    path = _build_fixture(tmp_path)
    cf.apply_bindings(str(path), {"b": 0x11}, _actions())
    assert cf.read_current_bindings(str(path), _actions())["b"] == 0x11


def test_apply_writes_every_offset(tmp_path):
    # An action with two offsets must have BOTH patched.
    data = bytearray(SIZE)
    for off in (100, 500):
        data[off - 1] = 0x6A
        data[off] = 0x3B
    path = tmp_path / "angel.dat"
    path.write_bytes(bytes(data))
    actions = (Action("a", "g", "A", 0x3B, (100, 500)),)
    cf.apply_bindings(str(path), {"a": 0x11}, actions)
    out = path.read_bytes()
    assert out[100] == 0x11 and out[500] == 0x11


def test_apply_bindings_refuses_extended_dik(tmp_path):
    # A DIK > 0x7F sign-extends in the push imm8 slot into a dead binding. Refuse
    # it outright and leave the file untouched (defense in depth behind capture).
    path = _build_fixture(tmp_path)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        cf.apply_bindings(str(path), {"a": 0xD2}, _actions())  # 0xD2 = Insert
    assert path.read_bytes() == before  # nothing written


# ---- wide (push imm32) slots: anchor 0x68, low operand byte = DIK, high 3 == 0 ----
def _wide_fixture(tmp_path, low=0xC9, anchor=0x68, upper=b"\x00\x00\x00"):
    # A single wide (push imm32) slot at offset 100: <anchor> <low> <upper3>.
    data = bytearray(SIZE)
    data[99] = anchor
    data[100] = low
    data[101:104] = upper
    path = tmp_path / "wide.dat"
    path.write_bytes(bytes(data))
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    fp = Fingerprint(SIZE, md5, (100,), (100,))  # offset 100 is wide
    return path, fp


def test_verify_accepts_wide_extended_dik(tmp_path):
    path, fp = _wide_fixture(tmp_path, low=0xC9)  # PgUp, an extended DIK
    assert cf.verify(str(path), fp).status == cf.FACTORY


def test_verify_rejects_wide_wrong_anchor(tmp_path):
    path, fp = _wide_fixture(tmp_path, anchor=0x6A)  # imm8 opcode where imm32 expected
    assert cf.verify(str(path), fp).status == cf.MISMATCH


def test_verify_rejects_wide_nonzero_high_byte(tmp_path):
    path, fp = _wide_fixture(tmp_path, upper=b"\x00\x01\x00")
    assert cf.verify(str(path), fp).status == cf.MISMATCH


def test_apply_writes_extended_dik_to_wide_slot(tmp_path):
    path, _ = _wide_fixture(tmp_path, low=0xC9)
    actions = (Action("pg", "Skill Pages", "PG", 0xC9, (100,),
                      context="menu", wide=True),)
    cf.apply_bindings(str(path), {"pg": 0xD2}, actions)  # 0xD2 = Insert, extended
    out = path.read_bytes()
    assert out[100] == 0xD2                    # low operand byte updated
    assert out[101:104] == b"\x00\x00\x00"     # high bytes untouched
    assert out[99] == 0x68                      # anchor untouched


def test_backup_and_restore(tmp_path):
    path = _build_fixture(tmp_path)
    original = path.read_bytes()
    backup_path = cf.backup(str(path))
    assert os.path.exists(backup_path)
    cf.apply_bindings(str(path), {"a": 0x11}, _actions())
    assert path.read_bytes() != original
    cf.restore(backup_path, str(path))
    assert path.read_bytes() == original


def _tweak_dat(tmp_path, patch_bytes, offset=10, size=64):
    data = bytearray(size)
    data[offset:offset + len(patch_bytes)] = patch_bytes
    path = tmp_path / "tweak.dat"
    path.write_bytes(bytes(data))
    return path


CHAT = Tweak("chat", "Chat", (Patch(10, b"\x0F\x95\xC0", b"\x32\xC0\x90"),))
CHAT_P = CHAT.patches[0]  # the single region, for byte-level assertions


def test_read_tweak_state_off(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.original)
    assert cf.read_tweak_state(str(path), CHAT) == "off"


def test_read_tweak_state_on(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.patched)
    assert cf.read_tweak_state(str(path), CHAT) == "on"


def test_read_tweak_state_unknown(tmp_path):
    path = _tweak_dat(tmp_path, b"\x00\x00\x00")
    assert cf.read_tweak_state(str(path), CHAT) == "unknown"


def test_apply_tweak_enable_writes_patched(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.original)
    cf.apply_tweak(str(path), CHAT, True)
    assert cf.read_tweak_state(str(path), CHAT) == "on"
    assert path.read_bytes()[10:13] == CHAT_P.patched


def test_apply_tweak_disable_writes_original(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.patched)
    cf.apply_tweak(str(path), CHAT, False)
    assert cf.read_tweak_state(str(path), CHAT) == "off"
    assert path.read_bytes()[10:13] == CHAT_P.original


def test_apply_tweak_refuses_unknown(tmp_path):
    path = _tweak_dat(tmp_path, b"\x00\x00\x00")
    before = path.read_bytes()
    with pytest.raises(ValueError):
        cf.apply_tweak(str(path), CHAT, True)
    assert path.read_bytes() == before  # nothing written


def test_apply_tweak_enable_when_already_on_is_idempotent(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.patched)  # already on
    cf.apply_tweak(str(path), CHAT, True)
    assert cf.read_tweak_state(str(path), CHAT) == "on"


def test_apply_tweak_disable_when_already_off_is_idempotent(tmp_path):
    path = _tweak_dat(tmp_path, CHAT_P.original)  # already off
    cf.apply_tweak(str(path), CHAT, False)
    assert cf.read_tweak_state(str(path), CHAT) == "off"


def test_read_tweak_state_eof_is_unknown(tmp_path):
    # Offset past EOF yields a short read that matches neither form -> "unknown".
    path = tmp_path / "tiny.dat"
    path.write_bytes(b"\x00")
    assert cf.read_tweak_state(str(path), CHAT) == "unknown"


def test_read_current_bindings_skips_offsetless_rows(tmp_path):
    path = _build_fixture(tmp_path)
    actions = _actions() + (Action("info", "g", "I", 0x01, ()),)
    result = cf.read_current_bindings(str(path), actions)
    assert "info" not in result
    assert result == {"a": 0x3B, "b": 0x2F, "c": 0x02}


# ---- multi-region tweaks (a detour + a code cave toggled together) ----
MULTI = Tweak("multi", "Multi", (
    Patch(5, b"\xAA\xBB", b"\xCC\xDD"),
    Patch(40, b"\x11\x22\x33", b"\x44\x55\x66"),
))
MULTI_A, MULTI_B = MULTI.patches


def _multi_dat(tmp_path, region_a, region_b, size=64):
    data = bytearray(size)
    data[MULTI_A.offset:MULTI_A.offset + len(region_a)] = region_a
    data[MULTI_B.offset:MULTI_B.offset + len(region_b)] = region_b
    path = tmp_path / "multi.dat"
    path.write_bytes(bytes(data))
    return path


def test_multi_region_off_when_all_original(tmp_path):
    path = _multi_dat(tmp_path, MULTI_A.original, MULTI_B.original)
    assert cf.read_tweak_state(str(path), MULTI) == "off"


def test_multi_region_on_when_all_patched(tmp_path):
    path = _multi_dat(tmp_path, MULTI_A.patched, MULTI_B.patched)
    assert cf.read_tweak_state(str(path), MULTI) == "on"


def test_multi_region_unknown_when_regions_disagree(tmp_path):
    # One region patched, the other original -> the tweak as a whole is
    # "unknown", and apply must refuse so we never leave a half-applied tweak.
    path = _multi_dat(tmp_path, MULTI_A.patched, MULTI_B.original)
    assert cf.read_tweak_state(str(path), MULTI) == "unknown"
    before = path.read_bytes()
    with pytest.raises(ValueError):
        cf.apply_tweak(str(path), MULTI, True)
    assert path.read_bytes() == before  # nothing written


def test_multi_region_apply_writes_every_region(tmp_path):
    path = _multi_dat(tmp_path, MULTI_A.original, MULTI_B.original)
    cf.apply_tweak(str(path), MULTI, True)
    out = path.read_bytes()
    assert out[MULTI_A.offset:MULTI_A.offset + 2] == MULTI_A.patched
    assert out[MULTI_B.offset:MULTI_B.offset + 3] == MULTI_B.patched
    assert cf.read_tweak_state(str(path), MULTI) == "on"
    # Disable restores every region.
    cf.apply_tweak(str(path), MULTI, False)
    out = path.read_bytes()
    assert out[MULTI_A.offset:MULTI_A.offset + 2] == MULTI_A.original
    assert out[MULTI_B.offset:MULTI_B.offset + 3] == MULTI_B.original
    assert cf.read_tweak_state(str(path), MULTI) == "off"


# ---- stale tweaks: an earlier patched encoding of this same tweak ----
# `stale` lists prior patched forms of a region. A client carrying one is an
# upgradeable install (recognised and re-appliable) rather than an unknown
# build, so revising a tweak never locks out users who applied the previous
# version - which is exactly what greyed out the chat toggle after the cave grew.
STALE = Tweak("stale", "Stale", (
    Patch(5, b"\xAA\xBB", b"\xCC\xDD", stale=(b"\xEE\xFF",)),
    Patch(40, b"\x11\x22\x33", b"\x44\x55\x66", stale=(b"\x77\x88\x99",)),
))
STALE_A, STALE_B = STALE.patches


def _stale_dat(tmp_path, region_a, region_b, size=64):
    data = bytearray(size)
    data[STALE_A.offset:STALE_A.offset + len(region_a)] = region_a
    data[STALE_B.offset:STALE_B.offset + len(region_b)] = region_b
    path = tmp_path / "stale.dat"
    path.write_bytes(bytes(data))
    return path


def test_stale_when_current_patched_meets_prior_form(tmp_path):
    # Region A on the current patched form, region B still on a prior patched
    # encoding - the real-world case: a shared detour plus an evolved cave.
    path = _stale_dat(tmp_path, STALE_A.patched, STALE_B.stale[0])
    assert cf.read_tweak_state(str(path), STALE) == "stale"


def test_stale_when_every_region_carries_prior_form(tmp_path):
    path = _stale_dat(tmp_path, STALE_A.stale[0], STALE_B.stale[0])
    assert cf.read_tweak_state(str(path), STALE) == "stale"


def test_stale_when_mixing_original_and_prior_form(tmp_path):
    # A pristine region beside a stale one is still a recognised upgrade.
    path = _stale_dat(tmp_path, STALE_A.original, STALE_B.stale[0])
    assert cf.read_tweak_state(str(path), STALE) == "stale"


def test_unknown_region_overrides_stale(tmp_path):
    # An unrecognised region is always fatal, even alongside a stale one.
    path = _stale_dat(tmp_path, STALE_A.stale[0], b"\x00\x00\x00")
    assert cf.read_tweak_state(str(path), STALE) == "unknown"


def test_on_off_unaffected_by_stale_support(tmp_path):
    # Declaring stale forms must not disturb plain on/off recognition.
    on = _stale_dat(tmp_path, STALE_A.patched, STALE_B.patched)
    assert cf.read_tweak_state(str(on), STALE) == "on"
    off = _stale_dat(tmp_path, STALE_A.original, STALE_B.original)
    assert cf.read_tweak_state(str(off), STALE) == "off"


def test_apply_upgrades_stale_to_patched(tmp_path):
    # Applying over a stale install overwrites the old bytes with the current
    # patched form in every region - the fix for the greyed-out chat toggle.
    path = _stale_dat(tmp_path, STALE_A.patched, STALE_B.stale[0])
    cf.apply_tweak(str(path), STALE, True)
    out = path.read_bytes()
    assert out[STALE_A.offset:STALE_A.offset + 2] == STALE_A.patched
    assert out[STALE_B.offset:STALE_B.offset + 3] == STALE_B.patched
    assert cf.read_tweak_state(str(path), STALE) == "on"


def test_apply_disable_from_stale_restores_original(tmp_path):
    # Disabling a stale install cleanly returns every region to pristine bytes.
    path = _stale_dat(tmp_path, STALE_A.patched, STALE_B.stale[0])
    cf.apply_tweak(str(path), STALE, False)
    out = path.read_bytes()
    assert out[STALE_A.offset:STALE_A.offset + 2] == STALE_A.original
    assert out[STALE_B.offset:STALE_B.offset + 3] == STALE_B.original
    assert cf.read_tweak_state(str(path), STALE) == "off"
