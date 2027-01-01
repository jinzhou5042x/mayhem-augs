"""The few Win32 calls needed. Window position only: no process handle is ever opened."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.FindWindowW.restype = user32.GetForegroundWindow.restype = user32.GetAncestor.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]

GAME_TITLE = "League of Legends (TM) Client"
CLICK_THROUGH = 0x80000 | 0x20 | 0x08000000 | 0x80   # LAYERED | TRANSPARENT | NOACTIVATE | TOOLWINDOW


def set_dpi_aware() -> None:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # per monitor v2


def game_window(title: str = GAME_TITLE) -> tuple[bool, tuple[int, int, int, int]] | None:
    """(is foreground, client rectangle in screen pixels) of the game window."""
    hwnd = user32.FindWindowW(None, title)
    rect, origin = wintypes.RECT(), wintypes.POINT()
    if not hwnd or not user32.GetClientRect(hwnd, ctypes.byref(rect)) or not user32.ClientToScreen(
            hwnd, ctypes.byref(origin)):
        return None
    return user32.GetForegroundWindow() == hwnd, (origin.x, origin.y, rect.right, rect.bottom)


def exclusive_fullscreen() -> bool:
    state = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    return state.value == 3                                     # QUNS_RUNNING_D3D_FULL_SCREEN


def make_click_through(tk_window) -> int:
    hwnd = user32.GetAncestor(tk_window.winfo_id(), 2)
    user32.SetWindowLongPtrW(hwnd, -20, user32.GetWindowLongPtrW(hwnd, -20) | CLICK_THROUGH)
    return hwnd
