#!/usr/bin/env python3
"""Freefall Cinematic Engine v2: textured, atmospheric Vrindavan/Yamuna dawn plate.

Local procedural renderer. Uses Pillow + NumPy; no network, model, or downloaded assets.
The scene is intentionally a landscape plate (no people or characters).
"""
from __future__ import annotations
import argparse, math, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

def fractal_noise(w, h, seed, octaves=(4, 8, 16, 32, 64, 128)):
    rng = random.Random(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    total = 0.0
    for i, cell in enumerate(octaves):
        sw, sh = max(2, w // cell), max(2, h // cell)
        small = Image.new("L", (sw, sh))
        small.putdata([rng.randrange(256) for _ in range(sw * sh)])
        layer = np.asarray(small.resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
        weight = 1.0 / (1.65 ** i)
        acc += layer * weight
        total += weight
    return acc / total

def blend(a, b, t):
    return a * (1.0 - t) + b * t

def make_gradient(w, h):
    stops = [(0.0,(28,48,67)),(.25,(82,101,111)),(.48,(163,139,119)),
             (.61,(237,177,119)),(.72,(245,195,137)),(1.0,(128,111,91))]
    yy = np.linspace(0, 1, h, dtype=np.float32)
    out = np.empty((h,w,3), dtype=np.float32)
    for y,t in enumerate(yy):
        for j in range(len(stops)-1):
            if stops[j][0] <= t <= stops[j+1][0]:
                p = (t-stops[j][0])/(stops[j+1][0]-stops[j][0])
                c = blend(np.array(stops[j][1]), np.array(stops[j+1][1]), p)
                break
        out[y,:,:] = c
    return Image.fromarray(np.uint8(np.clip(out,0,255)), "RGB").convert("RGBA")

def radial_glow(size, center, radius, color, strength):
    w,h=size
    y,x=np.ogrid[:h,:w]
    d=np.sqrt(((x-center[0])/radius)**2+((y-center[1])/radius)**2)
    alpha=np.uint8(np.clip(np.exp(-d*d*3.0)*strength,0,255))
    layer=np.zeros((h,w,4),dtype=np.uint8)
    layer[:,:,:3]=color
    layer[:,:,3]=alpha
    return Image.fromarray(layer,"RGBA")

def texture_overlay(im, seed, strength=0.12, warm=(145,119,87)):
    w,h=im.size
    n=fractal_noise(w,h,seed)
    fine=np.random.default_rng(seed).normal(0,1,(h,w)).astype(np.float32)
    field=(n-.5)*strength*255 + fine*strength*18
    a=np.asarray(im.convert("RGB"),dtype=np.float32)
    tint=np.array(warm,dtype=np.float32)
    out=a + field[:,:,None]*0.55 + (tint-a)*((n[:,:,None]-.5)*strength*.12)
    return Image.fromarray(np.uint8(np.clip(out,0,255)),"RGB").convert("RGBA")

def draw_distant_bank(layer, w, h, rng):
    d=ImageDraw.Draw(layer)
    horizon=int(h*.565)
    pts=[(0,int(h*.535)),(int(w*.12),int(h*.52)),(int(w*.27),int(h*.545)),
         (int(w*.43),int(h*.525)),(int(w*.62),int(h*.55)),(int(w*.82),int(h*.525)),(w,horizon),(w,horizon+35),(0,horizon+35)]
    d.polygon(pts,fill=(67,77,67,220))
    for _ in range(1200):
        x=rng.randrange(w); y=rng.randint(int(h*.515),horizon+22)
        r=rng.randint(1,max(2,w//420))
        col=rng.choice([(40,59,48,180),(76,87,63,190),(113,105,75,150),(52,70,59,190)])
        d.ellipse((x-r*2,y-r,x+r*2,y+r),fill=col)
    return layer.filter(ImageFilter.GaussianBlur(max(1,w//1800)))

def draw_temple(layer,w,h):
    d=ImageDraw.Draw(layer)
    s=w/1920
    X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    # Atmospheric temple silhouette with multiple shikharas and stepped roofline
    d.rectangle((X(325),Y(492),X(685),Y(622)),fill=(86,72,60,185))
    d.rectangle((X(300),Y(477),X(710),Y(501)),fill=(112,86,65,190))
    for x in (350,420,490,560,630):
        d.rectangle((X(x),Y(510),X(x+18),Y(620)),fill=(55,62,56,160))
    for cx,base,peak,half in ((420,478,355,76),(565,478,395,62),(335,478,420,44)):
        d.polygon([(X(cx-half),Y(base)),(X(cx),Y(peak)),(X(cx+half),Y(base))],fill=(94,70,56,205))
        d.line((X(cx),Y(peak-8),X(cx),Y(peak-30)),fill=(61,54,46,210),width=max(1,X(3)))
        d.ellipse((X(cx-4),Y(peak-12),X(cx+4),Y(peak-4)),fill=(53,51,45,220))
    d.rectangle((X(385),Y(585),X(650),Y(622)),fill=(62,66,59,175))
    return layer.filter(ImageFilter.GaussianBlur(max(1,X(2))))

def draw_water(water,w,h,seed):
    rng=random.Random(seed+5)
    d=ImageDraw.Draw(water)
    top=int(h*.575)
    # Fine, broken horizontal wavelets with perspective-scaled spacing
    for i in range(7800):
        y=rng.randint(top,h-1)
        depth=(y-top)/max(1,h-top)
        x=rng.randint(-30,w)
        length=int(rng.uniform(3,48)*(0.45+depth*1.8)*w/1920)
        alpha=rng.randint(8,42)
        if rng.random()<.16:
            col=(255,210,157,alpha)
        else:
            col=(191,204,192,alpha)
        d.line((x,y,min(w,x+length),y+rng.choice([-1,0,0,1])),fill=col,width=max(1,int((.5+depth)*w/1920)))
    # Broken reflection column, tapering toward horizon
    cx=int(w*.695)
    for i in range(1250):
        y=rng.randint(top,h)
        depth=(y-top)/(h-top)
        spread=int((5+depth*150)*w/1920)
        x=cx+rng.randint(-spread,spread)
        length=max(2,int(rng.uniform(3,30)*(0.5+depth)*w/1920))
        alpha=int(rng.uniform(12,72)*(0.35+depth*.65))
        d.line((x,y,min(w,x+length),y),fill=(255,190+rng.randrange(35),126,alpha),width=max(1,int((1+depth*2)*w/1920)))
    return water.filter(ImageFilter.GaussianBlur(.35))

def draw_ghat(layer,w,h,seed):
    rng=random.Random(seed+8); d=ImageDraw.Draw(layer)
    s=w/1920; X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    # broad sloping stone landing at left and descending steps at right
    d.polygon([(0,Y(850)),(X(430),Y(827)),(X(890),h),(0,h)],fill=(106,82,65,255))
    d.polygon([(X(1160),h),(w,h),(w,Y(685)),(X(1740),Y(720)),(X(1540),Y(770)),(X(1370),Y(850))],fill=(93,70,56,255))
    for i in range(17):
        yy=Y(720+i*24); left=X(1630-i*31)
        if yy>=h: continue
        d.polygon([(left,yy),(w,yy-Y(7)),(w,min(h,yy+Y(24))),(left-X(20),min(h,yy+Y(31)))],
                  fill=(139+i,103+i//2,74+i//3,255))
        d.line((left,yy,w,yy-Y(7)),fill=(213,168,125,180),width=max(1,Y(2)))
    # irregular joints and weathering streaks
    for _ in range(1100):
        side=rng.choice((0,1))
        if side==0:
            x=rng.randint(0,X(850)); y=rng.randint(Y(855),h-1)
        else:
            x=rng.randint(X(1250),w-1); y=rng.randint(Y(735),h-1)
        length=X(rng.randint(5,45))
        col=rng.choice([(53,48,40,55),(231,188,140,65),(63,72,48,55)])
        d.line((x,y,min(w,x+length),min(h,y+rng.randint(-2,3))),fill=col,width=1)
        if rng.random()<.23:
            r=max(1,X(rng.randint(1,4)))
            d.ellipse((x-r,y-r,x+r,y+r),fill=(65,79,49,rng.randint(30,80)))
    return layer.filter(ImageFilter.GaussianBlur(.25))

def draw_tree(layer,w,h,seed,side):
    rng=random.Random(seed+side*31); d=ImageDraw.Draw(layer)
    s=w/1920; X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    if side==0:
        base=(X(-15),Y(1010)); crown=(X(90),Y(330)); spread=220
    else:
        base=(X(1940),Y(1000)); crown=(X(1840),Y(270)); spread=270
    # branching silhouette
    trunk_col=(43,43,33,255)
    d.line((base[0],base[1],crown[0],crown[1]),fill=trunk_col,width=max(4,X(24)))
    for _ in range(90):
        t=rng.random()
        bx=int(base[0]*(1-t)+crown[0]*t); by=int(base[1]*(1-t)+crown[1]*t)
        ex=bx+rng.randint(-X(180),X(180)); ey=by-rng.randint(Y(25),Y(160))
        d.line((bx,by,ex,ey),fill=(49,48,34,230),width=max(1,X(rng.randint(2,7))))
    # clusters built from varied small leaf masses, with shadow and sunlit edges
    for _ in range(1900):
        x=int(crown[0]+rng.gauss(0,X(spread*.48)))
        y=int(crown[1]+rng.gauss(0,Y(95)))
        rx=max(1,X(rng.uniform(2.5,10))); ry=max(1,Y(rng.uniform(2,7)))
        shade=rng.random()
        if shade<.55: c=(24,48,37,235)
        elif shade<.86: c=(43,70,46,245)
        else: c=(105,104,62,210)
        d.ellipse((x-rx,y-ry,x+rx,y+ry),fill=c)
    return layer.filter(ImageFilter.GaussianBlur(.25))

def render(width=1920,height=1080,seed=23):
    rng=random.Random(seed); w,h=width,height
    scene=make_gradient(w,h)
    scene=Image.alpha_composite(scene,radial_glow((w,h),(int(w*.695),int(h*.51)),int(w*.24),(255,190,124),105))
    scene=Image.alpha_composite(scene,radial_glow((w,h),(int(w*.695),int(h*.535)),int(w*.055),(255,235,197),185))
    # soft but structured cloud banks
    clouds=Image.new("RGBA",(w,h),(0,0,0,0)); cd=ImageDraw.Draw(clouds)
    for band in range(4):
        for _ in range(80):
            x=rng.randint(-w//5,w); y=rng.randint(int(h*(.12+band*.075)),int(h*(.38+band*.06)))
            rx=rng.randint(max(8,w//90),max(10,w//22)); ry=rng.randint(max(3,h//190),max(4,h//70))
            cd.ellipse((x-rx,y-ry,x+rx,y+ry),fill=rng.choice([(52,68,78,25),(255,207,164,28),(237,184,142,22),(38,55,69,18)]))
    clouds=clouds.filter(ImageFilter.GaussianBlur(max(4,w//95)))
    scene=Image.alpha_composite(scene,clouds)
    # atmospheric perspective veil near horizon
    haze=Image.new("RGBA",(w,h),(0,0,0,0)); hd=ImageDraw.Draw(haze)
    hd.rectangle((0,int(h*.48),w,int(h*.69)),fill=(239,199,157,48))
    scene=Image.alpha_composite(scene,haze.filter(ImageFilter.GaussianBlur(max(4,h//28))))
    bank=draw_distant_bank(Image.new("RGBA",(w,h),(0,0,0,0)),w,h,rng)
    scene=Image.alpha_composite(scene,bank)
    temple=draw_temple(Image.new("RGBA",(w,h),(0,0,0,0)),w,h)
    scene=Image.alpha_composite(scene,temple)
    # Water color field with depth and subtle multi-scale texture
    top=int(h*.575); yy=np.linspace(0,1,h,dtype=np.float32)[:,None]
    water_rgb=np.zeros((h,w,3),dtype=np.float32)
    upper=np.array([151,132,109]); lower=np.array([34,57,59])
    for y in range(top,h):
        t=(y-top)/max(1,h-top)
        water_rgb[y,:,:]=blend(upper,lower,t*.88)
    n=fractal_noise(w,h,seed+17)
    water_rgb[top:,:,:]+=((n[top:,:]-.5)*17)[:,:,None]
    water=Image.fromarray(np.uint8(np.clip(water_rgb,0,255)),"RGB").convert("RGBA")
    water.putalpha(Image.new("L",(w,h),0))
    alpha=np.zeros((h,w),dtype=np.uint8); alpha[top:,:]=255
    water.putalpha(Image.fromarray(alpha,"L"))
    water=draw_water(water,w,h,seed)
    scene=Image.alpha_composite(scene,water)
    # River mist: thin broken layers, not opaque white bands
    mist=Image.new("RGBA",(w,h),(0,0,0,0)); md=ImageDraw.Draw(mist)
    for _ in range(65):
        x=rng.randint(-w//6,w); y=rng.randint(int(h*.56),int(h*.73))
        rx=rng.randint(w//25,w//7); ry=rng.randint(max(2,h//240),max(3,h//90))
        md.ellipse((x-rx,y-ry,x+rx,y+ry),fill=(236,222,198,rng.randint(5,17)))
    scene=Image.alpha_composite(scene,mist.filter(ImageFilter.GaussianBlur(max(3,w//100))))
    # foreground stone, weathered texture and directional warm light
    ghat=draw_ghat(Image.new("RGBA",(w,h),(0,0,0,0)),w,h,seed)
    scene=Image.alpha_composite(scene,ghat)
    # texture only in lower foreground, masked by vertical gradient
    tex=texture_overlay(scene,seed+44,.10,(154,119,83))
    mask=Image.new("L",(w,h),0); md=ImageDraw.Draw(mask); md.rectangle((0,int(h*.72),w,h),fill=90)
    scene=Image.composite(tex,scene,mask)
    trees=Image.new("RGBA",(w,h),(0,0,0,0))
    trees=draw_tree(trees,w,h,seed,0); trees=draw_tree(trees,w,h,seed,1)
    scene=Image.alpha_composite(scene,trees)
    # subtle atmospheric grain and restrained contrast
    rgb=scene.convert("RGB")
    rgb=ImageEnhance.Contrast(rgb).enhance(1.08)
    rgb=ImageEnhance.Color(rgb).enhance(.92)
    arr=np.asarray(rgb,dtype=np.float32)
    noise=np.random.default_rng(seed+99).normal(0,1.35,(h,w,1))
    arr=np.clip(arr+noise,0,255).astype(np.uint8)
    return Image.fromarray(arr,"RGB")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",default="exports/environment-vrindavan-v2-hd.png")
    p.add_argument("--width",type=int,default=1920); p.add_argument("--height",type=int,default=1080)
    p.add_argument("--seed",type=int,default=23); p.add_argument("--force",action="store_true")
    a=p.parse_args()
    if a.width<640 or a.height<360 or a.width>2560 or a.height>1440:
        p.error("resolution must be between 640x360 and 2560x1440")
    out=Path(a.output).expanduser()
    if out.exists() and not a.force: raise SystemExit(f"Refusing to overwrite existing file: {out}")
    out.parent.mkdir(parents=True,exist_ok=True)
    im=render(a.width,a.height,a.seed)
    im.save(out,"PNG",optimize=True)
    print(f"ENVIRONMENT_V2_RENDER_OK path={out.resolve()} size={a.width}x{a.height} bytes={out.stat().st_size}")
if __name__=="__main__": main()
