#!/usr/bin/env python3
"""Freefall Cinematic Engine V5 — V3 scene structure + restrained V4 photo detail.

V3 remains the complete composition and lighting foundation. V4 photographs are
used only as subtle high-frequency texture sources inside V3-defined regions;
their geometry, horizon, colour cast and large shapes are NOT pasted over V3.
This avoids the mismatched horizons and cutout-like layers seen in V4.

Optional assets in assets/environment/v4/: sky.jpg, water.jpg, distant_bank.jpg.
Pillow + NumPy only. Fully offline at render time.
"""
from __future__ import annotations
import argparse, importlib.util
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RESAMPLE = Image.Resampling.LANCZOS

def load_v3():
    path = Path(__file__).resolve().parent / "environment_renderer_v3.py"
    if not path.is_file():
        raise FileNotFoundError("Missing environment_renderer_v3.py")
    spec = importlib.util.spec_from_file_location("fce_v3_for_v5", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def cover(path: Path, size: tuple[int, int], focal=(.5, .5)):
    im = Image.open(path).convert("RGB")
    W, H = size
    scale = max(W / im.width, H / im.height)
    nw, nh = round(im.width * scale), round(im.height * scale)
    im = im.resize((nw, nh), RESAMPLE)
    left = max(0, min(nw-W, round((nw-W)*focal[0])))
    top = max(0, min(nh-H, round((nh-H)*focal[1])))
    return im.crop((left, top, left+W, top+H))

def region_mask(size, top, bottom, feather):
    w, h = size
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.rectangle((0, int(h*top), w, int(h*bottom)), fill=255)
    return m.filter(ImageFilter.GaussianBlur(max(1, feather)))

def add_photo_detail(base, photo_path, strength, top, bottom, feather, focal):
    """Transfer only monochrome high-frequency detail; preserve V3 colour/layout."""
    w, h = base.size
    photo = cover(photo_path, (w, h), focal)
    src = np.asarray(photo, dtype=np.float32)
    low = np.asarray(photo.filter(ImageFilter.GaussianBlur(max(2, w//180))), dtype=np.float32)
    # Luminance detail avoids importing the source photograph's colour cast.
    detail = ((src-low) @ np.array([.2126, .7152, .0722], np.float32))
    # Limit outlier texture so JPEG blocks or sharp edges cannot dominate.
    detail = np.clip(detail, -22.0, 22.0)
    arr = np.asarray(base.convert("RGB"), dtype=np.float32).copy()
    mask = np.asarray(region_mask((w, h), top, bottom, feather), dtype=np.float32) / 255.0
    gain = strength * mask
    arr += detail[:, :, None] * gain[:, :, None]
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB")

def render(width, height, seed, assets_dir, strength):
    v3 = load_v3()
    scene = v3.render(width, height, seed).convert("RGB")
    root = Path(assets_dir).expanduser()
    used = []
    # Keep the V3 sky as the dominant image; borrow only fine cloud texture.
    candidates = [
        ("sky", .50, .00, .53, (.5, .48)),
        ("distant_bank", .40, .50, .61, (.5, .58)),
        ("water", 1.00, .575, 1.00, (.5, .45)),
    ]
    for name, relative_gain, top, bottom, focal in candidates:
        path = next((root/(name+ext) for ext in (".jpg", ".jpeg", ".png", ".webp")
                     if (root/(name+ext)).is_file()), None)
        if path is None:
            continue
        scene = add_photo_detail(scene, path, strength*relative_gain,
                                 top, bottom, max(3, height//100), focal)
        used.append(path.name)
    return scene, used

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="exports/environment-vrindavan-v5-hybrid.png")
    p.add_argument("--assets-dir", default="assets/environment/v4")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--seed", type=int, default=23)
    p.add_argument("--photo-strength", type=float, default=.55)
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    if not (640 <= a.width <= 2560 and 360 <= a.height <= 1440):
        p.error("resolution must be between 640x360 and 2560x1440")
    if not (0 <= a.photo_strength <= 1.5):
        p.error("--photo-strength must be between 0 and 1.5")
    out = Path(a.output).expanduser()
    if out.exists() and not a.force:
        raise SystemExit(f"Refusing to overwrite existing file: {out}")
    im, used = render(a.width, a.height, a.seed, a.assets_dir, a.photo_strength)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG", optimize=True)
    print(f"ENVIRONMENT_V5_RENDER_OK path={out.resolve()} size={a.width}x{a.height} bytes={out.stat().st_size}")
    print("BASE=V3_COMPOSITION_AND_LIGHTING")
    print("PHOTO_DETAIL_USED="+(",".join(used) if used else "none; pure V3 base"))
    print(f"PHOTO_STRENGTH={a.photo_strength}")

if __name__ == "__main__":
    main()
