"""Locate angel.dat and detect whether the game is currently running."""
import ctypes
import os
from ctypes import wintypes

DEFAULT_PATH = r"C:\UserJoy\Angels Online Global\angel.dat"
# angel.dat is the renamed game-client PE (the process that holds the file open
# while you play); START.EXE is the Steam launcher that spawns it. We watch for
# both so the "game is running" warning fires regardless of which launch model
# is in use. The real safety net is still the OSError handling on write.
GAME_PROCESS_NAMES = ("angel.dat", "START.EXE")


def default_angel_dat():
    return DEFAULT_PATH


def find_angel_dat():
    return DEFAULT_PATH if os.path.exists(DEFAULT_PATH) else None


def is_game_running(process_names, targets=GAME_PROCESS_NAMES):
    lowered = {name.lower() for name in process_names}
    return any(target.lower() in lowered for target in targets)


def running_processes():
    """Set of running process image names (Windows, via Toolhelp32)."""
    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", ctypes.c_char * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    names = set()
    entry = PROCESSENTRY32()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
    if kernel32.Process32First(snapshot, ctypes.byref(entry)):
        while True:
            names.add(entry.szExeFile.decode(errors="ignore"))
            if not kernel32.Process32Next(snapshot, ctypes.byref(entry)):
                break
    kernel32.CloseHandle(snapshot)
    return names
