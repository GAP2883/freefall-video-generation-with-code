#!/usr/bin/env python3
"""FCE V7 — original procedural Vrindavan river dawn.

Built on V3's original procedural composition and V5's region-aware detail
principle. No photographs, downloaded textures, model weights, or network
access are used. Pillow + NumPy only; intended for bounded Termux rendering.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

MAX_W, MAX_H = 2560, 1440


def load_v3():
    path = Path(__file__).resolve().parent / "environment_renderer_v3.py"
    if not path.is_file():
        raise FileNotFoundError("V7 needs environment_renderer_v3.py beside this file")
    spec = importlib.util.spec_from_file_location("fce_v7_v3_base", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load V3 base renderer")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fractal_noise(w: int, h: int, seed: int, scales=(4, 9, 19, 39, 79, 157, 313)):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    total = 0.0
    for i, scale in enumerate(scales):
        sw, sh = max(2, w // scale), max(2, h // scale)
        small = Image.fromarray(rng.integers(0, 256, (sh, sw), dtype=np.uint8))
        layer = np.asarray(small.resize((w, h), Image.Resampling.BICUBIC), np.float32) / 255.0
        weight = 1.0 / (1.85 ** i)
        out += layer * weight
        total += weight
    return out / total


def foliage_detail(image: Image.Image, seed: int) -> Image.Image:
    """Add clustered, scale-aware canopy variation without photo textures."""
    w, h = image.size
    arr = np.asarray(image.convert("RGB"), np.float32).copy()
    n = fractal_noise(w, h, seed + 301, (5, 10, 20, 40, 80, 160, 320))
    # Canopy framing zones follow V3's left/right tree masses.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    left = np.exp(-(((xx - w * .055) / (w * .115)) ** 2 + ((yy - h * .39) / (h * .31)) ** 2) * 1.5)
    right = np.exp(-(((xx - w * .965) / (w * .13)) ** 2 + ((yy - h * .34) / (h * .34)) ** 2) * 1.5)
    canopy = np.clip((left + right) * 0.78, 0, 1)
    clusters = np.clip((n - .43) * 2.8, 0, 1) * canopy
    fine = fractal_noise(w, h, seed + 302, (2, 4, 8, 16, 32))
    # Directional dawn light: brighter upper/river-facing leaf edges.
    light = np.clip(.58 + (1 - yy / max(1, h)) * .24 + (xx / max(1, w)) * .10, .45, .95)
    arr[:, :, 0] += clusters * (8 + fine * 7) * light
    arr[:, :, 1] += clusters * (13 + fine * 10) * light
    arr[:, :, 2] += clusters * (4 + fine * 4) * light
    # Deepen gaps between leaf masses; avoid uniform stippling.
    gaps = np.clip((.40 - n) * 1.8, 0, 1) * canopy
    arr -= gaps[:, :, None] * np.array([8, 10, 7], np.float32)
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB")


def water_detail(image: Image.Image, seed: int) -> Image.Image:
    """Layer anisotropic, perspective-scaled ripples and broken sun glints."""
    w, h = image.size
    arr = np.asarray(image.convert("RGB"), np.float32).copy()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = yy / max(1, h)
    water = np.clip((v - .565) / .435, 0, 1)
    if not np.any(water):
        return image
    n = fractal_noise(w, h, seed + 411, (4, 8, 16, 32, 64, 128, 256))
    # Wave bands compress toward the horizon and widen toward camera.
    phase = (v * 245.0 + np.sin(xx / max(1, w) * 29 + v * 13) * 2.8 + n * 5.5)
    broad = np.sin(phase * 2 * np.pi)
    micro = np.sin(v * 1250 + np.sin(xx / max(1, w) * 91) * 2.1 + n * 9)
    ripples = broad * (2.0 + water * 4.8) + micro * (0.7 + water * 1.7)
    # Broken reflection path aligned with the V3 sun at x ~= .70.
    width = .004 + water * .075
    path = np.exp(-((xx / max(1, w) - .70) / width) ** 2)
    broken = np.clip((np.sin(phase * 1.63 + n * 17) - .30) * 1.55, 0, 1)
    glints = path * broken * water
    arr += ripples[:, :, None] * np.array([.9, 1.0, .92], np.float32)
    arr += glints[:, :, None] * np.array([23, 15, 7], np.float32)
    # Fine cool depth variation, strongest away from the reflection.
    arr += ((n - .5) * 5.5 * water)[:, :, None] * np.array([.65, 1.0, 1.0], np.float32)
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB")


def ghat_masonry(image: Image.Image, seed: int) -> Image.Image:
    """Add perspective-aware irregular stone joints and worn damp variation."""
    w, h = image.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed + 521)
    sx, sy = w / 1920.0, h / 1080.0
    # Masonry on the left landing and right steps; joint spacing shrinks in depth.
    for side in ("left", "right"):
        rows = 17
        for row in range(rows):
            t = row / (rows - 1)
            y = int((.79 + t * .205) * h) if side == "left" else int((.68 + t * .315) * h)
            perspective = .35 + t * 1.15
            if side == "left":
                x0, x1 = 0, int(w * (.39 + t * .06))
            else:
                x0, x1 = int(w * (.82 - t * .025)), w
            step = max(12, int(90 * sx * perspective))
            offset = int(rng.integers(0, max(1, step)))
            x = x0 - offset
            while x < x1:
                xx = x + int(step * rng.uniform(.72, 1.28))
                alpha = int(rng.integers(15, 43))
                col = (34, 29, 24, alpha) if rng.random() < .58 else (226, 181, 137, alpha // 2)
                d.line((x, y, min(x1, xx), y + int(rng.integers(-1, 2))), fill=col, width=max(1, int(sx)))
                x = xx
    layer = layer.filter(ImageFilter.GaussianBlur(max(.25, sx * .45)))
    base = image.convert("RGBA")
    return Image.alpha_composite(base, layer).convert("RGB")


def atmosphere_finish(image: Image.Image, seed: int) -> Image.Image:
    w, h = image.size
    arr = np.asarray(image.convert("RGB"), np.float32).copy()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Soft atmospheric veil over distant bank, not a flat global haze.
    horizon = np.exp(-((yy / max(1, h) - .575) / .045) ** 2)
    veil = horizon * .075
    haze_color = np.array([218, 183, 151], np.float32)
    arr = arr * (1 - veil[:, :, None]) + haze_color[None, None, :] * veil[:, :, None]
    # Fine procedural material grain; reduce in sky to avoid dirty gradients.
    grain = np.random.default_rng(seed + 601).normal(0, .72, (h, w)).astype(np.float32)
    sky_mask = np.clip((yy / max(1, h) - .30) * 3.2, 0, 1)
    arr += (grain * sky_mask)[:, :, None]
    out = Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB")
    out = ImageEnhance.Contrast(out).enhance(1.045)
    out = ImageEnhance.Color(out).enhance(.96)
    return out


def render(width: int, height: int, seed: int) -> Image.Image:
    v3 = load_v3()
    # V3 supplies the original sky, sun, river, temple, distant bank and ghat layout.
    scene = v3.render(width, height, seed).convert("RGB")
    # V5's strongest idea retained: detail is region-specific and never imports
    # a source photograph's geometry, colour cast, horizon or pixels.
    scene = foliage_detail(scene, seed)
    scene = water_detail(scene, seed)
    scene = ghat_masonry(scene, seed)
    scene = atmosphere_finish(scene, seed)
    return scene


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="exports/environment-vrindavan-v7-original.png")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--seed", type=int, default=23)
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    if not (640 <= a.width <= MAX_W and 360 <= a.height <= MAX_H):
        p.error(f"resolution must be between 640x360 and {MAX_W}x{MAX_H}")
    out = Path(a.output).expanduser()
    if out.exists() and not a.force:
        raise SystemExit(f"Refusing to overwrite existing file: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    image = render(a.width, a.height, a.seed)
    image.save(out, "PNG", optimize=True)
    print(json.dumps({
        "status": "FCE_V7_RENDER_OK",
        "mode": "ORIGINAL_PROCEDURAL_V3_BASE_PLUS_V7_DETAIL",
        "source_photographs": False,
        "network_required": False,
        "output": str(out.resolve()),
        "width": a.width,
        "height": a.height,
        "bytes": out.stat().st_size,
        "seed": a.seed,
    }, indent=2))


if __name__ == "__main__":
    main()
