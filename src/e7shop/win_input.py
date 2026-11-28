"""Mouse input for the game.

- `SendInputBackend` goes through the Win32 SendInput API, the same path real hardware input takes.
  It moves the real cursor, so the game has to be in front.
- `PostMessageBackend` posts mouse messages straight to the game's window ("Run in the background").
  The real cursor doesn't move and the game doesn't need focus, so the computer stays usable.
"""

import ctypes
import random
import time
from collections.abc import Callable
from ctypes import wintypes

INPUT_MOUSE = 0
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79

WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_MOUSEWHEEL = 0x020A
MK_LBUTTON = 0x0001
CWP_SKIPINVISIBLE, CWP_SKIPDISABLED, CWP_SKIPTRANSPARENT = 0x0001, 0x0002, 0x0004

# How long a background click holds the button. A press and release posted together can land in the
# same game frame, and a game that looks at the button state once per frame would miss the click.
CLICK_HOLD_S = (0.040, 0.090)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUTUNION(ctypes.Union):
    # MOUSEINPUT is the largest member of the real union, so the struct size matches.
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class SendInputBackend:
    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
        self._user32.SendInput.restype = wintypes.UINT

    def position(self) -> tuple[int, int]:
        point = wintypes.POINT()
        self._user32.GetCursorPos(ctypes.byref(point))
        return point.x, point.y

    def move(self, x: int, y: int) -> None:
        # Absolute coordinates are normalized to 0..65535 across the whole virtual desktop.
        metric = self._user32.GetSystemMetrics
        left, top = metric(SM_XVIRTUALSCREEN), metric(SM_YVIRTUALSCREEN)
        width, height = metric(SM_CXVIRTUALSCREEN), metric(SM_CYVIRTUALSCREEN)
        nx = round((x - left) * 65535 / max(width - 1, 1))
        ny = round((y - top) * 65535 / max(height - 1, 1))
        self._send(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, nx, ny)

    def click(self) -> None:
        self._send(MOUSEEVENTF_LEFTDOWN)
        self._send(MOUSEEVENTF_LEFTUP)

    def wheel(self, delta: int) -> None:
        self._send(MOUSEEVENTF_WHEEL, data=delta & 0xFFFFFFFF)

    def _send(self, flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
        event = INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(dx, dy, data, flags, 0, 0)))
        if self._user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())


def pack_point(x: int, y: int) -> int:
    """A point as a mouse message's lParam: x in the low word, y in the high word, each signed 16-bit."""
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


def wheel_wparam(delta: int, keys: int = 0) -> int:
    """WM_MOUSEWHEEL's wParam: the signed wheel delta in the high word, the key state in the low word."""
    return ((delta & 0xFFFF) << 16) | (keys & 0xFFFF)


class PostMessageBackend:
    """Mouse input posted to the game window as window messages. Coordinates are relative to the
    window's client area.

    There's no real cursor, so the position is tracked here. It starts in the middle of the window.
    Each message goes to the innermost visible child window under the point (some games draw into a
    child window), with the point translated to that window.
    """

    def __init__(
        self,
        hwnd: int,
        rng: random.Random | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        post_message: Callable[[int, int, int, int], None] | None = None,
    ):
        import win32gui

        self._hwnd = hwnd
        self._rng = rng or random.Random()
        self._sleep = sleep
        self._post = post_message or _user32_post_message()
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        self._pos = ((right - left) // 2, (bottom - top) // 2)

    def position(self) -> tuple[int, int]:
        return self._pos

    def move(self, x: int, y: int) -> None:
        self._pos = (x, y)
        self._post_at(WM_MOUSEMOVE, 0, x, y)

    def click(self) -> None:
        x, y = self._pos
        self._post_at(WM_LBUTTONDOWN, MK_LBUTTON, x, y)
        self._sleep(self._rng.uniform(*CLICK_HOLD_S))
        self._post_at(WM_LBUTTONUP, 0, x, y)

    def wheel(self, delta: int) -> None:
        import win32gui

        # Unlike the other mouse messages, WM_MOUSEWHEEL carries screen coordinates.
        x, y = self._pos
        target, _ = self._target(x, y)
        sx, sy = win32gui.ClientToScreen(self._hwnd, (x, y))
        self._post(target, WM_MOUSEWHEEL, wheel_wparam(delta), pack_point(sx, sy))

    def _post_at(self, message: int, wparam: int, x: int, y: int) -> None:
        target, (tx, ty) = self._target(x, y)
        self._post(target, message, wparam, pack_point(tx, ty))

    def _target(self, x: int, y: int) -> tuple[int, tuple[int, int]]:
        """The innermost visible child window at client point (x, y) of the game window, and the point
        in that window's client coordinates."""
        import win32gui

        hwnd, point = self._hwnd, (x, y)
        flags = CWP_SKIPINVISIBLE | CWP_SKIPDISABLED | CWP_SKIPTRANSPARENT
        while True:
            try:
                child = win32gui.ChildWindowFromPointEx(hwnd, point, flags)
            except Exception:
                child = 0
            if not child or child == hwnd:
                return hwnd, point
            screen = win32gui.ClientToScreen(hwnd, point)
            hwnd, point = child, win32gui.ScreenToClient(child, screen)


def _user32_post_message() -> Callable[[int, int, int, int], None]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.PostMessageW.restype = wintypes.BOOL

    def post(hwnd: int, message: int, wparam: int, lparam: int) -> None:
        if not user32.PostMessageW(hwnd, message, wparam, lparam):
            raise ctypes.WinError(ctypes.get_last_error())

    return post
