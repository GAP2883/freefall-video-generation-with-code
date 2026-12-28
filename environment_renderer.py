#!/usr/bin/env python3
"""Procedural, environment-only Vrindavan sunrise plate for Freefall Cinematic Engine.

Uses Pillow only. No network, model download, external image, or character assets.
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def vertical_gradient(size, stops):
    w, h = size
    im = Image.new("RGB", size)
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                t0, c0 = stops[i]
                t1, c1 = stops[i + 1]
                q = (t - t0) / max(1e-9, t1 - t0)
                color = tuple(int(lerp(c0[k], c1[k], q)) for k in range(3))
                break
        else:
            color = stops[-1][1]
        ImageDraw.Draw(im).line((0, y, w, y), fill=color)
    return im


def add_grain(image, amount=10, seed=7):
    rng = random.Random(seed)
    noise = Image.effect_noise(image.size, 32).convert("L")
    noise = noise.point(lambda p: int(lerp(112, 144, p / 255)))
    tint = Image.new("RGB", image.size, (132, 111, 88))
    tint.putalpha(noise.point(lambda p: int(abs(p - 128) * amount / 16)))
    return Image.alpha_composite(image.convert("RGBA"), tint).convert("RGB")


def glow_layer(size, center, radius, color, opacity):
    w, h = size
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    cx, cy = center
    d.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=opacity)
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.48))
    layer = Image.new("RGBA", size, color + (0,))
    layer.putalpha(mask)
    return layer


def make_tree(draw, rng, x, base_y, scale, palette):
    # Irregular trunk and branching limbs
    trunk = (int(x-8*scale), int(base_y-170*scale), int(x+10*scale), int(base_y+8*scale))
    draw.polygon([(x-5*scale,base_y),(x-10*scale,base_y-90*scale),
                  (x-35*scale,base_y-155*scale),(x-25*scale,base_y-160*scale),
                  (x+2*scale,base_y-105*scale),(x+8*scale,base_y)], fill=(66,55,39))
    for _ in range(15):
        bx = x + rng.uniform(-100,100)*scale
        by = base_y - rng.uniform(100,245)*scale
        ex = bx + rng.uniform(-55,55)*scale
        ey = by - rng.uniform(20,75)*scale
        draw.line((int(bx),int(by),int(ex),int(ey)), fill=(72,65,43), width=max(1,int(4*scale)))
    # Dense, overlapping, non-circular foliage masses
    for _ in range(230):
        fx = x + rng.gauss(0, 67*scale)
        fy = base_y - rng.uniform(125,275)*scale
        rx = rng.uniform(8,25)*scale
        ry = rng.uniform(6,19)*scale
        c = rng.choice(palette)
        draw.ellipse((int(fx-rx),int(fy-ry),int(fx+rx),int(fy+ry)), fill=c)
    # Small sunlit leaf flecks
    for _ in range(100):
        fx = x + rng.gauss(-18*scale, 55*scale)
        fy = base_y - rng.uniform(140,270)*scale
        r = rng.uniform(1.2,3.2)*scale
        draw.ellipse((int(fx-r),int(fy-r),int(fx+r),int(fy+r)), fill=(166,151,83))


def render(width=1920, height=1080, seed=23):
    rng = random.Random(seed)
    size = (width, height)
    sx, sy = width/1920, height/1080
    def X(v): return int(v*sx)
    def Y(v): return int(v*sy)

    sky = vertical_gradient(size, [
        (0.00,(36,55,75)), (0.25,(105,119,124)), (0.48,(205,157,112)),
        (0.66,(244,190,126)), (1.00,(205,151,103))
    ]).convert("RGBA")

    # Soft layered dawn clouds, with warm undersides and cool upper edges.
    clouds = Image.new("RGBA", size, (0,0,0,0))
    cd = ImageDraw.Draw(clouds)
    for layer in range(3):
        for _ in range(34):
            x = rng.randint(-200,width+100)
            y = Y(rng.randint(85+layer*75, 400+layer*65))
            rx = X(rng.randint(45,170))
            ry = Y(rng.randint(7,24))
            col = [(92,103,108,25),(255,205,157,34),(255,224,183,28)][layer]
            for j in range(rng.randint(3,7)):
                ox = rng.randint(-rx//2,rx//2)
                oy = rng.randint(-ry//2,ry//2)
                cd.ellipse((x+ox-rx//2,y+oy-ry//2,x+ox+rx//2,y+oy+ry//2),fill=col)
    clouds = clouds.filter(ImageFilter.GaussianBlur(Y(15)))
    sky = Image.alpha_composite(sky, clouds)
    sky = Image.alpha_composite(sky, glow_layer(size,(X(1330),Y(520)),X(420),(255,205,133),130))
    sky = Image.alpha_composite(sky, glow_layer(size,(X(1330),Y(535)),X(120),(255,239,202),185))

    # Distant riverbank and hazy tree line.
    d = ImageDraw.Draw(sky)
    horizon = Y(610)
    d.polygon([(0,Y(565)),(X(180),Y(548)),(X(430),Y(570)),(X(720),Y(550)),
               (X(1010),Y(580)),(X(1320),Y(555)),(width,Y(575)),(width,horizon),(0,horizon)],
              fill=(111,112,94,115))
    for _ in range(210):
        x = rng.randrange(width)
        y = rng.randint(Y(530),Y(625))
        r = rng.randint(X(3),X(13))
        d.ellipse((x-r,y-r,x+r,y+r),fill=rng.choice([(67,83,69,100),(87,100,77,100),(139,127,91,90)]))

    # Distant temple complex across the water.
    temple = Image.new("RGBA", size, (0,0,0,0))
    td = ImageDraw.Draw(temple)
    base_y = Y(617)
    td.rectangle((X(275),Y(500),X(560),base_y), fill=(119,91,68,175))
    td.rectangle((X(300),Y(478),X(535),Y(510)), fill=(154,113,78,190))
    for x in [330,390,450,510]:
        td.rectangle((X(x),Y(520),X(x+16),base_y),fill=(82,70,59,150))
    td.polygon([(X(345),Y(480)),(X(420),Y(340)),(X(495),Y(480))],fill=(111,78,58,190))
    td.polygon([(X(370),Y(452)),(X(420),Y(375)),(X(470),Y(452))],fill=(177,128,84,150))
    td.ellipse((X(412),Y(324),X(428),Y(342)),fill=(105,76,55,210))
    td.line((X(420),Y(324),X(420),Y(285)),fill=(87,66,51,210),width=X(3))
    td.polygon([(X(420),Y(285)),(X(452),Y(297)),(X(420),Y(307))],fill=(135,83,53,190))
    temple = temple.filter(ImageFilter.GaussianBlur(Y(1.5)))
    sky = Image.alpha_composite(sky, temple)

    # Water plane with deep-to-warm tonal transition.
    water = vertical_gradient(size, [
        (0.0,(157,139,112)),(0.12,(119,126,116)),(0.45,(70,94,91)),
        (0.78,(47,72,73)),(1.0,(35,53,55))
    ]).convert("RGBA")
    wd = ImageDraw.Draw(water)
    water_top = Y(620)
    wd.rectangle((0,water_top,width,height),fill=(0,0,0,0))
    # Long fine ripples, broken into natural segments.
    for i in range(1900):
        y = rng.randint(water_top,height)
        x = rng.randint(-20,width)
        length = rng.randint(X(8),X(150))
        alpha = rng.randint(12,65)
        warm = y < Y(820) and rng.random() < 0.35
        col = (255,207,151,alpha) if warm else (190,202,184,alpha)
        wd.line((x,y,min(width,x+length),y+rng.choice([-1,0,1])),fill=col,width=max(1,Y(rng.choice([1,1,2]))))
    # Sun reflection: broken luminous vertical path.
    for i in range(230):
        y = rng.randint(Y(620),height)
        spread = X(18 + (y-Y(620))*0.075)
        x = X(1330)+rng.randint(-spread,spread)
        length = rng.randint(X(5),X(48))
        wd.line((x,y,x+length,y),fill=(255,204,139,rng.randint(12,58)),width=Y(rng.randint(1,3)))
    water = water.filter(ImageFilter.GaussianBlur(Y(0.35)))
    sky = Image.alpha_composite(sky, water)

    # Foreground ghats: stepped sandstone geometry with perspective.
    ghat = Image.new("RGBA", size, (0,0,0,0))
    gd = ImageDraw.Draw(ghat)
    # Right bank descending into river
    gd.polygon([(X(1080),Y(1080)),(X(1920),Y(1080)),(X(1920),Y(690)),
                (X(1760),Y(720)),(X(1590),Y(770)),(X(1430),Y(835)),
                (X(1270),Y(925))],fill=(91,69,54,255))
    # Layered steps with individual worn edges
    for i in range(13):
        y = Y(735+i*31)
        left = X(1510-i*37)
        right = width
        gd.polygon([(left,y),(right,y-Y(7)),(right,min(height,y+Y(29))),(left-X(24),min(height,y+Y(37)))],
                   fill=(143+i*2,105+i,73+i,255))
        gd.line((left,y,right,y-Y(7)),fill=(205,158,111,190),width=Y(3))
    # Left foreground stone landing
    gd.polygon([(0,Y(875)),(X(500),Y(845)),(X(870),height),(0,height)],fill=(111,83,62,255))
    for i in range(9):
        y = Y(890+i*26)
        gd.line((0,y,X(780-i*13),y-Y(18)),fill=(184,139,99,150),width=Y(3))
    # Masonry joints, cracks, and moss.
    for _ in range(430):
        x = rng.choice([rng.randint(0,X(850)),rng.randint(X(1300),width)])
        y = rng.randint(Y(850),height)
        if (x < X(850) and y < Y(875)) or (x > X(1300) and y < Y(735)):
            continue
        if rng.random() < 0.7:
            gd.line((x,y,x+rng.randint(X(8),X(45)),y+rng.randint(-Y(2),Y(3))),
                    fill=(48,54,42,rng.randint(35,95)),width=Y(1))
        else:
            r = rng.randint(X(2),X(8))
            gd.ellipse((x-r,y-r,x+r,y+r),fill=(76,91,54,rng.randint(30,90)))
    ghat = ghat.filter(ImageFilter.GaussianBlur(Y(0.45)))
    sky = Image.alpha_composite(sky, ghat)

    # Large old Kadamba trees frame the scene without obscuring the sunrise.
    trees = Image.new("RGBA", size, (0,0,0,0))
    tr = ImageDraw.Draw(trees)
    make_tree(tr,rng,X(160),Y(890),0.95*sx,[(35,57,46,255),(47,72,53,255),(65,83,57,255),(89,99,62,255)])
    make_tree(tr,rng,X(1830),Y(800),1.15*sx,[(29,51,42,255),(40,67,47,255),(58,81,53,255),(80,94,58,255)])
    # Foreground overhanging branch canopy.
    tr.line((X(0),Y(250),X(230),Y(285),X(390),Y(390)),fill=(52,48,34,255),width=X(22))
    for _ in range(170):
        x = rng.randint(-X(40),X(470))
        y = rng.randint(Y(210),Y(445))
        r = rng.randint(X(9),X(25))
        tr.ellipse((x-r,y-r,x+r,y+r),fill=rng.choice([(33,55,42,255),(45,68,48,255),(61,79,51,255),(83,94,58,255)]))
    trees = trees.filter(ImageFilter.GaussianBlur(Y(0.55)))
    sky = Image.alpha_composite(sky, trees)

    # Low river mist bands, feathered and translucent.
    mist = Image.new("RGBA", size, (0,0,0,0))
    md = ImageDraw.Draw(mist)
    for _ in range(26):
        x = rng.randint(-X(150),width)
        y = rng.randint(Y(590),Y(780))
        rx = rng.randint(X(80),X(290))
        ry = rng.randint(Y(5),Y(18))
        md.ellipse((x-rx,y-ry,x+rx,y+ry),fill=(235,218,185,rng.randint(8,24)))
    mist = mist.filter(ImageFilter.GaussianBlur(Y(20)))
    sky = Image.alpha_composite(sky, mist)

    # Subtle lens-like highlight and warm edge falloff, no artificial vignette.
    final = sky.convert("RGB")
    final = add_grain(final, amount=5, seed=seed)
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="exports/environment-vrindavan-hd.png")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--seed", type=int, default=23)
    parser.add_argument("--force", action="store_true", help="allow replacing the output file")
    args = parser.parse_args()
    if args.width < 640 or args.height < 360 or args.width > 2560 or args.height > 1440:
        parser.error("resolution must be between 640x360 and 2560x1440")
    out = Path(args.output).expanduser()
    if out.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file: {out} (choose another --output or pass --force)")
    out.parent.mkdir(parents=True, exist_ok=True)
    image = render(args.width, args.height, args.seed)
    image.save(out, format="PNG", optimize=True)
    print(f"ENVIRONMENT_RENDER_OK path={out.resolve()} size={args.width}x{args.height} bytes={out.stat().st_size}")


if __name__ == "__main__":
    main()
