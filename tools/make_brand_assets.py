#!/usr/bin/env python3
"""Build favicon, touch icons and the Open Graph preview image.

- favicon.svg: a serif "B" (outlined from the bundled Cormorant Garamond font,
  so it needs no web font) with a single star just beyond it, on black.
- favicon-32.png, apple-touch-icon.png (180), icon-192.png, icon-512.png:
  rasterised from favicon.svg in headless Chromium.
- assets/img/og-image.jpg (1200x630): rendered from tools/og.html.

Usage (from the repository root):
  .venv/bin/pip install fonttools brotli pillow playwright
  .venv/bin/playwright install chromium
  .venv/bin/python tools/make_brand_assets.py

Images are re-encoded with Pillow so they carry no metadata.
"""

from __future__ import annotations

import io
import re
import pathlib

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


def favicon_svg() -> str:
    font = TTFont(ROOT / "assets/fonts/cormorant-garamond.woff2")
    glyph_set = font.getGlyphSet(location={"wght": 400})
    name = font.getBestCmap()[ord("B")]
    bp = BoundsPen(glyph_set)
    glyph_set[name].draw(bp)
    xmin, ymin, xmax, ymax = bp.bounds
    pen = SVGPathPen(glyph_set)
    glyph_set[name].draw(pen)
    # round coordinates to keep the file small
    path = re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.0f}", pen.getCommands())

    size = 64.0
    target_h = 38.0
    s = target_h / (ymax - ymin)
    gw = (xmax - xmin) * s
    tx = (size - gw) / 2 - xmin * s - 3.0       # nudge left to leave room for the star
    ty = (size + target_h) / 2 + ymin * s + 1.0  # baseline (y axis flipped)
    star_x = tx + xmax * s + 6.5
    star_y = ty - ymax * s - 1.5
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" fill="#000"/>'
        f'<path fill="#e4e1da" transform="translate({tx:.2f} {ty:.2f}) scale({s:.5f} {-s:.5f})" d="{path}"/>'
        f'<circle cx="{star_x:.2f}" cy="{star_y:.2f}" r="2.6" fill="#fff"/>'
        "</svg>\n"
    )


def save_png(png: bytes, dest: pathlib.Path, size: int | None = None) -> None:
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if size and im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    im.save(dest, "PNG", optimize=True)


def main() -> None:
    svg = favicon_svg()
    (ROOT / "favicon.svg").write_text(svg)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for px, name in ((32, "favicon-32.png"), (180, "apple-touch-icon.png"),
                         (192, "icon-192.png"), (512, "icon-512.png")):
            page = browser.new_page(viewport={"width": px, "height": px})
            page.set_content(
                "<html><body style='margin:0;background:#000'>"
                f"<img src='data:image/svg+xml;utf8,{svg.replace('#', '%23')}' "
                f"width='{px}' height='{px}' style='display:block'></body></html>")
            save_png(page.screenshot(), ROOT / name, px)
            page.close()

        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.goto((ROOT / "tools/og.html").as_uri())
        page.wait_for_timeout(600)
        im = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        im.save(ROOT / "assets/img/og-image.jpg", "JPEG", quality=86, optimize=True,
                progressive=True)
        browser.close()


if __name__ == "__main__":
    main()
