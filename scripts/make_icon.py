"""Draws the app icon and builds src/e7shop/gui/e7shop.ico. Run it from WSL or Linux:

    python3 scripts/make_icon.py

The icon is two tapered refresh arrows around "E7", on a rounded cobalt tile. The script writes two
SVGs to packaging/icon/: e7shop.svg for 48 px and up, and e7shop-small.svg, with heavier arrows and
letters, for 16 to 32 px. It renders each size with rsvg-convert and packs them with icotool, so it
needs `sudo apt install librsvg2-bin icoutils`. The SVGs and the .ico are committed, so building the
exe doesn't need either tool: run this again only after changing the drawing.
"""

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SVG_DIR = ROOT / "packaging" / "icon"
ICO = ROOT / "src" / "e7shop" / "gui" / "e7shop.ico"

BACKGROUND = "#0B4F9C"
ARROWS = "#7FE3FF"
LETTERS = "#FFFFFF"

SMALL_SIZES = [16, 24, 32]
LARGE_SIZES = [48, 256]  # 256 is stored as PNG, the others as bitmaps

# The drawing is in a 100x100 box centred on (50, 50). Angles are in degrees, clockwise from 3 o'clock.
CENTRE = 50.0
E7_PATH = "M48 41 H37.5 V59 H48 M37.5 50 H46 M52 41 H64 L56 59"


def _point(radius: float, degrees: float) -> tuple[float, float]:
    a = math.radians(degrees)
    return CENTRE + radius * math.cos(a), CENTRE + radius * math.sin(a)


def _path(points: list[tuple[float, float]]) -> str:
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in points) + " Z"


def _arrow(rotation: float, small: bool) -> str:
    """One arrow: a crescent from a thin tail to a thick end, then a triangular head, clockwise."""
    radius, tail, body_end, head_base, head_tip = 30.0, 188.0, 302.0, 298.0, 338.0
    if small:
        min_half_width, max_half_width, head_in, head_out = 1.5, 10.0, 12.0, 18.0
    else:
        min_half_width, max_half_width, head_in, head_out = 0.6, 8.0, 11.0, 17.0
    outer, inner = [], []
    steps = 40
    for i in range(steps + 1):
        t = i / steps
        angle = tail + (body_end - tail) * t + rotation
        half_width = min_half_width + (max_half_width - min_half_width) * t**0.75
        outer.append(_point(radius + half_width, angle))
        inner.append(_point(radius - half_width, angle))
    head = [
        _point(radius - head_in, head_base + rotation),
        _point(radius + head_out, head_base + rotation),
        _point(radius + 1.5, head_tip + rotation),
    ]
    return _path(outer + inner[::-1]) + " " + _path(head)


def svg(small: bool) -> str:
    arrows = _arrow(0, small) + " " + _arrow(180, small)
    letter_width = 7 if small else 5
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">\n'
        f'  <rect width="100" height="100" rx="22" fill="{BACKGROUND}"/>\n'
        '  <g transform="translate(50 50) scale(0.88) translate(-50 -50)">\n'
        f'    <path fill="{ARROWS}" d="{arrows}"/>\n'
        f'    <path fill="none" stroke="{LETTERS}" stroke-width="{letter_width}" d="{E7_PATH}"/>\n'
        "  </g>\n"
        "</svg>\n"
    )


def main() -> int:
    missing = [tool for tool in ("rsvg-convert", "icotool") if not shutil.which(tool)]
    if missing:
        print(f"Missing {', '.join(missing)}: sudo apt install librsvg2-bin icoutils", file=sys.stderr)
        return 1
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    large_svg, small_svg = SVG_DIR / "e7shop.svg", SVG_DIR / "e7shop-small.svg"
    large_svg.write_text(svg(small=False), encoding="utf-8")
    small_svg.write_text(svg(small=True), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        pngs = {}
        for size in SMALL_SIZES + LARGE_SIZES:
            source = small_svg if size in SMALL_SIZES else large_svg
            pngs[size] = Path(tmp) / f"{size}.png"
            subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", pngs[size], source], check=True)
        bitmaps = [str(pngs[s]) for s in SMALL_SIZES + LARGE_SIZES if s != 256]
        subprocess.run(["icotool", "-c", "-o", ICO, *bitmaps, "-r", pngs[256]], check=True)
    print(f"Wrote {large_svg.relative_to(ROOT)}, {small_svg.relative_to(ROOT)} and {ICO.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
