from rebind import capture
from rebind import dik_table

SKILL = {"skill_1": "skill"}


def test_escape_is_cancel():
    d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", "Escape")
    assert d.kind == capture.CANCEL
    assert d.dik is None


def test_unsupported_keysym():
    d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", "Pause")
    assert d.kind == capture.UNSUPPORTED
    assert d.dik is None


def test_modifier_keys_are_rejected():
    for keysym, dik_name in (("Control_L", "LCONTROL"), ("Control_R", "RCONTROL"),
                             ("Alt_L", "LMENU"), ("Alt_R", "RMENU"),
                             ("Shift_L", "LSHIFT"), ("Shift_R", "RSHIFT")):
        d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", keysym)
        assert d.kind == capture.MODIFIER, keysym
        assert d.dik == dik_table.DIK[dik_name]


def test_extended_keys_are_rejected():
    # Keys whose DIK is > 0x7F (the navigation cluster and arrows) can't fit the
    # game's single-byte `push imm8` slot, so they must be refused, not staged.
    for keysym, dik_name in (("Insert", "INSERT"), ("Delete", "DELETE"),
                             ("Up", "UP"), ("Down", "DOWN"), ("Left", "LEFT"),
                             ("Right", "RIGHT"), ("Prior", "PRIOR"),
                             ("Next", "NEXT"), ("Home", "HOME"), ("End", "END")):
        d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", keysym)
        assert d.kind == capture.UNSUPPORTED_EXTENDED, keysym
        assert d.kind != capture.OK, keysym
        assert d.dik == dik_table.DIK[dik_name], keysym


def test_plain_letter_is_ok():
    d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", "g")
    assert d.kind == capture.OK
    assert d.dik == dik_table.DIK["G"]
    assert d.clashing == ()


def test_function_key_is_ok():
    d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", "F5")
    assert d.kind == capture.OK
    assert d.dik == dik_table.DIK["F5"]


def test_same_context_conflict_reports_owner():
    staged = {"skill_1": 0x3B, "skill_2": dik_table.DIK["G"]}
    contexts = {"skill_1": "skill", "skill_2": "skill"}
    d = capture.decide(staged, contexts, "skill_1", "g")
    assert d.kind == capture.CONFLICT
    assert d.dik == dik_table.DIK["G"]
    assert d.clashing == ("skill_2",)


def test_cross_context_key_is_allowed():
    # A menu action already on G does not block a skill from using G.
    staged = {"skill_1": 0x3B, "menu_bag": dik_table.DIK["G"]}
    contexts = {"skill_1": "skill", "menu_bag": "menu"}
    d = capture.decide(staged, contexts, "skill_1", "g")
    assert d.kind == capture.OK
    assert d.clashing == ()


def test_rebinding_to_own_current_key_is_not_a_conflict():
    staged = {"skill_1": dik_table.DIK["G"]}
    d = capture.decide(staged, SKILL, "skill_1", "g")
    assert d.kind == capture.OK
    assert d.clashing == ()


def test_wide_action_accepts_extended_dik():
    # A wide action's slot is push imm32, so an extended key (>0x7F) is OK.
    d = capture.decide({"skillpage_next": 0xC9}, {"skillpage_next": "menu"},
                       "skillpage_next", "Prior", wide=True)
    assert d.kind == capture.OK
    assert d.dik == dik_table.DIK["PRIOR"]  # 0xC9


def test_wide_action_extended_dik_conflict_still_detected():
    staged = {"skillpage_next": 0xC9, "skillpage_prev": 0xD1}
    contexts = {"skillpage_next": "menu", "skillpage_prev": "menu"}
    # Try to set prev to PgUp (already on next) -> conflict, not OK.
    d = capture.decide(staged, contexts, "skillpage_prev", "Prior", wide=True)
    assert d.kind == capture.CONFLICT
    assert d.dik == dik_table.DIK["PRIOR"]
    assert d.clashing == ("skillpage_next",)


def test_non_wide_action_still_rejects_extended_dik():
    d = capture.decide({"skill_1": 0x3B}, SKILL, "skill_1", "Prior")  # wide defaults False
    assert d.kind == capture.UNSUPPORTED_EXTENDED
    assert d.dik == dik_table.DIK["PRIOR"]
