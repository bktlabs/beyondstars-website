#!/usr/bin/env python3
"""Serve the site locally and check it in headless Chromium.

Takes screenshots (desktop, mobile, reduced motion), verifies that the page
background and the edges of the sky imagery are pure #000000, and reports
console errors, failed requests, horizontal overflow and page weight.

Usage (from the repository root):
  .venv/bin/python tools/check_site.py            # checks + screenshots into /tmp/bts-shots
  .venv/bin/python tools/check_site.py --docs     # also refresh docs/screenshots/
"""

from __future__ import annotations

import functools
import http.server
import io
import pathlib
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = pathlib.Path("/tmp/bts-shots")
DOCS = ROOT / "docs" / "screenshots"
PUBLIC = ["index.html", "404.html", "CNAME", "robots.txt", "sitemap.xml", "site.webmanifest",
          "favicon.svg", "favicon-32.png", "apple-touch-icon.png", "icon-192.png",
          "icon-512.png", "assets"]

VIEWPORTS = {
    "desktop": dict(viewport={"width": 1440, "height": 900}, device_scale_factor=1),
    "mobile": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                   is_mobile=True, has_touch=True),
}


def serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # noqa: D401 - silence request logging
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def black_border(png: bytes) -> tuple[int, tuple[int, int, int]]:
    """Max channel value on the outermost 2-pixel frame, and the top-left pixel."""
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    px = im.load()
    worst = 0
    for x in range(w):
        for y in (0, 1, h - 2, h - 1):
            worst = max(worst, *px[x, y])
    for y in range(h):
        for x in (0, 1, w - 2, w - 1):
            worst = max(worst, *px[x, y])
    return worst, px[0, 0]


FOCUS_STATE = """() => {
  const el = document.activeElement;
  const header = document.querySelector('.masthead');
  let shown = false;
  if (el && el !== document.body) {
    const r = el.getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    shown = r.width > 0 && !!hit && (hit === el || el.contains(hit));
  }
  return {
    text: el ? (el.innerText || '').trim().replace(/\\s+/g, ' ').toLowerCase() : '',
    inHeader: !!el && header.contains(el),
    shown: shown,
    open: document.querySelector('.menu-toggle').getAttribute('aria-expanded'),
    inert: [...document.body.children].filter(c => c.hasAttribute('inert')).length,
    locked: document.body.classList.contains('menu-open'),
  };
}"""


def check_menu_keyboard(page) -> list[str]:
    """Keyboard-only use of the mobile overlay menu; returns a list of problems."""
    issues: list[str] = []
    state = lambda: page.evaluate(FOCUS_STATE)  # noqa: E731

    def open_menu() -> None:
        page.focus(".menu-toggle")
        page.keyboard.press("Enter")

    # Opening moves focus to the first link; Tab pressed at once stays in the menu.
    open_menu()
    first = state()
    if first["open"] != "true" or first["text"] != "the vision":
        issues.append(f"focus after opening: {first}")
    if not first["inert"] or not first["locked"]:
        issues.append("page behind the overlay not inert / scroll-locked")
    page.keyboard.press("Tab")
    if state()["text"] != "beyond one":
        issues.append(f"immediate Tab: {state()}")
    page.wait_for_timeout(1200)
    # Forward and backward traversal never leaves the visible header controls.
    for key in ["Tab"] * 8 + ["Shift+Tab"] * 8:
        page.keyboard.press(key)
        st = state()
        if not (st["inHeader"] and st["shown"]):
            issues.append(f"{key} reached hidden/outside control: {st}")
            break
    # Escape closes and returns focus to the toggle.
    page.keyboard.press("Escape")
    st = state()
    if st["open"] != "false" or st["text"] != "menu" or st["inert"] or st["locked"]:
        issues.append(f"after Escape: {st}")
    # Activating a link closes the menu and navigates.
    open_menu()
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    st = state()
    if st["open"] != "false" or st["inert"] or st["locked"] or not page.url.endswith("#beyond-one"):
        issues.append(f"after link activation: {st} {page.url}")
    # Widening the viewport releases the menu.
    page.evaluate("window.scrollTo(0, 0)")
    open_menu()
    page.set_viewport_size({"width": 1024, "height": 844})
    page.wait_for_timeout(300)
    st = state()
    if st["open"] != "false" or st["inert"] or st["locked"]:
        issues.append(f"after widening: {st}")
    page.set_viewport_size(VIEWPORTS["mobile"]["viewport"])
    return issues


def main() -> int:
    write_docs = "--docs" in sys.argv
    TMP.mkdir(parents=True, exist_ok=True)
    srv, url = serve()
    problems: list[str] = []

    # sky images: every edge must be exact black
    for f in sorted((ROOT / "assets/img").glob("sky-*")):
        im = Image.open(f).convert("RGB")
        w, h = im.size
        edge = [im.getpixel((x, y)) for x in range(w) for y in (0, h - 1)]
        edge += [im.getpixel((x, y)) for y in range(h) for x in (0, w - 1)]
        mx = max(max(p) for p in edge)
        print(f"image {f.name}: {w}x{h}, max edge value {mx}, metadata keys {sorted(im.info)}")
        if mx != 0:
            problems.append(f"{f.name} edge not black ({mx})")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, opts in VIEWPORTS.items():
            for motion in ("no-preference", "reduce"):
                ctx = browser.new_context(reduced_motion=motion, **opts)
                page = ctx.new_page()
                errors: list[str] = []
                failed: list[str] = []
                page.on("console", lambda m: m.type == "error" and errors.append(m.text))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("requestfailed", lambda r: failed.append(r.url))

                page.goto(url, wait_until="networkidle")
                page.wait_for_timeout(5500 if motion == "no-preference" else 600)
                weight = page.evaluate(
                    "performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'))"
                    ".reduce((t, e) => t + (e.encodedBodySize || 0), 0)")
                tag = f"{name}{'-reduced' if motion == 'reduce' else ''}"

                bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
                html_bg = page.evaluate("getComputedStyle(document.documentElement).backgroundColor")
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth - document.documentElement.clientWidth")
                hero = page.screenshot()
                (TMP / f"{tag}-hero.png").write_bytes(hero)
                worst, corner = black_border(hero)

                # scroll through the page so every reveal triggers, then capture it whole
                height = page.evaluate("document.documentElement.scrollHeight")
                y = 0
                while y < height:
                    page.evaluate(f"window.scrollTo(0, {y})")
                    page.wait_for_timeout(120)
                    y += opts["viewport"]["height"] // 2
                page.wait_for_timeout(2600 if motion == "no-preference" else 300)
                hidden = page.evaluate(
                    "[...document.querySelectorAll('.reveal')].filter(e => getComputedStyle(e).opacity < 0.99).length")
                # pin the fixed header to the top so it is not repeated mid-page
                page.evaluate("document.querySelector('.masthead').style.position = 'absolute'")
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(300)
                full = page.screenshot(full_page=True)
                (TMP / f"{tag}-full.png").write_bytes(full)
                fworst, _ = black_border(full)
                # rows where each sky layer begins and ends must be pure black,
                # i.e. the imagery has no visible top/bottom boundary on the page
                boxes = page.evaluate(
                    "[...document.querySelectorAll('.sky')].map(e => {const r = e.getBoundingClientRect();"
                    " return [r.top + scrollY, r.bottom + scrollY]})")
                fim = Image.open(io.BytesIO(full)).convert("RGB")
                dpr = opts["device_scale_factor"]
                sky_edge = 0
                for top, bottom in boxes:
                    for yy in (top, bottom - 1):
                        row = round(yy * dpr)
                        if 0 <= row < fim.height:
                            band = fim.crop((0, row, fim.width, row + 1))
                            sky_edge = max(sky_edge, max(mx for _, mx in band.getextrema()))
                if sky_edge:
                    problems.append(f"{tag}: sky boundary row not black ({sky_edge})")

                print(f"{tag}: body bg {bg}, html bg {html_bg}, overflow-x {overflow}px, "
                      f"sky top/bottom boundary rows max {sky_edge}, corner {corner}, "
                      f"window-frame max {worst}/{fworst} (stars cropped by the window), "
                      f"hidden reveals {hidden}, initial load {weight / 1024:.0f} KiB, "
                      f"console errors {errors}, failed requests {failed}")
                if bg != "rgb(0, 0, 0)" or html_bg != "rgb(0, 0, 0)":
                    problems.append(f"{tag}: background not black")
                if overflow > 0:
                    problems.append(f"{tag}: horizontal overflow")
                if errors or failed:
                    problems.append(f"{tag}: errors {errors} {failed}")
                if hidden:
                    problems.append(f"{tag}: {hidden} sections never revealed")
                if corner != (0, 0, 0):
                    problems.append(f"{tag}: hero corner not black")

                if write_docs and motion == "no-preference":
                    DOCS.mkdir(parents=True, exist_ok=True)
                    for kind, data in (("hero", hero), ("full", full)):
                        im = Image.open(io.BytesIO(data)).convert("RGB")
                        if name == "mobile":
                            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
                        elif kind == "full":
                            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
                        im.save(DOCS / f"{name}-{kind}.jpg", "JPEG", quality=72,
                                optimize=True, progressive=True)
                ctx.close()

        # 404 page and mobile menu
        ctx = browser.new_context(**VIEWPORTS["mobile"])
        page = ctx.new_page()
        page.goto(url + "missing-page")
        page.goto(url + "404.html")
        page.screenshot(path=str(TMP / "mobile-404.png"))
        page.goto(url, wait_until="networkidle")
        page.click(".menu-toggle")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(TMP / "mobile-menu.png"))
        ctx.close()
        for motion in ("no-preference", "reduce"):
            ctx = browser.new_context(**VIEWPORTS["mobile"], reduced_motion=motion)
            page = ctx.new_page()
            page.goto(url, wait_until="networkidle")
            issues = check_menu_keyboard(page)
            print(f"mobile menu keyboard ({motion}): {'ok' if not issues else issues}")
            problems.extend(f"mobile menu ({motion}): {i}" for i in issues)
            ctx.close()
        ctx.close()
        browser.close()
    srv.shutdown()

    total = 0
    for item in PUBLIC:
        path = ROOT / item
        files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file()]
        total += sum(f.stat().st_size for f in files)
    print(f"deployed files total: {total / 1024:.0f} KiB")

    print("PROBLEMS:" if problems else "all checks passed", *problems, sep="\n  ")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
