"""Thin ctypes/Win32 boundary for the WASD engine. Logic-free by design.

Every function is a direct Win32 call with explicit restype/argtypes, so 64-bit
handles and pointers are not truncated to int. The engine talks to Win32 only
through Win32InputPort, whose methods match what WasdEngine calls. This module is
not unit-tested against the OS - it is exercised live, in-game.
"""
import ctypes
from ctypes import wintypes

from rebind.assist import wasd_geometry as geo

# --- Win32 virtual-key codes (distinct from the rebinder's DirectInput DIKs) ---
VK_W = 0x57
VK_A = 0x41
VK_S = 0x53
VK_D = 0x44

# Which held VK maps to which screen direction.
_VK_DIRECTION = (
    (VK_W, geo.UP),
    (VK_S, geo.DOWN),
    (VK_A, geo.LEFT),
    (VK_D, geo.RIGHT),
)

_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# Hold-to-move needs no per-click dwell: the button is pressed once and stays
# down across many render frames while the cursor is parked at the steer point,
# so the client samples "button down at the steer point" every frame and the
# character walks continuously. (The old point-click model had to dwell >1 frame
# to be sampled at all; holding makes that obsolete.)

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short

_user32.GetForegroundWindow.restype = wintypes.HWND

_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL

_user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
_user32.SetCursorPos.restype = wintypes.BOOL

_user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                wintypes.DWORD, ctypes.c_void_p]
_user32.mouse_event.restype = None

_user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetClientRect.restype = wintypes.BOOL

_user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
_user32.ClientToScreen.restype = wintypes.BOOL

_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.EnumWindows.argtypes = [_WNDENUMPROC, wintypes.LPARAM]
_user32.EnumWindows.restype = wintypes.BOOL

_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL

_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,
                                             ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD

_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE

_kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD)]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL

_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def is_down(vk):
    """True if the high-order bit of GetAsyncKeyState is set (key down now)."""
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


def get_cursor():
    point = wintypes.POINT()
    _user32.GetCursorPos(ctypes.byref(point))
    return (point.x, point.y)


def set_cursor(x, y):
    _user32.SetCursorPos(int(x), int(y))


def mouse_down():
    _user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, None)


def mouse_up():
    _user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, None)


def _image_name(pid):
    handle = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(260)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not _kernel32.QueryFullProcessImageNameW(handle, 0, buffer,
                                                    ctypes.byref(size)):
            return ""
        return buffer.value.rsplit("\\", 1)[-1].lower()
    finally:
        _kernel32.CloseHandle(handle)


def find_game_hwnd(image="angel.dat"):
    """Top-level visible window owned by the process whose image is `image`."""
    target = image.lower()
    found = []

    def _callback(hwnd, _lparam):
        if not _user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value and _image_name(pid.value) == target:
            found.append(hwnd)
            return False  # stop enumerating
        return True

    enum_proc = _WNDENUMPROC(_callback)
    _user32.EnumWindows(enum_proc, 0)
    return found[0] if found else None


def client_rect(hwnd):
    """(left, top, width, height) of hwnd's client area in screen coordinates."""
    rect = wintypes.RECT()
    if not _user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    origin = wintypes.POINT(rect.left, rect.top)
    _user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return (origin.x, origin.y, rect.right - rect.left, rect.bottom - rect.top)


def is_foreground(hwnd):
    return hwnd is not None and _user32.GetForegroundWindow() == hwnd


def directions_down():
    """Held WASD keys decoded into the geometry direction set."""
    return {direction for vk, direction in _VK_DIRECTION if is_down(vk)}


class Win32InputPort:
    """Adapter exposing exactly the methods WasdEngine calls. Caches the hwnd and
    re-resolves it when it goes stale (window closed / reopened / moved). Holds
    the left button down between steers and guarantees it can always be released
    so the user's mouse never gets stuck."""

    def __init__(self):
        self._hwnd = None
        self._pressed = False
        self._saved = None

    def _resolve(self):
        if self._hwnd is None or client_rect(self._hwnd) is None:
            self._hwnd = find_game_hwnd()
        return self._hwnd

    def toggle_down(self, vk):
        return is_down(vk)

    def directions_down(self):
        return directions_down()

    def game_rect(self):
        hwnd = self._resolve()
        if hwnd is None:
            return None
        return client_rect(hwnd)

    def game_foreground(self):
        return is_foreground(self._resolve())

    def steer(self, x, y):
        """Park the cursor at (x, y) with the left button held so the character
        walks toward it. The user's original cursor is saved once per hold session
        and the button is pressed once; later steers only move the cursor. After a
        pulse() the button is re-pressed here at the same steer point, so the saved
        origin is kept until release() (not overwritten on the re-press)."""
        if self._saved is None:
            self._saved = get_cursor()
        set_cursor(x, y)
        if not self._pressed:
            mouse_down()
            self._pressed = True

    def pulse(self):
        """Briefly lift the held button in place - cursor unchanged, saved origin
        kept - so the very next steer() re-presses at the same steer point. This
        lets the client observe a button-up and reset its continuous-hold timer
        before it latches into self-walking, without the user's mouse jumping."""
        if not self._pressed:
            return
        mouse_up()
        self._pressed = False

    def release(self):
        """Release any held button and restore the user's cursor. Idempotent:
        every engine exit path calls it, so it must be a safe no-op when nothing is
        held. Restores the cursor even after a pulse (button already up, origin
        still saved), so a stop right after a pulse never strands the cursor."""
        if self._pressed:
            mouse_up()
            self._pressed = False
        if self._saved is not None:
            set_cursor(self._saved[0], self._saved[1])
            self._saved = None
