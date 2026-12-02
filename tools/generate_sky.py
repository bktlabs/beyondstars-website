#!/usr/bin/env python3
"""Procedural Milky Way renderer for the Beyond the Stars website.

Renders a band of the Milky Way as seen from Earth: thousands of individual
stars, faint unresolved starlight along the band and irregular dark dust
lanes. Every image fades to exact #000000 on all four edges, so it blends
into the page background without any visible boundary.

Output (written to assets/img/):
  sky-wide-2560.webp / .jpg   landscape, for desktop and tablets
  sky-wide-1440.webp          landscape, smaller screens / 1x displays
  sky-tall-1200.webp / .jpg   portrait, for phones
  sky-tall-800.webp           portrait, small phones

Usage (from the repository root, Python 3.10+):
  python3 -m venv .venv && .venv/bin/pip install numpy scipy pillow
  .venv/bin/python tools/generate_sky.py

The renders are deterministic (fixed seeds). No metadata is written into
the image files.
"""

from __future__ import annotations

import pathlib

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "img"


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm(rng: np.random.Generator, h: int, w: int, base: float, octaves: int,
        gain: float = 0.55) -> np.ndarray:
    """Fractal value noise in [0, 1], `base` = size in pixels of the largest feature."""
    acc = np.zeros((h, w), np.float32)
    amp, norm, size = 1.0, 0.0, base
    for _ in range(octaves):
        gh, gw = max(2, int(h / size) + 2), max(2, int(w / size) + 2)
        grid = rng.random((gh, gw)).astype(np.float32)
        layer = np.asarray(
            Image.fromarray(grid, mode="F").resize((w, h), Image.BICUBIC),
            dtype=np.float32)
        acc += amp * layer
        norm += amp
        amp *= gain
        size /= 2.0
    acc /= norm
    acc -= acc.min()
    acc /= max(acc.max(), 1e-6)
    return acc


def render(w: int, h: int, *, seed: int, angle_deg: float, center: tuple[float, float],
           core_u: float, band_width: float, n_band: int, n_field: int) -> np.ndarray:
    """Return a float RGB image (h, w, 3) in linear light, roughly in [0, 1]."""
    rng = np.random.default_rng(seed)
    scale = min(w, h)

    # --- band coordinates -------------------------------------------------
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = (xx - center[0] * w) / scale
    py = (yy - center[1] * h) / scale
    a = np.deg2rad(angle_deg)
    u = px * np.cos(a) + py * np.sin(a)          # along the band
    v = -px * np.sin(a) + py * np.cos(a)         # across the band

    # gentle curvature and a slow meander, so the band is not a ruler line
    meander = fbm(rng, h, w, base=scale * 0.9, octaves=3) - 0.5
    v = v - 0.05 * u * u - 0.06 * meander

    core = np.exp(-0.5 * ((u - core_u) / 0.32) ** 2)
    width = band_width * (1.0 + 0.55 * core)
    profile = np.exp(-0.5 * (v / width) ** 2) + 0.16 * np.exp(-0.5 * (v / (3.2 * width)) ** 2)
    along = 0.35 + 0.95 * core + 0.12 * np.exp(-0.5 * ((u + 0.9) / 0.5) ** 2)

    # --- star clouds (clumpy structure) -----------------------------------
    clouds = fbm(rng, h, w, base=scale * 0.16, octaves=6, gain=0.6)
    clouds = 0.45 + 0.9 * smoothstep(0.2, 0.9, clouds)

    # --- dust lanes: elongated along the band, concentrated near its spine
    # sample noise in band coordinates, stretched along u
    dn = fbm(rng, h, w, base=scale * 0.35, octaves=5)
    du = (u * 0.55 + 2.0) * scale * 0.9
    dv = (v * 2.4 + 2.0) * scale * 0.9
    dn_stretched = ndimage.map_coordinates(
        dn, [np.mod(dv, h - 1), np.mod(du, w - 1)], order=1, mode="wrap")
    rift_center = 0.18 * width * np.sin(u * 3.1 + 0.7)
    rift = np.exp(-0.5 * ((v - rift_center) / (0.32 * width)) ** 2) * smoothstep(-0.9, -0.2, u)
    dust = (0.55 + 0.45 * smoothstep(0.3, 0.75, dn_stretched)) * rift * (0.35 + 0.65 * core)
    dust += 0.3 * smoothstep(0.55, 0.9, dn_stretched) * profile
    transmission = np.clip(1.0 - 0.88 * dust, 0.06, 1.0)

    density = (profile * along * clouds).astype(np.float32)

    # --- stars ------------------------------------------------------------
    flux_r = np.zeros((h, w), np.float32)
    flux_g = np.zeros((h, w), np.float32)
    flux_b = np.zeros((h, w), np.float32)

    def splat(xs: np.ndarray, ys: np.ndarray, f: np.ndarray, tint: np.ndarray) -> None:
        x0 = np.floor(xs).astype(np.int64)
        y0 = np.floor(ys).astype(np.int64)
        fx, fy = xs - x0, ys - y0
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                            (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            xi = np.clip(x0 + dx, 0, w - 1)
            yi = np.clip(y0 + dy, 0, h - 1)
            ff = f * wgt
            np.add.at(flux_r, (yi, xi), ff * tint[:, 0])
            np.add.at(flux_g, (yi, xi), ff * tint[:, 1])
            np.add.at(flux_b, (yi, xi), ff * tint[:, 2])

    def tints(n: int) -> np.ndarray:
        # mostly neutral white, a few faintly warm or faintly cool stars
        t = rng.normal(0.0, 0.55, n).clip(-1.0, 1.0)
        warm = np.array([1.0, 0.86, 0.70], np.float32)
        white = np.array([1.0, 0.98, 0.95], np.float32)
        cool = np.array([0.86, 0.91, 1.0], np.float32)
        out = np.empty((n, 3), np.float32)
        pos = t >= 0
        out[pos] = white + (warm - white) * t[pos, None]
        out[~pos] = white + (cool - white) * (-t[~pos, None])
        return out

    def magnitudes(n: int, fmin: float, alpha: float, fmax: float) -> np.ndarray:
        return np.minimum(fmin * rng.random(n) ** (-1.0 / alpha), fmax).astype(np.float32)

    # band population, distributed according to density x transmission
    star_p = (density * (0.25 + 0.75 * transmission)).ravel().astype(np.float64)
    star_p /= star_p.sum()
    idx = rng.choice(star_p.size, size=n_band, p=star_p)
    ys = (idx // w) + rng.random(n_band)
    xs = (idx % w) + rng.random(n_band)
    f = magnitudes(n_band, 0.010, 1.7, 3.0)
    splat(xs, ys, f, tints(n_band))

    # field population: sparse stars everywhere in the sky
    xs = rng.random(n_field) * (w - 1)
    ys = rng.random(n_field) * (h - 1)
    f = magnitudes(n_field, 0.025, 1.3, 4.0)
    tf = tints(n_field)
    splat(xs, ys, f, tf)

    stars = np.stack([flux_r, flux_g, flux_b], axis=-1)
    # point spread: tight core plus a faint halo for the brightest stars
    psf_core = np.stack([ndimage.gaussian_filter(stars[..., c], 0.62) for c in range(3)], -1)
    hot = np.where(stars > 0.9, stars, 0.0)
    psf_halo = np.stack([ndimage.gaussian_filter(hot[..., c], 1.9) for c in range(3)], -1)
    star_img = psf_core * 2.2 + psf_halo * 0.35

    # --- unresolved starlight (the milky glow) -----------------------------
    grain = fbm(rng, h, w, base=scale * 0.05, octaves=4)
    glow = density * transmission * (0.55 + 0.45 * grain)
    glow = ndimage.gaussian_filter(glow, 1.2)
    glow_tint = np.array([1.0, 0.955, 0.89], np.float32)
    glow_img = glow[..., None] * glow_tint * 0.04

    # --- edges: everything dissolves to exact black -----------------------
    ex = xx / (w - 1)
    ey = yy / (h - 1)
    edge = (smoothstep(0.0, 0.16, ex) * smoothstep(0.0, 0.16, 1 - ex)
            * smoothstep(0.0, 0.2, ey) * smoothstep(0.0, 0.2, 1 - ey))
    r = np.sqrt(((ex - 0.5) / 0.62) ** 2 + ((ey - 0.5) / 0.62) ** 2)
    vignette = 1.0 - smoothstep(0.55, 1.0, r)
    star_mask = (edge * (0.35 + 0.65 * vignette))[..., None]
    glow_mask = (edge ** 1.6 * vignette)[..., None]

    return star_img * star_mask + glow_img * glow_mask


def encode(img: np.ndarray, exposure: float) -> np.ndarray:
    """Tone-map linear light to 8-bit sRGB with a hard black point."""
    x = 1.0 - np.exp(-img * exposure)
    x = np.clip((x - 0.004) / (1.0 - 0.004), 0.0, 1.0)    # keep empty sky at exact 0
    srgb = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)
    out = np.round(srgb * 255.0).astype(np.uint8)
    # guarantee a black frame regardless of rounding
    out[:2, :] = 0
    out[-2:, :] = 0
    out[:, :2] = 0
    out[:, -2:] = 0
    return out


def save(arr: np.ndarray, name: str, widths: list[int], jpeg_width: int | None) -> None:
    im = Image.fromarray(arr, "RGB")
    for wd in widths:
        ht = round(im.height * wd / im.width)
        sized = im if wd == im.width else im.resize((wd, ht), Image.LANCZOS)
        sized.save(OUT / f"{name}-{wd}.webp", "WEBP", quality=80, method=6)
        if wd == jpeg_width:
            sized.save(OUT / f"{name}-{wd}.jpg", "JPEG", quality=80, optimize=True,
                       progressive=True, subsampling=0)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    wide = render(2560, 1440, seed=7, angle_deg=-24, center=(0.5, 0.58), core_u=0.42,
                  band_width=0.06, n_band=300_000, n_field=7_000)
    save(encode(wide, 1.15), "sky-wide", [2560, 1440], jpeg_width=2560)

    tall = render(1200, 2134, seed=11, angle_deg=-62, center=(0.5, 0.56), core_u=0.32,
                  band_width=0.062, n_band=170_000, n_field=3_600)
    save(encode(tall, 1.15), "sky-tall", [1200, 800], jpeg_width=1200)


if __name__ == "__main__":
    main()
