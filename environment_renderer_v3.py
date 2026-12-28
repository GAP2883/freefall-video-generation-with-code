#!/usr/bin/env python3
"""Freefall Cinematic Engine V3 — physically layered Vrindavan river dawn.

A fully local procedural environment renderer (Pillow + NumPy). No network,
downloaded assets, model weights, or cloud generation. Produces a landscape
background plate; it does not claim to synthesize photographic source imagery.
"""
from __future__ import annotations
import argparse, math, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0.0, 1.0)
    return t*t*(3.0-2.0*t)

def noise_field(w, h, seed, scales=(5, 11, 23, 47, 95, 190, 380)):
    rng = np.random.default_rng(seed)
    out = np.zeros((h,w), np.float32); norm = 0.0
    for i, scale in enumerate(scales):
        sw=max(2, int(w/scale)); sh=max(2, int(h/scale))
        small=Image.fromarray(rng.integers(0,256,(sh,sw),dtype=np.uint8))
        layer=np.asarray(small.resize((w,h),Image.Resampling.BICUBIC),np.float32)/255
        weight=1/(1.8**i)
        out += layer*weight; norm += weight
    return out/norm

def rgba(arr):
    return Image.fromarray(np.uint8(np.clip(arr,0,255)), "RGB").convert("RGBA")

def sky_render(w,h,seed):
    y=np.linspace(0,1,h,dtype=np.float32)[:,None]
    stops=np.array([[22,39,56],[64,79,91],[139,119,105],[220,158,112],[246,190,139]],np.float32)
    pos=np.array([0,.27,.49,.67,1],np.float32)
    sky=np.empty((h,w,3),np.float32)
    for c in range(3): sky[:,:,c]=np.interp(y[:,0],pos,stops[:,c])[:,None]
    xx=np.linspace(0,1,w,dtype=np.float32)[None,:]
    # broad warm light scattering around the low sun
    glow=np.exp(-(((xx-.70)/.24)**2+((y-.60)/.20)**2)*2.2)
    sky += glow[:,:,None]*np.array([35,25,12],np.float32)
    # multi-scale cloud density with soft, broken edges
    n=noise_field(w,h,seed,(4,8,16,32,64,128,256))
    cloud=smooth(.48,.72,n) * (1-smooth(.72,.91,y))
    cloud *= (0.72+0.28*np.sin(xx*18+y*11))
    cloud_mask=np.clip(cloud*.55,0,.48)
    cloud_col=np.zeros_like(sky)
    warm=np.array([255,202,158],np.float32)
    cool=np.array([76,85,94],np.float32)
    mix=smooth(.35,.68,y)[:,:,None]
    cloud_col=cool*(1-mix)+warm*mix
    sky=sky*(1-cloud_mask[:,:,None])+cloud_col*cloud_mask[:,:,None]
    # delicate high-altitude streaks
    streak=noise_field(w,h,seed+3,(12,24,48,96))
    streak *= np.clip((.48-y)*4,0,1)
    sky=sky*(1-streak[:,:,None]*.07)+np.array([225,187,157])[None,None,:]*streak[:,:,None]*.07
    return rgba(sky)

def sun_layer(w,h):
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
    cx,cy=w*.70,h*.565
    d=np.sqrt(((xx-cx)/(w*.16))**2+((yy-cy)/(h*.23))**2)
    a=np.uint8(np.clip(np.exp(-d*d*3.0)*105,0,105))
    ar=np.zeros((h,w,4),np.uint8); ar[:,:,:3]=[255,191,129]; ar[:,:,3]=a
    im=Image.fromarray(ar,"RGBA")
    d2=np.sqrt((xx-cx)**2+(yy-cy)**2)
    core=np.uint8(np.clip((1-d2/(w*.012))*245,0,245))
    disc=np.zeros((h,w,4),np.uint8); disc[:,:,:3]=[255,231,194]; disc[:,:,3]=core
    return Image.alpha_composite(im,Image.fromarray(disc,"RGBA").filter(ImageFilter.GaussianBlur(max(1,w//1800))))

def distant_land(w,h,seed):
    rng=random.Random(seed); layer=Image.new("RGBA",(w,h),(0,0,0,0)); d=ImageDraw.Draw(layer)
    horizon=int(h*.565)
    pts=[(0,int(h*.545))]
    for x in range(0,w+1,max(8,w//90)):
        yy=int(h*.548 + rng.uniform(-.009,.012)*h + math.sin(x/w*17)*h*.004)
        pts.append((x,yy))
    pts += [(w,int(h*.64)),(0,int(h*.64))]
    d.polygon(pts,fill=(49, 65, 55, 210))
    # tiny irregular tree crowns, softened by distance haze
    for _ in range(int(w*.42)):
        x=rng.randrange(w); y=rng.randint(int(h*.525),int(h*.574))
        r=rng.randint(max(1,w//1600),max(2,w//450))
        c=rng.choice([(36,54,43,190),(65,76,57,190),(91,86,66,150)])
        d.ellipse((x-r*2,y-r,x+r*2,y+r),fill=c)
    return layer.filter(ImageFilter.GaussianBlur(max(1,w//2400)))

def temple_silhouette(w,h):
    layer=Image.new("RGBA",(w,h),(0,0,0,0)); d=ImageDraw.Draw(layer)
    s=w/1920; X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    # small distant temple group, deliberately low contrast and partially veiled
    d.rectangle((X(370),Y(510),X(640),Y(610)),fill=(71,66,57,170))
    d.rectangle((X(350),Y(500),X(660),Y(515)),fill=(86,72,59,180))
    for cx,peak,half in [(420,420,48),(515,390,57),(610,445,35)]:
        d.polygon([(X(cx-half),Y(505)),(X(cx),Y(peak)),(X(cx+half),Y(505))],fill=(76,65,55,185))
        d.line((X(cx),Y(peak),X(cx),Y(peak-16)),fill=(57,55,49,180),width=max(1,X(2)))
    return layer.filter(ImageFilter.GaussianBlur(max(1,X(2))))

def water_render(w,h,seed):
    top=int(h*.575)
    yy=np.linspace(0,1,h,dtype=np.float32)[:,None]
    xx=np.linspace(0,1,w,dtype=np.float32)[None,:]
    depth=np.clip((yy-.575)/.425,0,1)
    near=np.array([120,111,96],np.float32); far=np.array([65,83,79],np.float32)
    base=np.broadcast_to(far[None,None,:]*(1-depth[:,:,None]*.82)+near[None,None,:]*(depth[:,:,None]*.82),(h,w,3)).copy()
    n=noise_field(w,h,seed+40,(5,11,23,47,94,188,376))
    # wind-driven wave bands: spacing grows toward camera
    phase=yy*175 + np.sin(xx*21+yy*8)*2.4 + n*5
    wave=(np.sin(phase*2*np.pi)*.5+.5)
    fine=np.sin(yy*870 + np.sin(xx*49)*2.2 + n*8)
    glint=np.clip((wave-.79)*4,0,1)*np.clip((fine-.25)*.7,0,1)
    texture=(n-.5)*18 + glint*(15+depth*36) + fine*2.4
    base += texture[:,:,None]*np.array([1.0,1.0,.82])[None,None,:]
    # broken sun path, broad at foreground and narrow at horizon
    path=np.exp(-((xx-.70)/(0.008+depth*.085))**2)
    flicker=np.clip((np.sin(phase*1.7+n*16)*.5+.5-.58)*2.0,0,1)
    reflection=path*flicker*np.clip(.25+depth,0,1)
    base += reflection[:,:,None]*np.array([68,43,20])[None,None,:]
    # shoreline haze at waterline
    haze=np.exp(-((yy-.59)/.025)**2)*.22
    base=base*(1-haze[:,:,None])+np.array([205,170,139])[None,None,:]*haze[:,:,None]
    im=rgba(base)
    alpha=np.zeros((h,w),np.uint8); alpha[top:,:]=255
    im.putalpha(Image.fromarray(alpha))
    return im

def stone_foreground(w,h,seed):
    rng=np.random.default_rng(seed+88)
    layer=Image.new("RGBA",(w,h),(0,0,0,0)); d=ImageDraw.Draw(layer)
    s=w/1920; X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    # broad worn landing on left; stepped ghat on right
    d.polygon([(0,Y(850)),(X(380),Y(830)),(X(850),h),(0,h)],fill=(91,70,55,255))
    d.polygon([(X(1480),h),(w,h),(w,Y(700)),(X(1770),Y(720)),(X(1600),Y(790))],fill=(91,70,54,255))
    for i in range(13):
        y=Y(720+i*29); x=X(1630-i*22)
        if y>=h: continue
        d.polygon([(x,y),(w,y-Y(5)),(w,min(h,y+Y(27))),(x-X(17),min(h,y+Y(31)))],
                  fill=(116+i*2,87+i,65+i//3,255))
        d.line((x,y,w,y-Y(5)),fill=(183,143,108,160),width=max(1,Y(2)))
    # irregular stone seams, chips and small worn patches
    for _ in range(int(w*.72)):
        side=rng.integers(0,2)
        if side==0:
            x=int(rng.integers(0,max(1,X(820)))); y=int(rng.integers(Y(850),h))
        else:
            x=int(rng.integers(X(1500),w)); y=int(rng.integers(Y(730),h))
        length=int(rng.integers(max(2,X(4)),max(3,X(42))))
        col=(45,43,37,int(rng.integers(20,75))) if rng.random()<.55 else (218,171,126,int(rng.integers(18,65)))
        d.line((x,y,min(w,x+length),min(h,y+int(rng.integers(-2,3)))),fill=col,width=max(1,X(1)))
    # fine porous stone grain, masked into foreground shapes later by alpha
    return layer.filter(ImageFilter.GaussianBlur(.35))

def tree_frame(w,h,seed,side):
    rng=random.Random(seed+side*71); layer=Image.new("RGBA",(w,h),(0,0,0,0)); d=ImageDraw.Draw(layer)
    s=w/1920; X=lambda v:int(v*s); Y=lambda v:int(v*h/1080)
    if side==0: base=(-X(20),Y(1060)); crown=(X(100),Y(340)); spread=190
    else: base=(w+X(20),Y(1050)); crown=(X(1850),Y(300)); spread=220
    # tapering trunk and many fine branches
    d.line((base,crown),fill=(38,39,31,255),width=max(3,X(21)))
    for _ in range(150):
        t=rng.random(); bx=int(base[0]*(1-t)+crown[0]*t); by=int(base[1]*(1-t)+crown[1]*t)
        ex=bx+rng.randint(-X(190),X(190)); ey=by-rng.randint(Y(25),Y(145))
        d.line((bx,by,ex,ey),fill=(43,43,32,220),width=max(1,X(rng.randint(1,5))))
    # overlapping leaf clusters with varied sizes and light direction
    for _ in range(3000):
        x=int(crown[0]+rng.gauss(0,X(spread*.52))); y=int(crown[1]+rng.gauss(0,Y(105)))
        rx=max(1,X(rng.uniform(2,9))); ry=max(1,Y(rng.uniform(2,7)))
        q=rng.random()
        c=(23,43,34,240) if q<.48 else ((43,66,42,245) if q<.84 else (113,105,61,205))
        d.ellipse((x-rx,y-ry,x+rx,y+ry),fill=c)
    return layer.filter(ImageFilter.GaussianBlur(.3))

def render(width=1920,height=1080,seed=23):
    w,h=width,height
    scene=sky_render(w,h,seed)
    scene=Image.alpha_composite(scene,sun_layer(w,h))
    # atmospheric perspective layers, from far to near
    haze=Image.new("RGBA",(w,h),(0,0,0,0)); hd=ImageDraw.Draw(haze)
    hd.rectangle((0,int(h*.49),w,int(h*.68)),fill=(227,190,157,32))
    scene=Image.alpha_composite(scene,haze.filter(ImageFilter.GaussianBlur(max(2,h//35))))
    scene=Image.alpha_composite(scene,distant_land(w,h,seed))
    scene=Image.alpha_composite(scene,temple_silhouette(w,h))
    scene=Image.alpha_composite(scene,water_render(w,h,seed))
    # thin, fragmented river mist, concentrated at the far bank
    mist=Image.new("RGBA",(w,h),(0,0,0,0)); md=ImageDraw.Draw(mist)
    rng=random.Random(seed+101)
    for _ in range(110):
        x=rng.randint(-w//8,w); y=rng.randint(int(h*.565),int(h*.66))
        rx=rng.randint(max(5,w//45),max(8,w//12)); ry=rng.randint(max(2,h//400),max(3,h//120))
        md.ellipse((x-rx,y-ry,x+rx,y+ry),fill=(239,220,194,rng.randint(3,13)))
    scene=Image.alpha_composite(scene,mist.filter(ImageFilter.GaussianBlur(max(2,w//170))))
    scene=Image.alpha_composite(scene,stone_foreground(w,h,seed))
    # dark, irregular foreground foliage frames the open river view
    scene=Image.alpha_composite(scene,tree_frame(w,h,seed,0))
    scene=Image.alpha_composite(scene,tree_frame(w,h,seed,1))
    # stone microtexture and subtle directional illumination
    arr=np.asarray(scene.convert("RGB"),np.float32)
    n=noise_field(w,h,seed+150,(2,4,8,16,32,64))
    grain=np.random.default_rng(seed+151).normal(0,1.6,(h,w)).astype(np.float32)
    foreground=np.clip((np.linspace(0,1,h)[:,None]-.69)*3.5,0,1)
    stone_mask=np.clip(foreground,0,1)
    texture=(n-.5)*15+grain*2.0
    arr += texture[:,:,None]*stone_mask[:,:,None]*np.array([1,.91,.78])[None,None,:]
    # restrained lens-like contrast and natural saturation
    arr=np.clip(arr,0,255).astype(np.uint8)
    out=Image.fromarray(arr,"RGB")
    out=ImageEnhance.Contrast(out).enhance(1.10)
    out=ImageEnhance.Color(out).enhance(.88)
    # edge falloff is subtle, avoiding a synthetic vignette
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",default="exports/environment-vrindavan-v3-hd.png")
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
    print(f"ENVIRONMENT_V3_RENDER_OK path={out.resolve()} size={a.width}x{a.height} bytes={out.stat().st_size}")
if __name__=="__main__": main()
