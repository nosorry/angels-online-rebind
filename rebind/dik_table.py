"""DirectInput DIK scan-code table and translations.

Angels Online Global reads hotkeys as DirectInput DIK scan codes, NOT Windows
virtual-key codes. This module is the single source of truth for:
  - DIK code <-> human label
  - Tkinter keysym -> DIK (used by the Patcher's "press a key" capture)
  - hardware scancode (+extended flag) <-> DIK (used later by Play Assist)
"""

# name -> DIK code. Names follow the DirectInput DIK_* constants.
DIK = {
    "ESCAPE": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B, "MINUS": 0x0C,
    "EQUALS": 0x0D, "BACK": 0x0E, "TAB": 0x0F, "Q": 0x10, "W": 0x11, "E": 0x12,
    "R": 0x13, "T": 0x14, "Y": 0x15, "U": 0x16, "I": 0x17, "O": 0x18, "P": 0x19,
    "LBRACKET": 0x1A, "RBRACKET": 0x1B, "RETURN": 0x1C, "LCONTROL": 0x1D,
    "A": 0x1E, "S": 0x1F, "D": 0x20, "F": 0x21, "G": 0x22, "H": 0x23, "J": 0x24,
    "K": 0x25, "L": 0x26, "SEMICOLON": 0x27, "APOSTROPHE": 0x28, "GRAVE": 0x29,
    "LSHIFT": 0x2A, "BACKSLASH": 0x2B, "Z": 0x2C, "X": 0x2D, "C": 0x2E,
    "V": 0x2F, "B": 0x30, "N": 0x31, "M": 0x32, "COMMA": 0x33, "PERIOD": 0x34,
    "SLASH": 0x35, "RSHIFT": 0x36, "MULTIPLY": 0x37, "LMENU": 0x38, "SPACE": 0x39,
    "CAPITAL": 0x3A, "F1": 0x3B, "F2": 0x3C, "F3": 0x3D, "F4": 0x3E, "F5": 0x3F,
    "F6": 0x40, "F7": 0x41, "F8": 0x42, "F9": 0x43, "F10": 0x44,
    "F11": 0x57, "F12": 0x58,
    "NUMPADENTER": 0x9C, "RCONTROL": 0x9D, "RMENU": 0xB8, "HOME": 0xC7,
    "UP": 0xC8, "PRIOR": 0xC9, "LEFT": 0xCB, "RIGHT": 0xCD, "END": 0xCF,
    "DOWN": 0xD0, "NEXT": 0xD1, "INSERT": 0xD2, "DELETE": 0xD3,
}

# DIK code -> name (the table has no duplicate codes).
NAME_BY_DIK = {code: name for name, code in DIK.items()}

# Friendlier display labels for keys whose DIK name is non-obvious.
_FRIENDLY = {
    "RETURN": "Enter", "BACK": "Backspace", "PRIOR": "Page Up",
    "NEXT": "Page Down", "CAPITAL": "Caps Lock", "GRAVE": "`",
    "MINUS": "-", "EQUALS": "=", "LBRACKET": "[", "RBRACKET": "]",
    "SEMICOLON": ";", "APOSTROPHE": "'", "BACKSLASH": "\\", "COMMA": ",",
    "PERIOD": ".", "SLASH": "/", "LSHIFT": "Left Shift", "RSHIFT": "Right Shift",
    "LCONTROL": "Left Ctrl", "RCONTROL": "Right Ctrl", "LMENU": "Left Alt",
    "RMENU": "Right Alt", "NUMPADENTER": "Numpad Enter", "MULTIPLY": "Numpad *",
    "SPACE": "Space", "TAB": "Tab", "ESCAPE": "Esc",
}

# Tkinter keysym -> DIK name. Letters/digits are handled programmatically.
_KEYSYM_TO_NAME = {
    "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT",
    "space": "SPACE", "Return": "RETURN", "Tab": "TAB", "Escape": "ESCAPE",
    "BackSpace": "BACK", "Prior": "PRIOR", "Next": "NEXT", "Home": "HOME",
    "End": "END", "Insert": "INSERT", "Delete": "DELETE", "minus": "MINUS",
    "equal": "EQUALS", "bracketleft": "LBRACKET", "bracketright": "RBRACKET",
    "semicolon": "SEMICOLON", "apostrophe": "APOSTROPHE", "grave": "GRAVE",
    "backslash": "BACKSLASH", "comma": "COMMA", "period": "PERIOD",
    "slash": "SLASH", "Shift_L": "LSHIFT", "Shift_R": "RSHIFT",
    "Control_L": "LCONTROL", "Control_R": "RCONTROL", "Alt_L": "LMENU",
    "Alt_R": "RMENU",
}


def is_known_dik(code):
    return code in NAME_BY_DIK


def name_for_dik(code):
    return NAME_BY_DIK.get(code)


def label_for_dik(code):
    """Human-friendly label for display in the UI."""
    name = NAME_BY_DIK.get(code)
    if name is None:
        return f"0x{code:02X}"
    if name.startswith("F") and name[1:].isdigit():
        return name
    if len(name) == 1:
        return name
    return _FRIENDLY.get(name, name.title())


def dik_for_name(name):
    return DIK[name]


def dik_from_keysym(keysym):
    """Translate a Tkinter keysym into a DIK code, or None if unsupported."""
    if keysym in _KEYSYM_TO_NAME:
        return DIK[_KEYSYM_TO_NAME[keysym]]
    if len(keysym) == 1:
        upper = keysym.upper()
        if upper in DIK:        # letters A-Z and digits 0-9
            return DIK[upper]
    if keysym in DIK:           # e.g. "F1".."F12"
        return DIK[keysym]
    return None


def dik_from_scancode(scancode, extended):
    """Hardware scancode (+extended flag) -> DIK code, or None if unknown."""
    low = scancode & 0x7F
    code = (0x80 | low) if extended else low
    return code if code in NAME_BY_DIK else None


def scancode_for_dik(code):
    """DIK code -> (scancode, extended) for SendInput scan-code injection."""
    return (code & 0x7F, bool(code & 0x80))


# --- Windows virtual-key code -> DIK ------------------------------------------
# The WASD toggle hotkey is captured as a Windows VK (tkinter event.keycode on
# Windows). To clash-check it against the rebinder's DIK-coded game hotkeys we
# translate it into DIK space. Letters (VK 'A'-'Z' == 0x41-0x5A) and digits
# (VK '0'-'9' == 0x30-0x39) are positional; everything else is an explicit map.
_VK_TO_NAME = {
    0x70: "F1", 0x71: "F2", 0x72: "F3", 0x73: "F4", 0x74: "F5", 0x75: "F6",
    0x76: "F7", 0x77: "F8", 0x78: "F9", 0x79: "F10", 0x7A: "F11", 0x7B: "F12",
    0x21: "PRIOR", 0x22: "NEXT", 0x24: "HOME", 0x23: "END",
    0x2D: "INSERT", 0x2E: "DELETE",
    0x25: "LEFT", 0x26: "UP", 0x27: "RIGHT", 0x28: "DOWN",
    0x1B: "ESCAPE", 0x0D: "RETURN", 0x20: "SPACE", 0x09: "TAB", 0x08: "BACK",
}


def dik_from_vk(vk):
    """Windows virtual-key code -> DIK code, or None if it has no game-key
    equivalent (such a key can never clash with a game hotkey)."""
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:  # 'A'-'Z' and '0'-'9'
        return DIK.get(chr(vk))
    name = _VK_TO_NAME.get(vk)
    return DIK[name] if name else None


def label_for_vk(vk):
    """Human label for a toggle-key VK; falls back to a hex tag if unmappable."""
    dik = dik_from_vk(vk)
    if dik is not None:
        return label_for_dik(dik)
    return f"Key 0x{vk:02X}"
