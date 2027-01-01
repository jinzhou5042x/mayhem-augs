"""The few Win32 calls needed. Window position only: no process handle is ever opened."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

import numpy as np

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32")
user32.FindWindowW.restype = user32.GetForegroundWindow.restype = user32.GetAncestor.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.GetDpiForWindow.argtypes = [wintypes.HWND]
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + [
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.LPVOID, wintypes.LPVOID, wintypes.HDC,
                                       wintypes.LPVOID, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
gdi32.CreateCompatibleDC.restype, gdi32.CreateCompatibleDC.argtypes = wintypes.HDC, [wintypes.HDC]
gdi32.CreateDIBSection.restype = gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, wintypes.LPVOID, wintypes.UINT, wintypes.LPVOID, wintypes.HANDLE, wintypes.DWORD]
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.DeleteObject.argtypes, gdi32.DeleteDC.argtypes = [wintypes.HGDIOBJ], [wintypes.HDC]
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]

GAME_TITLE = "League of Legends (TM) Client"
CLICK_THROUGH = 0x80000 | 0x20 | 0x08000000 | 0x80   # LAYERED | TRANSPARENT | NOACTIVATE | TOOLWINDOW

_wake = None                                    # event a second copy uses to call this one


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


def only_copy(name: str) -> bool:
    """False when this app already runs; the running copy is then asked to come forward."""
    global _wake
    kernel32.CreateEventW.restype = wintypes.HANDLE
    # The name up to 1.5.0 stays here, so that this version and an earlier one never run side by side.
    _wake = kernel32.CreateEventW(None, False, False, f"MayhemTiers {name}")
    if ctypes.get_last_error() != 183:                          # ERROR_ALREADY_EXISTS
        return True
    user32.AllowSetForegroundWindow(-1)
    kernel32.SetEvent(wintypes.HANDLE(_wake))
    return False


def asked_forward() -> bool:
    return kernel32.WaitForSingleObject(wintypes.HANDLE(_wake), 0) == 0


def on_a_screen(x: int, y: int) -> bool:
    return bool(user32.MonitorFromPoint(wintypes.POINT(x, y), 0))


def scale(tk_window) -> float:
    return user32.GetDpiForWindow(tk_window.winfo_id()) / 96


def colour_title_bar(tk_window, back: str, text: str) -> None:
    hwnd = user32.GetAncestor(tk_window.winfo_id(), 2)
    for attribute, colour in ((34, back), (35, back), (36, text)):      # border, caption, caption text
        bgr = wintypes.DWORD(int(colour[5:7] + colour[3:5] + colour[1:3], 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(bgr), 4)


class Overlay:
    """A click-through window over the game that shows one picture with soft edges.

    Create and use it on the thread that runs the message loop.
    """

    def __init__(self):
        self.hwnd = user32.CreateWindowExW(CLICK_THROUGH | 0x8, "Static", None, 0x80000000, 0, 0, 1, 1,
                                           None, None, None, None)

    def show(self, image, x: int, y: int) -> None:
        pixels = np.asarray(image).astype(np.uint16)
        alpha = pixels[..., 3:]
        bgra = np.concatenate([pixels[..., 2::-1] * alpha // 255, alpha], axis=2).astype(np.uint8)
        height, width = bgra.shape[:2]
        header = (wintypes.DWORD * 10)(40, width, -height & 0xFFFFFFFF, 1 | 32 << 16)
        bits = ctypes.c_void_p()
        dc = gdi32.CreateCompatibleDC(None)
        bitmap = gdi32.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0)
        ctypes.memmove(bits, bgra.tobytes(), bgra.nbytes)
        before = gdi32.SelectObject(dc, bitmap)
        user32.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(wintypes.POINT(x, y)),
                                   ctypes.byref(wintypes.SIZE(width, height)), dc,
                                   ctypes.byref(wintypes.POINT(0, 0)), 0,
                                   ctypes.byref(wintypes.DWORD(0x01FF0000)), 2)     # per-pixel alpha
        gdi32.SelectObject(dc, before)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(dc)
        user32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x53)    # topmost, shown, not activated, same place

    def hide(self) -> None:
        user32.ShowWindow(self.hwnd, 0)
