"""Procedural environment dressing for FCE v5."""
from __future__ import annotations
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BIOMES = {"forest", "desert", "temple", "village", "mountain"}


def generate_environment(output: Path, width: int = 640, height: int = 360,
                         biome: str = "forest", seed: int = 41) -> Path:
    """Create a lightweight RGBA environment dressing plate."""
    if biome not in BIOMES:
        raise ValueError(f"biome must be one of {sorted(BIOMES)}")
    if width < 320 or height < 180 or width > 1280 or height > 720 or width % 2 or height % 2:
        raise ValueError("Environment canvas must be even-sized and within 320x180–1280x720.")
    rng = np.random.default_rng(seed)
    plate = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(plate)
    ground = int(height * .78)
    if biome == "desert":
        d.polygon([(0, ground), (width*.22, height*.61), (width*.55, height*.76),
                   (width*.82, height*.58), (width, ground), (width, height), (0,height)],
                  fill=(151, 91, 57, 245))
        for _ in range(55):
            x, y = int(rng.integers(0,width)), int(rng.integers(ground,height))
            d.line((x,y,x+int(rng.integers(3,18)),y), fill=(230,177,112,90), width=1)
    elif biome == "temple":
        # Stepped shikhara silhouette and plinth.
        cx = width // 2
        d.rectangle((cx-width*.13, ground-height*.29, cx+width*.13, ground),
                    fill=(91, 66, 57, 245))
        for level in range(7):
            y = int(ground-height*(.30+level*.045))
            half = int(width*(.13-level*.012))
            d.polygon([(cx-half,y+height*.045),(cx+half,y+height*.045),
                       (cx+half*.72,y),(cx-half*.72,y)], fill=(139,91,62,255))
        d.ellipse((cx-5, ground-height*.34, cx+5, ground-height*.32), fill=(255,203,117,255))
        d.rectangle((cx-width*.19,ground,cx+width*.19,ground+height*.035),
                    fill=(65,47,43,255))
    elif biome == "village":
        for x in range(-20,width, int(width/5)):
            w=int(rng.integers(width*.09,width*.15))
            h=int(rng.integers(height*.12,height*.23))
            d.rectangle((x,ground-h,x+w,ground), fill=(105,69,53,245))
            d.polygon([(x-5,ground-h),(x+w//2,ground-h-height*.09),
                       (x+w+5,ground-h)], fill=(65,49,43,255))
            d.rectangle((x+w*.38,ground-h*.42,x+w*.60,ground), fill=(37,39,42,255))
    elif biome == "mountain":
        for layer, color in enumerate(((78,92,111,210),(48,72,88,235),(25,49,59,250))):
            y0=int(height*(.56+layer*.09))
            pts=[(0,height)]
            for x in range(0,width+1,max(8,width//35)):
                y=y0+int(math.sin(x/width*math.pi*(2+layer)+layer)*height*.07)
                pts.append((x,y))
            pts.append((width,height))
            d.polygon(pts, fill=color)
    else:
        x=-8
        while x<width+8:
            h=int(rng.integers(height*.12,height*.28))
            w=int(rng.integers(9,20))
            d.rectangle((x,ground-h//3,x+w//3,ground), fill=(8,31,30,245))
            for tier in range(3):
                y=ground-h+tier*h//4
                half=int(h*(.30-tier*.04))
                d.polygon([(x+w//6,y),(x-half,y+h//2),(x+w//3+half,y+h//2)],
                          fill=(7,42+tier*5,36,250))
            x+=int(rng.integers(13,25))
    plate=plate.filter(ImageFilter.GaussianBlur(.25))
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    plate.save(output,optimize=True)
    return output
