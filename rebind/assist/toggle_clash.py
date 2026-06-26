"""Clash detection for the rebindable WASD toggle hotkey.

The toggle key is a Windows VK. It must not collide with the fixed WASD movement
keys, nor with any in-game hotkey (which the rebinder stores as DirectInput DIK
codes). We translate the toggle VK into both namespaces and report the first
clash as a human-readable reason, or None when the key is free.
"""
from rebind import binding_map as bm
from rebind import dik_table

# Fixed WASD movement keys as Windows VK codes (mirrors win32_input.VK_*).
_MOVEMENT_VKS = {0x57: "W", 0x41: "A", 0x53: "S", 0x44: "D"}


def toggle_clash(vk, staged_game_diks):
    """Reason string if `vk` is a bad toggle choice, else None.

    `staged_game_diks` is {action_id: dik} from the rebinder's live staged map.
    """
    if vk in _MOVEMENT_VKS:
        return f"{_MOVEMENT_VKS[vk]} is a WASD movement key."
    dik = dik_table.dik_from_vk(vk)
    if dik is None:
        return None
    for action_id, bound in staged_game_diks.items():
        if bound == dik:
            try:
                name = bm.action_by_id(action_id).display
            except KeyError:
                name = action_id
            return (f"{dik_table.label_for_dik(dik)} is already the in-game "
                    f"hotkey for {name}.")
    return None
