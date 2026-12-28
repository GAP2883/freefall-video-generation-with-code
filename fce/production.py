"""FCE bounded local production preview: procedural plates + Hindi TTS + audio mix.

The artwork is a textured, stylized illustration generated with Pillow; it is not
photorealistic neural imagery. Missing voice synthesis is a hard error, never a
silent-video fallback.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
import uuid
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from fce.jobs import JobStore
from fce.safety import enforce_render_safety
from fce_storyboard.core import validate_storyboard


def _scene_plate(path: Path, shot: dict, scene: dict, seed: int, w: int, h: int) -> None:
    """Draw a distinct layered dawn/temple illustration with texture and depth."""
    rng = np.random.default_rng(seed)
    top = np.array([25, 39, 69], dtype=np.float32)
    bottom = np.array([224, 137, 91], dtype=np.float32)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    pixels = np.repeat((top * (1-t) + bottom*t).astype(np.uint8)[:, None, :], w, axis=1)
    img = Image.fromarray(pixels, "RGB").convert("RGBA")
    glow = Image.new("RGBA", (w, h), (0,0,0,0))
    gd = ImageDraw.Draw(glow)
    sx, sy, radius = int(w*.73), int(h*.43), int(h*.3)
    for r in range(radius, 0, -10):
        gd.ellipse((sx-r, sy-r, sx+r, sy+r), fill=(255, 181, 106, int(65*(1-r/radius))))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((sx-39, sy-39, sx+39, sy+39), fill=(255, 224, 177, 245))
    temple_scene = "temple" in (scene.get("location", "") + scene.get("heading", "")).lower()
    if temple_scene:
        d.rectangle((0, int(h*.61), w, h), fill=(143, 106, 78, 255))
        for x in (int(w*.12), int(w*.28), int(w*.74), int(w*.9)):
            d.rectangle((x-27, int(h*.2), x+27, int(h*.83)), fill=(153, 116, 86, 255), outline=(205, 163, 119, 255), width=4)
            for yy in range(int(h*.24), int(h*.8), 25):
                d.line((x-22, yy, x+22, yy), fill=(90, 68, 58, 95), width=2)
        d.polygon([(w*.32,h*.24),(w*.5,h*.04),(w*.68,h*.24)], fill=(94,72,63,255))
        # Courtyard stone joints and flower offerings
        for y in range(int(h*.68), h, 32):
            d.line((0,y,w,y), fill=(79,66,57,85), width=2)
        for x in (w*.22,w*.8):
            for a in range(8):
                ang=a*math.pi/4
                px=x+math.cos(ang)*10; py=h*.82+math.sin(ang)*7
                d.ellipse((px-5,py-3,px+5,py+3), fill=(219,133,99,230))
    else:
        # Three atmospheric mountain planes
        for j,(base,amp,color) in enumerate(((.57,.10,(99,109,125,255)),(.66,.09,(57,78,88,255)),(.75,.06,(30,57,61,255)))):
            pts=[(0,h)]
            for x in range(0,w+1,10):
                y=int(h*base+math.sin(x/w*math.pi*(2.5+j*.3)+j)*h*amp+rng.normal(0,h*.012))
                pts.append((x,y))
            pts.append((w,h)); d.polygon(pts,fill=color)
        # Temple silhouette
        tx, ground=int(w*.2),int(h*.77)
        d.rectangle((tx-34,ground-75,tx+34,ground),fill=(75,61,59,255))
        d.polygon([(tx-45,ground-75),(tx,ground-139),(tx+45,ground-75)],fill=(57,52,57,255))
        d.rectangle((tx-9,ground-38,tx+9,ground),fill=(27,32,38,255))
        # River and fine ripples
        d.polygon([(0,h*.72),(w,h*.69),(w,h),(0,h)],fill=(37,91,109,245))
        for _ in range(360):
            x=int(rng.integers(0,w)); y=int(rng.uniform(h*.73,h))
            length=int(rng.integers(5,42)); alpha=int(rng.integers(20,100))
            d.line((x,y,min(w,x+length),y),fill=(198,190,165,alpha),width=1)
        # Reeds and tree silhouettes
        for x in list(range(0,int(w*.13),12))+list(range(int(w*.88),w,12)):
            base=int(h*.77); th=int(rng.integers(25,95))
            d.line((x,base,x,base-th),fill=(35,59,46,220),width=3)
            d.ellipse((x-13,base-th-15,x+13,base-th+12),fill=(37,69,53,210))
    # Consistent, deliberately back-facing Radha silhouette; no crude synthetic face
    cx, gy = int(w*(.66 if not temple_scene else .61)), int(h*.86)
    d.ellipse((cx-13,gy-158,cx+13,gy-132),fill=(83,54,48,255))
    d.pieslice((cx-16,gy-164,cx+16,gy-128),180,360,fill=(31,25,27,255))
    d.line((cx+12,gy-145,cx+17,gy-72,cx+12,gy-30),fill=(29,24,27,255),width=6)
    d.polygon([(cx-17,gy-130),(cx+17,gy-130),(cx+30,gy-15),(cx-27,gy-15)],fill=(151,75,94,255))
    d.polygon([(cx+7,gy-128),(cx+22,gy-120),(cx+39,gy-15),(cx+8,gy-15)],fill=(177,91,104,255))
    d.line((cx+12,gy-124,cx+30,gy-18),fill=(220,180,112,255),width=3)
    for k in range(5):
        d.line((cx-12+k*5,gy-100,cx-17+k*6,gy-20),fill=(235,203,153,75),width=1)
    # Diya foreground and warm flame
    dx,dy=int(w*.49),int(h*.79)
    d.ellipse((dx-28,dy-9,dx+28,dy+12),fill=(139,74,44,255),outline=(218,158,97,255),width=2)
    d.ellipse((dx-21,dy-7,dx+21,dy+3),fill=(48,29,22,255))
    d.ellipse((dx-5,dy-42,dx+5,dy-8),fill=(255,171,62,245))
    d.ellipse((dx-2,dy-34,dx+2,dy-9),fill=(255,239,188,255))
    # Film grain and gentle vignette
    arr=np.asarray(img.convert("RGB"),dtype=np.float32)
    arr=np.clip(arr+rng.normal(0,3.2,(h,w,1)),0,255).astype(np.uint8)
    img=Image.fromarray(arr,"RGB")
    vign=Image.new("L",(w,h),0); vd=ImageDraw.Draw(vign)
    vd.ellipse((-w*.1,-h*.2,w*1.1,h*1.2),fill=180)
    vign=vign.filter(ImageFilter.GaussianBlur(75))
    shade=Image.new("RGB",(w,h),(12,17,27))
    img=Image.composite(img,shade, vign)
    path.parent.mkdir(parents=True,exist_ok=True)
    img.save(path)


def _write_stereo_wav(path: Path, duration: float, rate: int = 44100) -> None:
    n=int(duration*rate); t=np.arange(n,dtype=np.float32)/rate
    drone=.045*np.sin(2*np.pi*110*t)+.025*np.sin(2*np.pi*164.81*t)+.018*np.sin(2*np.pi*220*t)
    rng=np.random.default_rng(2026); noise=rng.normal(0,1,n).astype(np.float32)
    smooth=np.empty_like(noise); smooth[0]=noise[0]
    for i in range(1,n): smooth[i]=smooth[i-1]*.985+noise[i]*.015
    mono=drone+smooth*.007
    pcm=(np.clip(np.column_stack((mono,mono)),-1,1)*32767).astype("<i2")
    with wave.open(str(path),"wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(rate); f.writeframes(pcm.tobytes())


def _voice_tracks(plan: dict, work: Path) -> list[tuple[Path,int]]:
    exe=shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise RuntimeError("Hindi voice is required. Install eSpeak NG in Termux: pkg install espeak-ng")
    tracks=[]; cursor=0.0
    for scene in plan["scenes"]:
        for shot in scene["shots"]:
            for line in shot.get("dialogue",[]):
                words=str(line.get("text","")).strip()
                if words:
                    wav=work/f"voice-{len(tracks)+1:03d}.wav"
                    lang="hi" if plan.get("language")=="hi" else "en"
                    p=subprocess.run([exe,"-v",lang,"-s","132","-a","165","-w",str(wav),words],capture_output=True,text=True,timeout=90)
                    if p.returncode or not wav.is_file():
                        raise RuntimeError(f"TTS failed: {(p.stderr or p.stdout)[-500:]}")
                    tracks.append((wav,int((cursor+.35)*1000)))
            cursor+=float(shot["duration_seconds"])
    if not tracks:
        raise RuntimeError("No dialogue or narration found. Silent exports are disabled.")
    return tracks


def _render_production_unlocked(storyboard: Path, output: Path, crf: int=21) -> dict:
    storyboard=storyboard.expanduser().resolve(); output=output.expanduser().resolve()
    if output.exists(): raise FileExistsError(f"Refusing to overwrite: {output}")
    if not 18<=crf<=28: raise ValueError("CRF must be between 18 and 28.")
    plan=json.loads(storyboard.read_text(encoding="utf-8"))
    errors=validate_storyboard(plan)
    if errors: raise ValueError("Invalid storyboard: "+"; ".join(errors[:8]))
    shots=[(scene,shot) for scene in plan["scenes"] for shot in scene["shots"]]
    seconds=sum(float(s["duration_seconds"]) for _,s in shots)
    if len(shots)>12 or seconds>45: raise ValueError("Phone preview limit: 12 shots and 45 seconds.")
    fmt=plan["format"]; w=int(fmt["width"]); h=int(fmt["height"]); fps=int(fmt["fps"])
    if w>1280 or h>720 or fps>24: raise ValueError("Phone preview limit: 1280x720 at 24 fps.")
    ffmpeg=shutil.which("ffmpeg"); ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe: raise RuntimeError("FFmpeg and ffprobe are required.")
    output.parent.mkdir(parents=True,exist_ok=True)
    preflight=enforce_render_safety(output.parent)
    with tempfile.TemporaryDirectory(prefix="fce-production-",dir=output.parent) as td:
        work=Path(td); segments=[]
        for i,(scene,shot) in enumerate(shots,1):
            enforce_render_safety(output.parent)
            plate=work/f"plate-{i:03d}.png"
            _scene_plate(plate,shot,scene,i*137,w,h)
            segment=work/f"shot-{i:03d}.mp4"; frames=round(float(shot["duration_seconds"])*fps)
            vf=(f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                f"zoompan=z='min(zoom+0.0006,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d=1:s={w}x{h}:fps={fps},format=yuv420p")
            p=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-loop","1","-i",str(plate),"-vf",vf,
                              "-frames:v",str(frames),"-an","-c:v","libx264","-preset","ultrafast","-crf",str(crf),
                              "-pix_fmt","yuv420p","-r",str(fps),str(segment)],capture_output=True,text=True,timeout=300)
            if p.returncode or not segment.is_file(): raise RuntimeError(f"Shot {i} failed: {(p.stderr or p.stdout)[-800:]}")
            segments.append(segment)
        concat=work/"concat.txt"
        concat.write_text("\n".join(f"file '{p}'" for p in segments)+"\n",encoding="utf-8")
        picture=work/"picture.mp4"
        p=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(picture)],capture_output=True,text=True,timeout=300)
        if p.returncode: raise RuntimeError(f"Shot assembly failed: {(p.stderr or p.stdout)[-800:]}")
        voices=_voice_tracks(plan,work)
        score=work/"score.wav"; _write_stereo_wav(score,seconds)
        inputs=["-i",str(picture),"-i",str(score)]; filters=["[1:a]volume=0.25[bed]"]; labels=["[bed]"]
        for i,(wav,delay) in enumerate(voices):
            inputs.extend(["-i",str(wav)]); filters.append(f"[{i+2}:a]adelay={delay}|{delay},volume=1.3[v{i}]"); labels.append(f"[v{i}]")
        filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=first,alimiter=limit=0.92[aout]")
        enforce_render_safety(output.parent)
        final=output.parent/(output.name+".partial")
        if final.exists(): raise FileExistsError(f"Partial output exists; refusing to touch: {final}")
        p=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-y",*inputs,"-filter_complex",";".join(filters),
                          "-map","0:v:0","-map","[aout]","-c:v","copy","-c:a","aac","-b:a","128k","-shortest",
                          "-movflags","+faststart","-f","mp4",str(final)],capture_output=True,text=True,timeout=600)
        if p.returncode: final.unlink(missing_ok=True); raise RuntimeError(f"Audio mix failed: {(p.stderr or p.stdout)[-1000:]}")
        probe=subprocess.run([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type,codec_name,width,height","-of","json",str(final)],capture_output=True,text=True,timeout=30)
        if probe.returncode: final.unlink(missing_ok=True); raise RuntimeError("ffprobe could not verify the output.")
        meta=json.loads(probe.stdout); streams=meta.get("streams",[])
        if not any(s.get("codec_type")=="audio" for s in streams) or not any(s.get("codec_type")=="video" for s in streams):
            final.unlink(missing_ok=True); raise RuntimeError("Quality gate failed: both audio and video streams are required.")
        actual=float(meta.get("format",{}).get("duration",0))
        if final.stat().st_size<30000 or abs(actual-seconds)>.7:
            final.unlink(missing_ok=True); raise RuntimeError(f"Quality gate failed: duration {actual:.2f}s, expected {seconds:.2f}s.")
        final.replace(output)
    return {"status":"COMPLETED","video":str(output),"video_bytes":output.stat().st_size,
            "duration_seconds":round(actual,3),"shots":len(shots),"width":w,"height":h,"fps":fps,
            "audio":"Hindi eSpeak dialogue + locally synthesized drone/ambience",
            "visual_style":"textured procedural illustration; not photorealistic",
            "resources_before_render":preflight}


def render_production(storyboard: Path, output: Path, crf: int=21) -> dict:
    """Serialize production jobs with FCE's SQLite render lease."""
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    store = JobStore(output.parent / (output.stem + "_fce_project") / "database" / "jobs.sqlite3")
    job_id = "fce-" + uuid.uuid4().hex[:12]
    store.create(job_id, "voiced_production_preview", str(output))
    store.update(job_id, "RUNNING", "Generating procedural shot plates and voiced preview.")
    try:
        with store.render_lease(job_id):
            result = _render_production_unlocked(storyboard, output, crf)
        store.update(job_id, "COMPLETED", "Audio/video MP4 verified.")
        result["job_id"] = job_id
        return result
    except Exception as exc:
        store.update(job_id, "FAILED", str(exc))
        raise
