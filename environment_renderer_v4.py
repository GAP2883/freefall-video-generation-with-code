#!/usr/bin/env python3
"""Freefall Cinematic Engine V4 — photo-texture compositing environment renderer.

V4 changes the source of visual detail: real local photographs are composited
with perspective masks and atmospheric grading. It remains fully offline at
render time. Pillow + NumPy only; no model weights or cloud services.

Place optional licensed photographs in --assets-dir:
  sky.jpg, distant_bank.jpg, water.jpg, ghat.jpg,
  foliage_left.png, foliage_right.png
The renderer reports which assets were used. Missing assets fall back to V3
procedural layers; that fallback is useful for testing but is NOT photorealistic.
"""
from __future__ import annotations
import argparse, importlib.util, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageOps

RESAMPLE = Image.Resampling.LANCZOS

def cover(path: Path, size: tuple[int,int], focal=(.5,.5)) -> Image.Image:
    im=Image.open(path).convert("RGB")
    W,H=size; w,h=im.size
    scale=max(W/w,H/h); nw,nh=round(w*scale),round(h*scale)
    im=im.resize((nw,nh),RESAMPLE)
    left=round((nw-W)*focal[0]); top=round((nh-H)*focal[1])
    return im.crop((left,top,left+W,top+H))

def feather_mask(size, polygon, blur):
    m=Image.new("L",size,0)
    ImageDraw.Draw(m).polygon(polygon,fill=255)
    return m.filter(ImageFilter.GaussianBlur(max(0,blur)))

def composite(base, layer, mask):
    return Image.composite(layer.convert("RGB"),base.convert("RGB"),mask)

def fit_layer(path, size, focal=(.5,.5)):
    return cover(path,size,focal)

def load_asset(root, name):
    for ext in (".jpg",".jpeg",".png",".webp"):
        p=root/(name+ext)
        if p.is_file():
            try: return p
            except OSError: pass
    return None

def atmospheric_grade(im, strength=.18):
    a=np.asarray(im.convert("RGB"),dtype=np.float32)
    h,w=a.shape[:2]
    y=np.linspace(0,1,h,dtype=np.float32)[:,None,None]
    # Haze increases toward the horizon; warm dawn light is directional.
    haze=np.exp(-((y-.54)/.23)**2)*strength
    haze_col=np.array([213.,181.,153.],np.float32)[None,None,:]
    a=a*(1-haze)+haze_col*haze
    xx=np.linspace(0,1,w,dtype=np.float32)[None,:,None]
    sun=np.exp(-(((xx-.70)/.28)**2+((y-.57)/.25)**2)*2.4)
    a+=sun*np.array([15.,9.,2.],np.float32)[None,None,:]
    # Very restrained local contrast and natural saturation.
    out=Image.fromarray(np.uint8(np.clip(a,0,255)),"RGB")
    out=ImageEnhance.Color(out).enhance(.94)
    out=ImageEnhance.Contrast(out).enhance(1.06)
    return out

def photo_scene(w,h,root):
    used=[]
    paths={n:load_asset(root,n) for n in
           ("sky","distant_bank","water","ghat","foliage_left","foliage_right")}
    if not paths["sky"] or not paths["water"]:
        return None, used, ["sky and water photographs are required for photo mode"]
    # Sky and water are the two dominant photographic source plates.
    scene=fit_layer(paths["sky"],(w,h),(.5,.52))
    used += [paths["sky"].name]
    water=fit_layer(paths["water"],(w,h),(.5,.45))
    used += [paths["water"].name]
    # River begins at a gently irregular horizon. A broad feather avoids a cutout.
    horizon=int(h*.565)
    poly=[(0,int(h*.552)),(int(w*.18),int(h*.56)),(int(w*.39),int(h*.548)),
          (int(w*.62),int(h*.558)),(int(w*.82),int(h*.55)),(w,int(h*.56)),(w,h),(0,h)]
    scene=composite(scene,water,feather_mask((w,h),poly,max(2,h//180)))
    if paths["distant_bank"]:
        bank=fit_layer(paths["distant_bank"],(w,h),(.5,.62))
        mask=feather_mask((w,h),[(0,int(h*.49)),(w,int(h*.49)),
                                  (w,int(h*.61)),(0,int(h*.61))],max(2,h//130))
        scene=composite(scene,bank,mask); used.append(paths["distant_bank"].name)
    if paths["ghat"]:
        ghat=fit_layer(paths["ghat"],(w,h),(.5,.8))
        mask=feather_mask((w,h),[(0,int(h*.76)),(int(w*.23),int(h*.73)),
                                  (int(w*.46),h),(0,h)],max(2,h//220))
        scene=composite(scene,ghat,mask); used.append(paths["ghat"].name)
    # Optional foreground tree photographs should have transparency (PNG preferred).
    for name, box in (("foliage_left",(0,0,int(w*.30),h)),
                      ("foliage_right",(int(w*.70),0,w,h))):
        p=paths[name]
        if p:
            fg=Image.open(p).convert("RGBA")
            fg=ImageOps.fit(fg,(box[2]-box[0],box[3]-box[1]),method=RESAMPLE)
            layer=Image.new("RGBA",(w,h),(0,0,0,0)); layer.alpha_composite(fg,(box[0],box[1]))
            scene=Image.alpha_composite(scene.convert("RGBA"),layer).convert("RGB")
            used.append(p.name)
    return atmospheric_grade(scene), used, []

def procedural_fallback(w,h,seed):
    # Import V3 without changing it; fallback is explicitly identified as procedural.
    here=Path(__file__).resolve().parent
    path=here/"environment_renderer_v3.py"
    if not path.is_file():
        raise FileNotFoundError("V3 fallback missing: environment_renderer_v3.py")
    spec=importlib.util.spec_from_file_location("fce_environment_v3",path)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.render(w,h,seed)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",default="exports/environment-vrindavan-v4-hd.png")
    p.add_argument("--assets-dir",default="assets/environment/v4")
    p.add_argument("--width",type=int,default=1280)
    p.add_argument("--height",type=int,default=720)
    p.add_argument("--seed",type=int,default=23)
    p.add_argument("--force",action="store_true")
    p.add_argument("--require-photos",action="store_true",
                   help="fail instead of using V3 if required photographs are missing")
    a=p.parse_args()
    if a.width<640 or a.height<360 or a.width>2560 or a.height>1440:
        p.error("resolution must be between 640x360 and 2560x1440")
    out=Path(a.output).expanduser()
    if out.exists() and not a.force: raise SystemExit(f"Refusing to overwrite existing file: {out}")
    root=Path(a.assets_dir).expanduser()
    im,used,warnings=photo_scene(a.width,a.height,root)
    if im is None:
        if a.require_photos:
            raise SystemExit("PHOTO_ASSETS_REQUIRED: add sky and water photographs under "+str(root))
        im=procedural_fallback(a.width,a.height,a.seed)
        mode="V3_PROCEDURAL_FALLBACK"
    else:
        mode="LOCAL_PHOTO_COMPOSITE"
    out.parent.mkdir(parents=True,exist_ok=True)
    im.save(out,"PNG",optimize=True)
    print(f"ENVIRONMENT_V4_RENDER_OK mode={mode} path={out.resolve()} size={a.width}x{a.height} bytes={out.stat().st_size}")
    print("ASSETS_USED="+(",".join(used) if used else "none"))
    for warning in warnings: print("WARNING="+warning)
    if mode=="V3_PROCEDURAL_FALLBACK":
        print("QUALITY_NOTE=This is a compatibility render, not the intended photorealistic V4 result.")
        print("NEXT_STEP=Add licensed sky.jpg and water.jpg photographs to "+str(root))
if __name__=="__main__": main()
