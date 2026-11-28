"""What the shop logic needs from the game. `windows_game.WindowsGame` is the real implementation;
tests use a simulated shop."""

from typing import Protocol

from PIL import Image

from .geometry import Rect


class Game(Protocol):
    """All rectangles are relative to the game window's client area."""

    def focus(self) -> None:
        """Get the game ready to be read and clicked: bring it to the front, or in a background run
        only make sure it isn't minimized."""
        ...

    def client_size(self) -> tuple[int, int]: ...

    def grab(self, region: Rect) -> Image.Image:
        """A screenshot of the region."""
        ...

    def read_text(self, region: Rect) -> str:
        """OCR text in the region, lower-cased."""
        ...

    def read_number(self, region: Rect) -> int | None:
        """OCR a number in the region, digits only. None if no digits were read."""
        ...

    def click(self, target: Rect) -> None:
        """Human-like click at a random point in `target`. Raises StopRun if the game can't be reached:
        it lost focus, or in a background run it closed or was minimized."""
        ...

    def scroll(self, area: Rect, notches: int, notch_delay_ms: tuple[int, int]) -> None: ...

    def save_debug(self, region: Rect, label: str, note: str) -> None:
        """Save a capture of the region (and the note, e.g. the OCR text) for troubleshooting."""
        ...

    def close(self) -> None: ...
