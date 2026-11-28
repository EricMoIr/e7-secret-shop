"""The real `Game`: the Epic Seven window, capture, Tesseract and mouse input.

Two ways to drive the game:
- in front (the original way): screen capture and SendInput. The game must stay the foreground window,
  and the real mouse moves.
- in the background: the window draws itself into a capture (PrintWindow) and mouse messages are posted
  to it. The game can sit behind other windows and the real mouse is left alone.
"""

import logging
import random
from datetime import datetime
from pathlib import Path

from PIL import Image

from .abort import AbortSignal
from .capture import ScreenCapture, WindowCapture
from .config import Config
from .errors import StopKind, StopRun
from .geometry import Rect
from .mouse import Mouse
from .ocr import TesseractOcr, find_tesseract, parse_number
from .win_input import PostMessageBackend, SendInputBackend
from .window import GameWindow

log = logging.getLogger(__name__)


class WindowsGame:
    def __init__(
        self,
        config: Config,
        abort: AbortSignal,
        *,
        dry_run: bool = False,
        background: bool = False,
        rng: random.Random | None = None,
    ):
        tesseract = find_tesseract(config.tesseract_path)
        if tesseract is None:
            raise StopRun(
                StopKind.ERROR,
                "Tesseract OCR wasn't found"
                + (f" at {config.tesseract_path}" if config.tesseract_path else "")
                + ". Install it, or set tesseract_path in the config.",
            )
        log.debug("Tesseract: %s", tesseract)
        self._config = config
        self._dry_run = dry_run
        self._background = background
        self._window = GameWindow.find(config.process_name)
        self._capture: ScreenCapture | WindowCapture
        if background:
            self._capture = WindowCapture(self._window.hwnd)
            self._mouse = Mouse(PostMessageBackend(self._window.hwnd, rng), abort, rng)
        else:
            self._capture = ScreenCapture()
            self._mouse = Mouse(SendInputBackend(), abort, rng)
        log.info("Driving the game %s", "in the background" if background else "in front")
        self._ocr = TesseractOcr(
            str(tesseract),
            text_psm=config.ocr.text_psm,
            number_whitelist=config.ocr.number_whitelist,
            upscale=config.ocr.upscale,
        )
        self._debug_dir = Path(config.debug_dir)

    def focus(self) -> None:
        if self._background:
            self._window.show_without_focus()
        else:
            self._window.focus()

    def client_size(self) -> tuple[int, int]:
        return self._window.client_size()

    def grab(self, region: Rect) -> Image.Image:
        return self._capture.grab(self._locate(region))

    def read_text(self, region: Rect) -> str:
        return self._ocr.text(self.grab(region))

    def read_number(self, region: Rect) -> int | None:
        raw = self._ocr.number_raw(self.grab(region))
        log.debug("Number OCR %s: %r", list(region), raw)
        return parse_number(raw)

    def click(self, target: Rect) -> None:
        self._mouse.click_in(self._locate(target), before_press=self._ensure_reachable, press=not self._dry_run)

    def scroll(self, area: Rect, notches: int, notch_delay_ms: tuple[int, int]) -> None:
        # Scrolling spends nothing, so a dry run scrolls too; that keeps page 2 readable.
        self._mouse.scroll_in(self._locate(area), notches, notch_delay_ms, before_scroll=self._ensure_reachable)

    def save_debug(self, region: Rect, label: str, note: str) -> None:
        if not self._config.debug_captures:
            log.info("Debug capture %s not saved (off in release builds; set save_debug to turn it on): %s", label, note)
            return
        self._debug_dir.mkdir(parents=True, exist_ok=True)
        stem = self._debug_dir / f"{datetime.now():%Y%m%d-%H%M%S-%f}_{label}"
        try:
            self.grab(region).save(f"{stem}.png")
            self.grab(self._config.window_rect).save(f"{stem}_window.png")
        except Exception:
            log.exception("Couldn't save debug capture")
        Path(f"{stem}.txt").write_text(f"region: {list(region)}\n{note}\n", encoding="utf-8")
        log.info("Saved debug capture %s.png", stem)

    def inspect(self, out_dir: Path) -> list[tuple[str, str]]:
        """Capture the window and every configured region and OCR each one. For tuning the config."""
        out_dir.mkdir(parents=True, exist_ok=True)
        self.grab(self._config.window_rect).save(out_dir / "window.png")
        number_regions = {self._config.currency.gold_region, self._config.currency.skystones_region}
        results = []
        for label, rect in self._config.iter_rects():
            image = self.grab(rect)
            image.save(out_dir / f"{label}.png")
            text = f"number: {self._ocr.number_raw(image)!r}" if rect in number_regions else repr(self._ocr.text(image).strip())
            results.append((label, text))
        return results

    def _locate(self, region: Rect) -> Rect:
        """Config region → the coordinates capture and input use: the client area's in the background,
        the screen's in front. Regions are measured at `window_size`; the game scales its contents with
        its window, so they're scaled to the window's current size first. The size and position are read
        every time, so a window resized or moved during a run still works."""
        width, height = self._window.client_size()
        reference = self._config.window_size
        scaled = region.scaled(width / reference.width, height / reference.height)
        return scaled if self._background else self._window.to_screen(scaled)

    def close(self) -> None:
        self._capture.close()

    def _ensure_reachable(self) -> None:
        """Checked just before every click and scroll."""
        if self._background:
            # Messages still reach a window that's behind others, but not a closed one, and a
            # minimized one can't be watched to see what the click did.
            self._window.check_open()
            if self._window.is_minimized():
                raise StopRun(StopKind.ERROR, "The game window was minimized; stopped. Restore it and start again.")
            return
        if not self._window.is_foreground():
            raise StopRun(StopKind.ERROR, "The game window lost focus; stopped so clicks don't land in another app")
