"""Pure decision logic for the 'press a key' capture dialog (no Tk).

Kept out of the UI layer so the keysym -> outcome mapping is unit-testable
without a display. The UI renders whatever `decide` returns.
"""
from dataclasses import dataclass

from rebind import conflict
from rebind import dik_table

CANCEL = "cancel"            # user pressed Esc
UNSUPPORTED = "unsupported"  # key has no DIK equivalent the game understands
UNSUPPORTED_EXTENDED = "unsupported_extended"  # DIK > 0x7F; won't fit the push slot
MODIFIER = "modifier"        # a Ctrl/Alt/Shift key; can't be a rebind target
CONFLICT = "conflict"        # valid key, but another action in this context uses it
OK = "ok"                    # valid key, free to assign

# DIK codes for the modifier keys themselves. Binding a function onto one of
# these is nonsensical (they drive the Alt/Ctrl dispatch) and would collide with
# the modifier slots in the menu context.
MODIFIER_DIKS = frozenset({
    dik_table.DIK["LCONTROL"], dik_table.DIK["RCONTROL"],
    dik_table.DIK["LMENU"], dik_table.DIK["RMENU"],
    dik_table.DIK["LSHIFT"], dik_table.DIK["RSHIFT"],
})


@dataclass(frozen=True)
class Decision:
    kind: str
    dik: object = None        # the DIK code, or None for cancel/unsupported
    clashing: tuple = ()      # action ids already using `dik` (CONFLICT only)


def decide(staged, contexts, action_id, keysym, wide=False):
    """Map a Tkinter keysym to a Decision against the current staged bindings.

    `contexts` is {action_id: context}; conflicts are only flagged within the
    same context as `action_id`. `wide` is the action's storage class: wide
    (push imm32) slots accept extended DIKs (>0x7F); imm8 slots do not.
    """
    if keysym == "Escape":
        return Decision(CANCEL)
    dik = dik_table.dik_from_keysym(keysym)
    if dik is None:
        return Decision(UNSUPPORTED)
    if dik in MODIFIER_DIKS:
        return Decision(MODIFIER, dik)
    if dik > 0x7F and not wide:
        # imm8 slot: a DIK above 0x7F sign-extends to a negative imm32 the game
        # never matches, so the binding would silently die. Wide (imm32) slots
        # have no such limit, so this guard is skipped for them.
        return Decision(UNSUPPORTED_EXTENDED, dik)
    clashing = conflict.others_using(staged, contexts, action_id, dik)
    if clashing:
        return Decision(CONFLICT, dik, tuple(clashing))
    return Decision(OK, dik)
