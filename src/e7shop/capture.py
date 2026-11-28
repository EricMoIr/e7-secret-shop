"""Screenshots of the game.

- `ScreenCapture` grabs pixels from the screen, so the game has to be visible and on top.
- `WindowCapture` asks the game window to draw itself ("Run in the background"), so it works while
  other windows cover the game. It can't see a minimized window: minimized games draw nothing.
"""

import ctypes

import numpy as np
from PIL import Image

from .errors import StopKind, StopRun
from .geometry import Rect

# Two looks at a region whose mean grayscale difference is below this (out of 255) show the same thing.
STILL_MAX_DIFF = 1.0


def brightness(image: Image.Image) -> float:
    """Mean grayscale value, 0-255."""
    return float(np.asarray(image.convert("L"), dtype=np.float32).mean())


def green_dominance(image: Image.Image) -> float:
    """How much greener than red and blue the image is on average: G - (R + B) / 2, about -255 to 255."""
    a = np.asarray(image.convert("RGB"), dtype=np.float32)
    return float((a[..., 1] - (a[..., 0] + a[..., 2]) / 2).mean())


def mean_difference(a: Image.Image, b: Image.Image) -> float:
    """Mean absolute grayscale difference between two same-sized images, 0-255. Different sizes count as 255."""
    if a.size != b.size:
        return 255.0
    x = np.asarray(a.convert("L"), dtype=np.int16)
    y = np.asarray(b.convert("L"), dtype=np.int16)
    return float(np.abs(x - y).mean())


def is_blank(image: Image.Image) -> bool:
    """Every pixel is black: what a window that can't be captured in the background gives."""
    return all(high == 0 for _, high in image.convert("RGB").getextrema())


class ScreenCapture:
    def __init__(self) -> None:
        import mss

        self._sct = mss.mss()

    def grab(self, rect: Rect) -> Image.Image:
        """Capture a rectangle given in screen coordinates."""
        shot = self._sct.grab({"left": rect.x0, "top": rect.y0, "width": rect.width, "height": rect.height})
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    def close(self) -> None:
        self._sct.close()


# PrintWindow flags: only the client area, and ask DirectX/OpenGL windows for their real content.
PW_CLIENTONLY = 0x1
PW_RENDERFULLCONTENT = 0x2


class WindowCapture:
    """Capture through PrintWindow. Rectangles are relative to the window's client area."""

    def __init__(self, hwnd: int) -> None:
        self._hwnd = hwnd

    def grab(self, rect: Rect) -> Image.Image:
        frame = self.grab_client()
        return frame.crop((rect.x0, rect.y0, rect.x1, rect.y1))

    def grab_client(self) -> Image.Image:
        """The whole client area."""
        import win32gui
        import win32ui

        left, top, right, bottom = win32gui.GetClientRect(self._hwnd)
        width, height = right - left, bottom - top
        if width <= 0 or height <= 0 or win32gui.IsIconic(self._hwnd):
            raise StopRun(
                StopKind.ERROR,
                "The game window is minimized. Restore it: it can stay behind other windows.",
            )
        window_dc = win32gui.GetWindowDC(self._hwnd)
        source = win32ui.CreateDCFromHandle(window_dc)
        memory = source.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        try:
            bitmap.CreateCompatibleBitmap(source, width, height)
            memory.SelectObject(bitmap)
            ok = ctypes.windll.user32.PrintWindow(self._hwnd, memory.GetSafeHdc(), PW_CLIENTONLY | PW_RENDERFULLCONTENT)
            if not ok:
                raise StopRun(StopKind.ERROR, "Couldn't capture the game window in the background")
            image = Image.frombuffer("RGB", (width, height), bitmap.GetBitmapBits(True), "raw", "BGRX", 0, 1)
        finally:
            win32gui.DeleteObject(bitmap.GetHandle())
            memory.DeleteDC()
            source.DeleteDC()
            win32gui.ReleaseDC(self._hwnd, window_dc)
        if is_blank(image):
            raise StopRun(
                StopKind.ERROR,
                "The game window comes out black when captured in the background. Untick "
                "“Run in the background” to run with the game in front instead.",
            )
        return image

    def close(self) -> None:
        pass
