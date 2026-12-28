"""Layered procedural scenery and bounded FFmpeg parallax rendering.

The generator keeps artwork as three RGBA planes so the renderer can move
background, middle-ground and foreground at different rates without allocating
full-resolution Python frame buffers.
"""
from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def generate_parallax_layers(output_dir: Path, width: int = 640,
                             height: int = 360, seed: int = 29) -> dict[str, Path]:
    """Create transparent background, middle and foreground layers."""
    if (width < 320 or height < 180 or width > 1280 or height > 720
            or width % 2 or height % 2):
        raise ValueError("Parallax canvas must be even-sized and within 320x180–1280x720.")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    # Background: dusk gradient, atmospheric glow and sun.
    t = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    top = np.array([12, 24, 55], dtype=np.float32)
    horizon = np.array([224, 116, 91], dtype=np.float32)
    sky = (top[None, :] * (1 - t) + horizon[None, :] * t).astype(np.uint8)
    bg = Image.fromarray(np.repeat(sky[:, None, :], width, axis=1), "RGB").convert("RGBA")
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    sx, sy, radius = int(width * .72), int(height * .43), int(height * .18)
    for r in range(radius, 0, -5):
        gd.ellipse((sx-r, sy-r, sx+r, sy+r),
                   fill=(255, 174, 119, max(2, int(22 * (1-r/radius)))))
    bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(max(5, radius//4))))
    ImageDraw.Draw(bg).ellipse((sx-16, sy-16, sx+16, sy+16),
                               fill=(255, 224, 174, 245))
    # Soft cloud wisps add scale and atmospheric depth without heavy assets.
    clouds = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(clouds)
    for cx, cy, span in ((.20, .27, .13), (.47, .20, .10), (.82, .31, .16)):
        x0, y0 = int(width*cx), int(height*cy)
        rx, ry = int(width*span), max(4, int(height*.018))
        cd.ellipse((x0-rx, y0-ry, x0+rx, y0+ry),
                   fill=(211, 183, 174, 30))
    bg = Image.alpha_composite(bg, clouds.filter(ImageFilter.GaussianBlur(9)))

    # Middle plane: distant ridges with transparent sky.
    mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    for base, amp, color, phase in (
        (.61, .055, (64, 78, 111, 255), .6),
        (.70, .060, (35, 68, 82, 255), 2.1),
    ):
        pts = [(0, height)]
        for x in np.linspace(0, width, 80):
            y = height * base + math.sin(x / width * math.pi * 3 + phase) * height * amp
            y += rng.normal(0, height * .006)
            pts.append((int(x), int(y)))
        pts.append((width, height))
        md.polygon(pts, fill=color)
    # Thin valley mist sits between the ridges and foreground.
    mist = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mist_draw = ImageDraw.Draw(mist)
    for band in range(3):
        yy = int(height*(.70 + band*.045))
        mist_draw.ellipse((-width*.12, yy-height*.025, width*1.12, yy+height*.025),
                          fill=(196, 211, 211, 22-band*4))
    mid = Image.alpha_composite(mid, mist.filter(ImageFilter.GaussianBlur(10)))

    # Foreground: tree silhouettes and a tapered river with restrained glints.
    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    base = int(height * .82)
    x = -8
    while x < width + 8:
        tree_h = int(rng.integers(max(18, int(height*.07)), max(20, int(height*.17))))
        trunk = int(rng.integers(3, 6))
        fd.rectangle((x, base-tree_h//3, x+trunk, base), fill=(8, 29, 34, 255))
        for tier in range(3):
            yy = base-tree_h + tier*tree_h//4
            half = int(tree_h*(.27-tier*.035))
            fd.polygon([(x+trunk//2, yy), (x-half, yy+tree_h//2),
                        (x+trunk+half, yy+tree_h//2)],
                       fill=(7, 43+tier*4, 40, 255))
        x += int(rng.integers(13, 24))
    water = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    wd = ImageDraw.Draw(water)
    y0 = int(height*.80)
    wd.polygon([(int(width*.46), y0), (int(width*.56), y0),
                (int(width*.88), height), (int(width*.12), height)],
               fill=(15, 65, 79, 235))
    for _ in range(65):
        yy = int(rng.integers(y0+2, height))
        span = max(5, int((yy-y0)*rng.uniform(.08, .42)))
        xx = int(width*.51 + (yy-y0)*.10 + rng.normal(0, span*.4))
        wd.line((xx, yy, xx+int(rng.integers(4, span+1)), yy),
                fill=(255, int(rng.integers(145, 205)), 142,
                      int(rng.integers(25, 100))), width=1)
    fg = Image.alpha_composite(fg, water)

    paths = {}
    for name, layer in (("background", bg), ("midground", mid), ("foreground", fg)):
        path = output_dir / f"{name}.png"
        layer.save(path, optimize=True)
        paths[name] = path
    return paths


def render_parallax_shot(layers: dict[str, Path], output: Path, width: int,
                         height: int, fps: int, frames: int, crf: int = 25, effects: list[str] | None = None) -> Path:
    """Render a parallax shot with bounded multi-plane camera movement."""
    if min(width, height, fps, frames) <= 0 or width > 1280 or height > 720 or fps > 30:
        raise ValueError("Invalid or over-limit parallax render settings.")
    if not 18 <= crf <= 30:
        raise ValueError("CRF must be between 18 and 30.")
    required = ("background", "midground", "foreground")
    if any(k not in layers or not Path(layers[k]).is_file() for k in required):
        raise FileNotFoundError("All three parallax layer PNGs are required.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for parallax rendering.")
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output}")
    duration = frames / fps
    margin = max(8, int(min(width, height) * .035))
    filters = []
    for idx, (name, speed) in enumerate((("background", .12), ("midground", .48), ("foreground", 1.0))):
        filters.append(
            f"[{idx}:v]scale={width+2*margin}:{height+2*margin},"
            f"crop={width}:{height}:"
            f"x='(iw-ow)/2+sin(t*0.32+{idx})*{margin*speed:.3f}':"
            f"y='(ih-oh)/2+cos(t*0.24+{idx})*{margin*speed*.35:.3f}',"
            f"format=rgba,setpts=PTS-STARTPTS[p{idx}]"
        )
    from fce.effects import build_effect_filters
    effect_filter = build_effect_filters(effects or [], width, height)
    filters += [
        "[p0][p1]overlay=shortest=1:format=auto[m1]",
        "[m1][p2]overlay=shortest=1:format=auto,"
        "drawbox=x='mod(t*48,w+48)-48':y='h*0.86':w=30:h=2:"
        "color=0xFFE3B5@0.28:t=fill,"
        "drawbox=x='mod(t*11+w*0.18,w)':y='h*0.31+sin(t*0.7)*h*0.015':"
        "w=2:h=2:color=0xFFE8C2@0.30:t=fill,"
        "drawbox=x='mod(t*7+w*0.63,w)':y='h*0.48+sin(t*0.5+1)*h*0.012':"
        "w=2:h=2:color=0xFFE8C2@0.24:t=fill,"
        "drawbox=x='mod(t*13+w*0.82,w)':y='h*0.67+sin(t*0.9+2)*h*0.014':"
        "w=2:h=2:color=0xFFE8C2@0.22:t=fill,"
        "eq=contrast=1.08:saturation=1.12:brightness=0.006,"
        "colorbalance=rs=0.012:bs=-0.010,vignette=PI/5,"
        "unsharp=5:5:0.22:3:3:0,noise=alls=1:allf=t+u,"
        (effect_filter + "," if effect_filter else "") + "format=yuv420p[vout]"
    ]
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    for name in required:
        cmd += ["-loop", "1", "-framerate", str(fps), "-t", f"{duration:.6f}",
                "-i", str(layers[name])]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]",
            "-frames:v", str(frames), "-an", "-c:v", "libx264",
            "-preset", "ultrafast", "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-r", str(fps), str(output)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0 or not output.is_file():
        raise RuntimeError(f"Parallax render failed: {(result.stderr or result.stdout)[-1200:]}")
    return output
