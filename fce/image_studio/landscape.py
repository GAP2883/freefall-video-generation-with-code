from __future__ import annotations
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def generate_landscape(output: Path, width: int = 1280, height: int = 720, seed: int = 17) -> Path:
    if width < 320 or height < 320 or width > 1920 or height > 1920:
        raise ValueError("Image dimensions must be between 320 and 1920 pixels.")
    rng = np.random.default_rng(seed)
    # Smooth dusk-to-dawn sky gradient, computed row-wise.
    top = np.array([17, 31, 69], dtype=np.float32)
    horizon = np.array([239, 130, 91], dtype=np.float32)
    t = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    sky = (top[None, :] * (1 - t) + horizon[None, :] * t).astype(np.uint8)
    pixels = np.repeat(sky[:, None, :], width, axis=1)
    img = Image.fromarray(pixels, "RGB").convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")

    # Soft atmospheric glow around the sun.
    glow = Image.new("RGBA", (width, height), (0,0,0,0))
    gd = ImageDraw.Draw(glow)
    sx, sy = int(width * 0.73), int(height * 0.48)
    radius = int(min(width, height) * 0.16)
    for r in range(radius, 0, -8):
        alpha = int(2 + 18 * (1 - r / radius))
        gd.ellipse((sx-r, sy-r, sx+r, sy+r), fill=(255, 190, 124, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(max(8, radius // 5)))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img, "RGBA")
    draw.ellipse((sx-42, sy-42, sx+42, sy+42), fill=(255, 222, 166, 245))

    # Distant ridges.
    def ridge(base_y, amp, color, phase, roughness):
        points = [(0, height)]
        xs = np.linspace(0, width, 90)
        noise = rng.normal(0, roughness, len(xs))
        for x, n in zip(xs, noise):
            y = base_y + math.sin(x / width * math.pi * 3 + phase) * amp + n
            points.append((int(x), int(y)))
        points.append((width, height))
        draw.polygon(points, fill=color)

    ridge(int(height*.59), height*.09, (56, 72, 104, 255), 0.7, height*.018)
    ridge(int(height*.66), height*.08, (37, 66, 83, 255), 2.0, height*.02)
    ridge(int(height*.74), height*.06, (23, 53, 62, 255), 4.1, height*.018)

    # Forest silhouettes, varied tree heights.
    forest = Image.new("RGBA", (width, height), (0,0,0,0))
    fd = ImageDraw.Draw(forest)
    x = -10
    while x < width + 20:
        tree_h = int(rng.integers(int(height*.07), int(height*.17)))
        base = int(height*.79)
        trunk_w = int(rng.integers(4, 9))
        fd.rectangle((x, base-tree_h//3, x+trunk_w, base), fill=(10, 37, 39, 255))
        for j in range(3):
            yy = base - tree_h + j * tree_h // 4
            half = int(tree_h * (0.28 - j*.035))
            fd.polygon([(x+trunk_w//2, yy), (x-half, yy+tree_h//2), (x+trunk_w+half, yy+tree_h//2)],
                       fill=(11, 48 + j*5, 43, 255))
        x += int(rng.integers(14, 28))
    img = Image.alpha_composite(img, forest)

    # River / reflective foreground.
    foreground = Image.new("RGBA", (width, height), (0,0,0,0))
    f = ImageDraw.Draw(foreground)
    y0 = int(height*.79)
    f.polygon([(int(width*.43), y0), (int(width*.59), y0), (int(width*.88), height),
               (int(width*.08), height)], fill=(18, 70, 83, 255))
    # Reflective streaks.
    for i in range(90):
        yy = int(rng.integers(y0+5, height))
        center = width*.51 + (yy-y0)*0.10
        span = max(8, int((yy-y0)*rng.uniform(.08,.45)))
        xx = int(center + rng.normal(0, span*.5))
        length = int(rng.integers(5, max(8, span)))
        col = (255, int(rng.integers(125, 190)), 120, int(rng.integers(20, 90)))
        f.line((xx, yy, xx+length, yy), fill=col, width=int(rng.integers(1,4)))
    img = Image.alpha_composite(img, foreground)

    # Gentle vignette and subtle grain.
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    yy, xx = np.mgrid[0:height, 0:width]
    nx = (xx - width/2)/(width/2)
    ny = (yy - height/2)/(height/2)
    vignette = np.clip(1 - .20*(nx*nx + ny*ny), .72, 1.0)
    grain = rng.normal(0, 1.25, (height, width, 1))
    arr = np.clip(arr * vignette[..., None] + grain, 0, 255).astype(np.uint8)
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, "RGB").save(output, quality=95)
    return output
