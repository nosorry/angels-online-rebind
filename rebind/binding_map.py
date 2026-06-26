"""Static map of in-game actions to the angel.dat offsets holding their DIK
byte, plus the client-build fingerprint used to recognise a patchable client.

Every hotkey is an inline `push <DIK>` (6A xx); we patch the operand byte (the
byte AT the offset). The byte BEFORE each offset is the 0x6A push opcode and is
used as a structural anchor so the build is still recognised after patching
(md5 changes, but the opcodes and offsets do not).

Two registration contexts exist in the client and never share a key namespace:
  skill = DInput context [esi+0x4fc]   (the skill bar)
  menu  = DInput context [esi+0x4f8]   (Alt/Ctrl menu toggles)
Conflicts are therefore detected per-context (see conflict.py).

A `Tweak` is a separate idea: one or more fixed-offset byte patches (`Patch`
records) toggled together, off (original bytes) or on (patched bytes),
independent of the DIK-rebind machinery. Multiple regions let a single feature
combine an in-place detour with a code-cave body.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    id: str
    group: str
    display: str
    default_dik: int
    offsets: tuple
    context: str = "skill"      # "skill" (0x4fc) or "menu" (0x4f8); conflict scope
    modifier: str = ""          # "", "Alt", "Ctrl", or "Alt / Ctrl" (display only)
    rebindable: bool = True     # False => info row (no offsets, no Rebind button)
    wide: bool = False          # True => push imm32 (anchor 0x68); any DIK 0x01-0xFF


@dataclass(frozen=True)
class Fingerprint:
    size: int
    md5: str
    offsets: tuple   # every binding offset; narrow expect 0x6A at off-1, wide 0x68
    wide_offsets: tuple = ()  # subset stored as push imm32 (anchor 0x68, 00 00 00 high)


@dataclass(frozen=True)
class Patch:
    """One fixed-offset, equal-length byte swap (off=original, on=patched).

    `stale` lists prior *patched* encodings of THIS region from earlier releases
    of the same tweak. A client carrying a stale form is recognised as an
    upgradeable install rather than an unknown build, so revising a tweak never
    locks out users who applied the previous version: apply overwrites the stale
    bytes with the current patched form. Each stale form is compared byte-for-
    byte, so it must match the region length just like original/patched."""
    offset: int
    original: bytes
    patched: bytes
    stale: tuple = ()

    def __post_init__(self):
        if len(self.original) != len(self.patched):
            raise ValueError(
                f"Patch @0x{self.offset:X}: original and patched must be the "
                f"same length ({len(self.original)} vs {len(self.patched)}).")
        for form in self.stale:
            if len(form) != len(self.original):
                raise ValueError(
                    f"Patch @0x{self.offset:X}: stale form length {len(form)} "
                    f"!= region length {len(self.original)}.")


@dataclass(frozen=True)
class Tweak:
    id: str
    display: str
    patches: tuple   # tuple[Patch, ...]; every region is toggled together

    def __post_init__(self):
        if not self.patches:
            raise ValueError(f"Tweak '{self.id}': needs at least one Patch.")


EXPECTED_SIZE = 4770816
EXPECTED_MD5 = "a0735b6df0f1b505629cc6336bfe10de"

# Render order for the UI; groups not listed here are not shown.
MENU_GROUPS = ("Skill Bar", "Menu", "Menu (unverified)", "Skill Pages")

ACTIONS = (
    # ---- Skill Bar (context 0x4fc): F1-F12 ----
    Action("skill_1", "Skill Bar", "Skill Slot 1", 0x3B, (0x1296F4,)),
    Action("skill_2", "Skill Bar", "Skill Slot 2", 0x3C, (0x129701,)),
    Action("skill_3", "Skill Bar", "Skill Slot 3", 0x3D, (0x12970E,)),
    Action("skill_4", "Skill Bar", "Skill Slot 4", 0x3E, (0x12971B,)),
    Action("skill_5", "Skill Bar", "Skill Slot 5", 0x3F, (0x12972B,)),
    Action("skill_6", "Skill Bar", "Skill Slot 6", 0x40, (0x129738,)),
    Action("skill_7", "Skill Bar", "Skill Slot 7", 0x41, (0x129745,)),
    Action("skill_8", "Skill Bar", "Skill Slot 8", 0x42, (0x129752,)),
    Action("skill_9", "Skill Bar", "Skill Slot 9", 0x43, (0x12975F,)),
    Action("skill_10", "Skill Bar", "Skill Slot 10", 0x44, (0x12976C,)),
    Action("skill_11", "Skill Bar", "Skill Slot 11", 0x57, (0x129779,)),
    Action("skill_12", "Skill Bar", "Skill Slot 12", 0x58, (0x129786,)),

    # ---- Menu (context 0x4f8): rebinding changes the key, keeps the modifier ----
    Action("menu_quests", "Menu", "Quests", 0x10, (0x129598,),
           context="menu", modifier="Alt"),
    Action("menu_league", "Menu", "League / Guild", 0x11, (0x129603,),
           context="menu", modifier="Alt"),
    Action("menu_equip", "Menu", "Equip / Event Overview", 0x12, (0x1295DC,),
           context="menu", modifier="Alt / Ctrl"),
    Action("menu_mall", "Menu", "Mall", 0x17, (0x129674,),
           context="menu", modifier="Alt"),
    Action("menu_switchpet", "Menu", "Switch Pet", 0x18, (0x12968E,),
           context="menu", modifier="Alt"),
    Action("menu_petmode", "Menu", "Toggle Pet Mode", 0x19, (0x129681,),
           context="menu", modifier="Alt"),
    Action("menu_charinfo", "Menu", "Character Info / Achievements", 0x1E,
           (0x129610,), context="menu", modifier="Alt / Ctrl"),
    Action("menu_skills", "Menu", "Skills", 0x1F, (0x12958B,),
           context="menu", modifier="Alt"),
    Action("menu_friends", "Menu", "Friends", 0x21, (0x1295A5,),
           context="menu", modifier="Alt"),
    Action("menu_pdfusion", "Menu", "PD Fusion", 0x24, (0x1296C5,),
           context="menu", modifier="Alt"),
    Action("menu_skillinfo", "Menu", "Skill Info", 0x2D, (0x12961D,),
           context="menu", modifier="Alt"),
    Action("menu_bag", "Menu", "Bag / Album", 0x30, (0x12957E,),
           context="menu", modifier="Alt / Ctrl"),
    Action("menu_emotes", "Menu", "Emotes", 0x31, (0x1295BF,),
           context="menu", modifier="Alt"),
    Action("menu_map", "Menu", "Map", 0x32, (0x1295E9,),
           context="menu", modifier="Alt"),
    Action("menu_angelbaby", "Menu", "Angel Baby", 0x13, (0x1295F6,),
           context="menu", modifier="Ctrl"),
    Action("menu_party", "Menu", "Party", 0x22, (0x1295B2,),
           context="menu", modifier="Ctrl"),
    Action("menu_chatchannel", "Menu", "Choose Chat Channel", 0x2C, (0x1295CC,),
           context="menu", modifier="Ctrl"),
    # Ctrl+T = Superwing Teleport (unlocks at lvl 10). DIK 0x14 (T) is registered
    # exactly ONCE in the whole client (menu context, file 0x129637); the Alt/Ctrl
    # modifier is resolved at dispatch, not registration, so this single key byte
    # is the rebindable handle for whatever the game maps onto T. (This is the
    # offset previously carried by the uncertain "Looting" guess - now confirmed.)
    Action("menu_superwing", "Menu", "Superwing Teleport", 0x14, (0x129637,),
           context="menu", modifier="Ctrl"),
    Action("menu_hidehp", "Menu", "Hide / Show Self HP", 0x2F, (0x129667,),
           context="menu", modifier="Alt"),
    Action("menu_system_esc", "Menu", "System (Esc)", 0x01, (),
           context="menu", modifier="", rebindable=False),

    # ---- Menu (unverified) (context 0x4f8): registered but no confirmed effect ----
    Action("menu_unv_d", "Menu (unverified)", "Unverified (D)", 0x20, (0x12962A,),
           context="menu"),
    Action("menu_unv_c", "Menu (unverified)", "Unverified (C)", 0x2E, (0x12969B,),
           context="menu"),
    Action("menu_unv_h", "Menu (unverified)", "Unverified (H)", 0x23, (0x1296A8,),
           context="menu"),
    Action("menu_unv_k", "Menu (unverified)", "Unverified (K)", 0x25, (0x1296B8,),
           context="menu"),
    Action("menu_unv_u", "Menu (unverified)", "Unverified (U)", 0x16, (0x1296D2,),
           context="menu"),
    Action("menu_unv_backtick", "Menu (unverified)", "Unverified (` / ~)", 0x29,
           (0x12950A,), context="menu"),

    # ---- Skill Pages (context 0x4f8): PgUp/PgDn swap the F1-F12 skill pages.
    # Stored as `push imm32` (opcode 0x68), so the operand holds ANY DIK 0x01-0xFF,
    # including extended keys (>0x7F) the imm8 slots cannot. ----
    Action("skillpage_next", "Skill Pages", "Skill Page Next", 0xC9, (0x129647,),
           context="menu", wide=True),
    Action("skillpage_prev", "Skill Pages", "Skill Page Prev", 0xD1, (0x129657,),
           context="menu", wide=True),
)

# chat_no_leak: gate the per-keystroke text-commit on input focus, so typed keys
# stop leaking into the chat box when it is not the active input control.
#
# The child-dispatch handler delivers a message to a child via `call [eax+0x14]`
# (vtable idx 5) at VA 0x62B2A4; several branches reach that commit without first
# confirming the child owns input, so every keystroke flushes into the chat edit
# control. Both registers (edi=parent UI-manager, esi=child) are live here.
#
# Focus signals on the parent (verified by static disassembly of the handler):
#   [edi+0x4034] = MOUSE-HOVER focus. Written only after a coordinate hit-test
#     (call 0x53F6A2) succeeds, at 0x62B28E / 0x62B41E; it has no keyboard writer.
#     Gating on [edi+0x4034]==esi alone therefore makes typing require the cursor
#     to sit on the chat box (the reported bug).
#   [edi+0x40e4] = active text-input target. Set to the input singleton 0x9B2558
#     when a text field activates (0x58EB9A) and cleared to 0 when it deactivates
#     (0x622F0E); this same handler reads it at 0x62B19F. Non-zero <=> a text
#     input is currently active.
#
# Fix = dual-condition gate: run the original commit when the child is the
# mouse-hover focus (preserves every mouse / hover path that already worked) OR
# when a text input is active (the keyboard-to-chat path, independent of cursor
# position). It only ever ADDS passes over the prior hover-only gate, so nothing
# that already works can regress.
#
# Region 1 (detour) replaces the 7-byte `mov eax,[esi]; mov ecx,esi;
#   call [eax+0x14]` at file 0x22A6A4 (VA 0x62B2A4) with `jmp <cave>` + 2 nops,
#   preserving the following `jmp 0x62B2DF` at 0x62B2AB and the idx-6 switch case
#   at 0x62B2AD.
# Region 2 (cave) lives in the end-of-.text slack at file 0x3CC7D2 (VA 0x7CD3D2,
#   46 zero bytes inside SizeOfRawData -> mapped executable), 29 bytes used:
#       cmp [edi+0x4034], esi      ; je commit
#       cmp dword [edi+0x40e4], 0  ; je skip
#     commit: mov eax,[esi] ; mov ecx,esi ; call [eax+0x14]
#     skip:   jmp 0x62B2AB
# Equal-length swaps keep the file size at EXPECTED_SIZE; verify() still returns
# PATCHED_KNOWN (these offsets are not binding anchors).
TWEAKS = (
    Tweak("chat_no_leak",
          "Stop typed keys leaking into chat box",
          (
              Patch(0x22A6A4,
                    bytes.fromhex("8B068BCEFF5014"),
                    bytes.fromhex("E929211A009090")),
              Patch(0x3CC7D2,
                    bytes(29),
                    bytes.fromhex(
                        "39B734400000740983BFE44000000074078B068BCEFF5014E9BCDEE5FF"),
                    stale=(
                        # ff01bb1 hover-only cave: 20 code bytes
                        #   cmp [edi+0x4034],esi ; jne skip ; <commit> ; jmp 0x62B2AB
                        # then 9 of the slack's trailing zeros, read back across
                        # the wider 29-byte window. Recognising it lets the tool
                        # UPGRADE a client still on the old hover-only patch
                        # instead of greying the toggle out as "unknown".
                        bytes.fromhex(
                            "39B73440000075078B068BCEFF5014E9C5DEE5FF") + bytes(9),
                    )),
          )),
)


def all_offsets():
    out = []
    for action in ACTIONS:
        out.extend(action.offsets)
    return tuple(out)


def wide_offsets():
    out = []
    for action in ACTIONS:
        if action.wide:
            out.extend(action.offsets)
    return tuple(out)


FINGERPRINT = Fingerprint(EXPECTED_SIZE, EXPECTED_MD5, all_offsets(), wide_offsets())


def action_by_id(action_id):
    for action in ACTIONS:
        if action.id == action_id:
            return action
    raise KeyError(action_id)


def context_map():
    """{action_id: context} for every action (used by per-context conflict checks)."""
    return {action.id: action.context for action in ACTIONS}
