import os

import pytest

from rebind import binding_map as bm
from rebind import dik_table as dt
from rebind import paths

VALID_MODIFIERS = {"", "Alt", "Ctrl", "Alt / Ctrl"}
VALID_CONTEXTS = {"skill", "menu"}


def test_offsets_within_file():
    for off in bm.all_offsets():
        assert 0 < off < bm.EXPECTED_SIZE


def test_offsets_unique_across_actions():
    offs = bm.all_offsets()
    assert len(offs) == len(set(offs))


def test_action_ids_unique():
    ids = [a.id for a in bm.ACTIONS]
    assert len(ids) == len(set(ids))


def test_defaults_are_known_dik():
    for a in bm.ACTIONS:
        assert dt.is_known_dik(a.default_dik)


def test_skill_bar_is_f_keys_only():
    # Exact equality also guarantees the inert number-row slots (skill_13..20)
    # are gone - there is nothing in the Skill Bar group beyond F1-F12.
    skills = [a for a in bm.ACTIONS if a.group == "Skill Bar"]
    assert [a.id for a in skills] == [f"skill_{n}" for n in range(1, 13)]


def test_menu_groups_constant():
    assert bm.MENU_GROUPS == (
        "Skill Bar", "Menu", "Menu (unverified)", "Skill Pages")
    for a in bm.ACTIONS:
        assert a.group in bm.MENU_GROUPS


def test_contexts_and_modifiers_valid():
    for a in bm.ACTIONS:
        assert a.context in VALID_CONTEXTS
        assert a.modifier in VALID_MODIFIERS
    # Every skill is the skill context with no modifier; every menu row is menu.
    for a in bm.ACTIONS:
        if a.group == "Skill Bar":
            assert a.context == "skill" and a.modifier == ""
        else:
            assert a.context == "menu"


def test_rebindable_rows_have_offsets_readonly_rows_do_not():
    for a in bm.ACTIONS:
        if a.rebindable:
            assert a.offsets, f"{a.id} is rebindable but has no offsets"
        else:
            assert a.offsets == (), f"{a.id} is read-only but has offsets"


def test_system_esc_is_readonly():
    esc = bm.action_by_id("menu_system_esc")
    assert esc.rebindable is False
    assert esc.offsets == ()
    assert esc.default_dik == 0x01


def test_action_by_id():
    # menu_hidehp is the renamed former menu_v: same slot/offset/DIK.
    assert bm.action_by_id("menu_hidehp").default_dik == 0x2F


def test_action_by_id_unknown_raises():
    with pytest.raises(KeyError):
        bm.action_by_id("nope")


def test_superwing_teleport_is_the_t_key():
    # Ctrl+T = Superwing Teleport (unlocks at lvl 10). DIK 0x14 (T) is registered
    # exactly once in the whole client - in the menu context at file 0x129637 -
    # and the Alt/Ctrl modifier is resolved at dispatch time, not registration.
    # So this single key byte is the rebindable handle for whatever the game maps
    # onto T (it is the offset formerly carried by the uncertain "Looting" guess).
    sw = bm.action_by_id("menu_superwing")
    assert sw.group == "Menu"
    assert sw.context == "menu"
    assert sw.default_dik == 0x14
    assert sw.offsets == (0x129637,)
    assert sw.modifier == "Ctrl"
    assert sw.wide is False
    assert "Superwing" in sw.display
    # The old uncertain id is gone - the same offset now carries the confirmed id.
    with pytest.raises(KeyError):
        bm.action_by_id("menu_looting")


def test_fingerprint_offsets_match_actions():
    assert set(bm.FINGERPRINT.offsets) == set(bm.all_offsets())


def test_skill_pages_actions_present_and_wide():
    # PgUp/PgDn page-swap keys: stored as `push imm32` (wide) so the operand can
    # hold extended DIKs (>0x7F) like PgUp (0xC9) / PgDn (0xD1).
    nxt = bm.action_by_id("skillpage_next")
    prv = bm.action_by_id("skillpage_prev")
    assert nxt.group == "Skill Pages" and prv.group == "Skill Pages"
    assert nxt.context == "menu" and prv.context == "menu"
    assert nxt.offsets == (0x129647,) and prv.offsets == (0x129657,)
    assert nxt.default_dik == 0xC9 and prv.default_dik == 0xD1
    assert nxt.wide is True and prv.wide is True


def test_existing_actions_are_not_wide():
    # Every pre-existing action is an imm8 push (6A xx); only the new skill-page
    # rows opt into the wide imm32 encoding.
    for a in bm.ACTIONS:
        if a.id in ("skillpage_next", "skillpage_prev"):
            continue
        assert a.wide is False, f"{a.id} unexpectedly wide"


def test_wide_offsets_helper_matches_wide_actions():
    assert set(bm.wide_offsets()) == {0x129647, 0x129657}
    assert set(bm.FINGERPRINT.wide_offsets) == {0x129647, 0x129657}


def test_tweaks_well_formed():
    assert bm.TWEAKS, "expected at least the chat_no_leak tweak"
    ids = [t.id for t in bm.TWEAKS]
    assert len(ids) == len(set(ids))
    for t in bm.TWEAKS:
        assert t.patches, f"tweak {t.id} has no patches"
        for p in t.patches:
            assert 0 < p.offset < bm.EXPECTED_SIZE
            assert len(p.original) == len(p.patched) > 0
            assert p.original != p.patched


def test_chat_tweak_bytes():
    # Bytes are tied to the EXPECTED build (the detour rel32 is position
    # dependent); the tweak only applies to that fingerprinted client.
    chat = next(t for t in bm.TWEAKS if t.id == "chat_no_leak")
    by_offset = {p.offset: p for p in chat.patches}
    assert set(by_offset) == {0x22A6A4, 0x3CC7D2}

    # Region 1 - in-place detour at the IME-commit call site (VA 0x62B2A4).
    stub = by_offset[0x22A6A4]
    # original: mov eax,[esi]; mov ecx,esi; call [eax+0x14]
    assert stub.original == bytes.fromhex("8B068BCEFF5014")
    # patched: jmp 0x7CD3D2 (rel32) + 2 nops
    assert stub.patched == bytes.fromhex("E929211A009090")

    # Region 2 - code cave in end-of-.text slack (VA 0x7CD3D2).
    cave = by_offset[0x3CC7D2]
    assert cave.original == bytes(29)  # pristine slack is zeroed
    # Dual-condition focus gate (commit only when the child is the active
    # input target). Pass if EITHER the child is the mouse-hover focus OR a
    # text input is currently active:
    #   cmp [edi+0x4034],esi ; je commit          (hover focus -> mouse path)
    #   cmp dword [edi+0x40e4],0 ; je skip         (no active text input -> drop)
    #   commit: mov eax,[esi] ; mov ecx,esi ; call [eax+0x14]
    #   skip:   jmp 0x62B2AB (rel32)
    assert cave.patched == bytes.fromhex(
        "39B734400000740983BFE44000000074078B068BCEFF5014E9BCDEE5FF")


def test_patch_rejects_length_mismatch():
    # A byte patch must replace a region of equal length; a mismatch would make
    # read_tweak_state's on/off comparison impossible, so construction must fail.
    with pytest.raises(ValueError):
        bm.Patch(0x10, b"\x00\x00", b"\x90")


def test_tweak_rejects_empty_patches():
    with pytest.raises(ValueError):
        bm.Tweak("bad", "Bad", ())


def test_chat_tweak_recognises_legacy_hover_only_cave():
    # The cave's byte length grew (20 -> 29) when the hover-only gate became the
    # dual-condition gate. A client still carrying the old 20-byte hover-only
    # cave (ff01bb1) must be recognised as an upgradeable install, not greyed
    # out as "unknown" - so the current cave Patch lists that prior encoding,
    # read back across the wider 29-byte window (20 code bytes + 9 trailing
    # zeros), as a `stale` form.
    chat = next(t for t in bm.TWEAKS if t.id == "chat_no_leak")
    cave = {p.offset: p for p in chat.patches}[0x3CC7D2]
    legacy = bytes.fromhex("39B73440000075078B068BCEFF5014E9C5DEE5FF") + bytes(9)
    assert legacy in cave.stale
    # Every stale form must be the same length as the region it upgrades, so the
    # equal-length on/off/stale byte comparison still holds.
    assert all(len(form) == len(cave.original) for form in cave.stale)


def test_patch_rejects_wrong_length_stale():
    # A stale form is compared byte-for-byte against the region, so it must match
    # the region length just like patched/original.
    with pytest.raises(ValueError):
        bm.Patch(0x10, b"\x00\x00", b"\x90\x90", stale=(b"\x90",))


def test_context_map_covers_every_action():
    cmap = bm.context_map()
    assert set(cmap) == {a.id for a in bm.ACTIONS}
    assert cmap["skill_1"] == "skill"
    assert cmap["menu_quests"] == "menu"


def test_rebindable_offsets_anchored_in_real_client():
    """Opt-in: if the real angel.dat is present and the right size, every
    rebindable offset must sit right after a 0x6A push opcode and hold a known
    DIK. Skips when the client is absent or locked. Read-only; never writes."""
    path = paths.find_angel_dat()
    if not path or not os.path.exists(path):
        pytest.skip("real angel.dat not found")
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        pytest.skip("angel.dat is locked (game running?)")
    if len(data) != bm.EXPECTED_SIZE:
        pytest.skip(f"unexpected client size {len(data)}")
    for action in bm.ACTIONS:
        anchor = 0x68 if action.wide else 0x6A
        for off in action.offsets:
            assert data[off - 1] == anchor, (
                f"{action.id}@0x{off:X} missing 0x{anchor:02X} push anchor")
            assert dt.is_known_dik(data[off]), (
                f"{action.id}@0x{off:X} unknown DIK 0x{data[off]:02X}")
            if action.wide:
                assert data[off + 1:off + 4] == b"\x00\x00\x00", (
                    f"{action.id}@0x{off:X} wide high bytes not zero")
