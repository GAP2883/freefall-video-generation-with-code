#!/usr/bin/env python3
"""FCE V6 — photograph-first Vrindavan environment renderer.

Unlike V3–V5, V6 does not draw synthetic trees, temples, water or ghats.
It uses one real, locally stored Vrindavan photograph as the complete scene
plate, then applies restrained photographic finishing. No network or model
weights are used at render time. Missing photo assets are a hard error.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

RESAMPLE = Image.Resampling.LANCZOS
MAX_SOURCE_BYTES = 25 * 1024 * 1024


def choose_source(root: Path, requested: str) -> Path:
    names = {
        "ghat": ("ghat.jpg", "ghat.jpeg", "ghat.png", "ghat.webp"),
        "distant_bank": ("distant_bank.jpg", "distant_bank.jpeg",
                         "distant_bank.png", "distant_bank.webp"),
    }
    order = ("ghat", "distant_bank") if requested == "auto" else (requested,)
    for key in order:
        for name in names[key]:
            candidate = root / name
            if candidate.is_file():
                size = candidate.stat().st_size
                if size <= 0 or size > MAX_SOURCE_BYTES:
                    raise ValueError(f"Source image size is invalid: {candidate} ({size} bytes)")
                return candidate
    expected = "ghat.jpg or distant_bank.jpg" if requested == "auto" else names[requested][0]
    raise FileNotFoundError(
        f"PHOTO_SOURCE_REQUIRED: place {expected} in {root}. "
        "V6 intentionally has no procedural fallback."
    )


def load_plate(path: Path, size: tuple[int, int], focal: tuple[float, float]) -> Image.Image:
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    if image.width < 320 or image.height < 240:
        raise ValueError(f"Source photograph is too small: {image.size}")
    # Crop once from a single photograph. This avoids mismatched horizons,
    # duplicated water and the hard polygon seams in the previous versions.
    return ImageOps.fit(image, size, method=RESAMPLE, centering=focal)


def finish_photo(image: Image.Image, look: str, detail: float, grain: float, seed: int) -> Image.Image:
    arr = np.asarray(image, dtype=np.float32).copy()
    h, w = arr.shape[:2]
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # Very mild tonal shaping; preserve the source photograph's actual colours.
    luminance = arr @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    shadow = np.clip((145.0 - luminance) / 145.0, 0.0, 1.0)
    highlight = np.clip((luminance - 105.0) / 150.0, 0.0, 1.0)
    if look in ("dawn", "cinematic"):
        arr += shadow[:, :, None] * np.array([1.0, 1.1, 1.8], dtype=np.float32)
        arr += highlight[:, :, None] * np.array([2.2, 1.0, -1.0], dtype=np.float32)
        warm_horizon = np.exp(-((y - 0.70) / 0.34) ** 2) * 0.10
        arr += warm_horizon[:, :, None] * np.array([13.0, 5.0, -3.0], dtype=np.float32)
    if look == "cinematic":
        # Restrained edge falloff, not a heavy artificial vignette.
        nx = (x - 0.5) / 0.72
        ny = (y - 0.5) / 0.78
        falloff = np.clip(1.0 - 0.075 * (nx * nx + ny * ny), 0.88, 1.0)
        arr *= falloff[:, :, None]

    out = Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB")
    out = ImageEnhance.Color(out).enhance(0.98 if look == "neutral" else 1.025)
    out = ImageEnhance.Contrast(out).enhance(1.035 if look == "neutral" else 1.055)

    if detail > 0:
        # Unsharp masking restores edge definition after resizing without
        # painting fake geometry or importing detail from unrelated photos.
        radius = max(0.8, min(2.2, min(w, h) / 600.0))
        blurred = out.filter(ImageFilter.GaussianBlur(radius))
        out = Image.blend(out, ImageChops_difference_boost(out, blurred), min(0.48, detail * 0.40))

    if grain > 0:
        rng = np.random.default_rng(seed)
        pixels = np.asarray(out, dtype=np.float32)
        noise = rng.normal(0.0, grain, (h, w, 1)).astype(np.float32)
        out = Image.fromarray(np.uint8(np.clip(pixels + noise, 0, 255)), "RGB")
    return out


def ImageChops_difference_boost(original: Image.Image, blurred: Image.Image) -> Image.Image:
    # Equivalent to a gentle unsharp mask, implemented with NumPy to keep
    # the output predictable across Pillow versions.
    a = np.asarray(original, dtype=np.float32)
    b = np.asarray(blurred, dtype=np.float32)
    return Image.fromarray(np.uint8(np.clip(a + (a - b) * 1.35, 0, 255)), "RGB")


def render(args: argparse.Namespace) -> dict:
    root = Path(args.assets_dir).expanduser()
    source = choose_source(root, args.source)
    image = load_plate(source, (args.width, args.height), (args.focal_x, args.focal_y))
    image = finish_photo(image, args.look, args.detail, args.grain, args.seed)
    output = Path(args.output).expanduser()
    if output.exists() and not args.force:
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, "PNG", optimize=True)
    return {
        "status": "FCE_V6_RENDER_OK",
        "mode": "SINGLE_PHOTOGRAPH_BASE_PLATE",
        "source": str(source.resolve()),
        "output": str(output.resolve()),
        "width": args.width,
        "height": args.height,
        "bytes": output.stat().st_size,
        "look": args.look,
        "detail": args.detail,
        "grain": args.grain,
        "synthetic_geometry": False,
        "procedural_fallback": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="exports/environment-vrindavan-v6.png")
    parser.add_argument("--assets-dir", default="assets/environment/v4")
    parser.add_argument("--source", choices=("auto", "ghat", "distant_bank"), default="auto")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--focal-x", type=float, default=0.5)
    parser.add_argument("--focal-y", type=float, default=0.62)
    parser.add_argument("--look", choices=("neutral", "dawn", "cinematic"), default="dawn")
    parser.add_argument("--detail", type=float, default=0.55)
    parser.add_argument("--grain", type=float, default=0.45)
    parser.add_argument("--seed", type=int, default=23)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not (640 <= args.width <= 2560 and 360 <= args.height <= 1440):
        parser.error("resolution must be between 640x360 and 2560x1440")
    if not (0.0 <= args.focal_x <= 1.0 and 0.0 <= args.focal_y <= 1.0):
        parser.error("focal coordinates must be between 0 and 1")
    if not (0.0 <= args.detail <= 1.2 and 0.0 <= args.grain <= 2.0):
        parser.error("detail must be 0–1.2 and grain 0–2")
    try:
        print(json.dumps(render(args), indent=2))
    except (FileNotFoundError, ValueError, OSError) as exc:
        raise SystemExit(str(exc))


if __name__ == "__main__":
    main()
