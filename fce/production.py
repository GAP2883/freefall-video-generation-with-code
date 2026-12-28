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
    """Create a shot-aware, layered devotional illustration.

    Each storyboard shot gets its own camera composition. This is still a
    procedural animatic (not neural photorealism), but it avoids reusing one
    generic Radha/diya pose for every scene.
    """
    rng = np.random.default_rng(seed)
    desc = " ".join(str(shot.get(k, "")) for k in ("shot_type", "visual_description", "action")).lower()
    loc = (str(scene.get("location", "")) + " " + str(scene.get("heading", ""))).lower()
    temple = any(x in loc for x in ("temple courtyard", "temple interior", "temple grounds", "मंदिर का आँगन", "मंदिर प्रांगण"))
    close_hands = any(x in desc for x in ("close_up", "close-up", "macro", "hands", "hand"))
    establishing = any(x in desc for x in ("extreme_wide", "establishing", "landscape"))
    has_krishna = any(x in desc for x in ("krishna", "कृष्ण")) or any(
        any(x in str(c).lower() for x in ("krishna", "कृष्ण")) for c in scene.get("characters", [])
    )
    has_radha = any(x in desc for x in ("radha", "राधा")) or any(
        any(x in str(c).lower() for x in ("radha", "राधा")) for c in scene.get("characters", [])
    )
    # Dawn gradient with a restrained warm horizon.
    top = np.array([18, 29, 54], dtype=np.float32)
    bottom = np.array([226, 145, 94], dtype=np.float32)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    pixels = np.repeat((top * (1-t) + bottom*t).astype(np.uint8)[:, None, :], w, axis=1)
    img = Image.fromarray(pixels, "RGB").convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    sx, sy, radius = int(w*.73), int(h*.39), int(h*.27)
    glow = Image.new("RGBA", (w, h), (0,0,0,0))
    gd = ImageDraw.Draw(glow)
    for r in range(radius, 0, -8):
        gd.ellipse((sx-r, sy-r, sx+r, sy+r), fill=(255, 184, 111, int(48*(1-r/radius))))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(24)))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((sx-27, sy-27, sx+27, sy+27), fill=(255, 224, 174, 245))

    # Location-specific architecture and landscape.
    if temple:
        d.rectangle((0, int(h*.61), w, h), fill=(139, 103, 78, 255))
        d.polygon([(w*.25,h*.34),(w*.5,h*.08),(w*.75,h*.34)], fill=(82,62,57,255))
        d.rectangle((w*.29,h*.31,w*.71,h*.83), fill=(174,133,98,255), outline=(225,185,137,255), width=5)
        d.rectangle((w*.43,h*.48,w*.57,h*.83), fill=(57,43,39,255))
        for x in (w*.18,w*.32,w*.68,w*.82):
            d.rectangle((x-15,h*.27,x+15,h*.85), fill=(155,116,83,255), outline=(220,174,124,255), width=3)
        for y in range(int(h*.68),h,24):
            d.line((0,y,w,y), fill=(77,60,52,100), width=2)
        for x in (w*.12,w*.87):
            for a in range(8):
                ang=a*math.pi/4; px=x+math.cos(ang)*9; py=h*.86+math.sin(ang)*6
                d.ellipse((px-4,py-3,px+4,py+3), fill=(222,137,103,220))
    else:
        for j,(base,amp,color) in enumerate(((.54,.09,(105,111,125,255)),(.64,.08,(62,83,91,255)),(.73,.055,(32,58,63,255)))):
            pts=[(0,h)]
            for x in range(0,w+1,8):
                y=int(h*base+math.sin(x/w*math.pi*(2.3+j*.25)+j)*h*amp+rng.normal(0,h*.008))
                pts.append((x,y))
            pts.append((w,h)); d.polygon(pts,fill=color)
        # Village roofs and temple in the far distance.
        for x,y,scale in ((w*.08,h*.62,.75),(w*.19,h*.59,1.0),(w*.31,h*.64,.65)):
            d.rectangle((x,y,x+42*scale,y+34*scale),fill=(99,68,55,255))
            d.polygon([(x-5,y),(x+21*scale,y-22*scale),(x+47*scale,y)],fill=(66,49,47,255))
        d.rectangle((w*.43,h*.52,w*.48,h*.69),fill=(74,60,55,255))
        d.polygon([(w*.41,h*.52),(w*.455,h*.43),(w*.50,h*.52)],fill=(59,52,53,255))
        d.polygon([(0,h*.72),(w,h*.68),(w,h),(0,h)],fill=(34,86,105,245))
        for _ in range(220):
            x=int(rng.integers(0,w)); y=int(rng.uniform(h*.73,h))
            d.line((x,y,min(w,x+int(rng.integers(5,35)),),y),fill=(196,194,176,int(rng.integers(18,85))),width=1)

    # Shot-specific camera staging. Wide shots keep the environment dominant.
    if close_hands:
        # Foreground hands and diya detail; no full-body character silhouette.
        cx, cy = int(w*.5), int(h*.69)
        d.ellipse((cx-95,cy-19,cx+95,cy+34),fill=(137,73,47,255),outline=(224,166,108,255),width=5)
        d.ellipse((cx-72,cy-14,cx+72,cy+9),fill=(47,29,24,255))
        d.ellipse((cx-8,cy-77,cx+8,cy-12),fill=(255,167,58,255))
        d.ellipse((cx-3,cy-65,cx+3,cy-15),fill=(255,240,196,255))
        d.rounded_rectangle((cx-120,cy-112,cx-18,cy-70),radius=18,fill=(177,112,88,255),outline=(226,178,145,255),width=3)
        d.rounded_rectangle((cx+18,cy-112,cx+120,cy-70),radius=18,fill=(177,112,88,255),outline=(226,178,145,255),width=3)
    elif establishing:
        # No foreground character in an establishing frame.
        pass
    else:
        # Place characters according to the shot's story content.
        positions=[]
        if has_radha and has_krishna:
            positions=[(int(w*.37),"radha"),(int(w*.66),"krishna")]
        elif has_krishna:
            positions=[(int(w*.58),"krishna")]
        elif has_radha:
            positions=[(int(w*.62),"radha")]
        elif temple:
            positions=[(int(w*.62),"radha")]
        for cx,kind in positions:
            gy=int(h*.88)
            if kind=="radha":
                # Consistent rose sari, braid, gold border; three-quarter profile.
                d.ellipse((cx-17,gy-164,cx+17,gy-128),fill=(150,102,81,255))
                d.pieslice((cx-20,gy-172,cx+20,gy-126),180,360,fill=(30,24,28,255))
                d.arc((cx-17,gy-166,cx+17,gy-128),190,350,fill=(232,190,150,255),width=2)
                d.line((cx+15,gy-145,cx+23,gy-88,cx+16,gy-35),fill=(29,24,27,255),width=7)
                d.polygon([(cx-20,gy-130),(cx+20,gy-130),(cx+47,gy-8),(cx-38,gy-8)],fill=(151,76,96,255))
                d.polygon([(cx+8,gy-127),(cx+22,gy-119),(cx+48,gy-8),(cx+12,gy-8)],fill=(184,101,117,255))
                d.line((cx+13,gy-125,cx+39,gy-10),fill=(235,197,126,255),width=4)
                d.ellipse((cx-20,gy-104,cx-13,gy-97),fill=(219,177,119,255))
            else:
                # Krishna: soft blue complexion, yellow garments, peacock feather.
                d.ellipse((cx-19,gy-168,cx+19,gy-128),fill=(91,151,190,255),outline=(164,207,226,255),width=2)
                d.arc((cx-20,gy-174,cx+20,gy-126),185,355,fill=(27,35,50,255),width=8)
                d.polygon([(cx+5,gy-169),(cx+18,gy-206),(cx+27,gy-168)],fill=(34,112,91,255))
                d.ellipse((cx+14,gy-201,cx+27,gy-188),fill=(48,111,143,255),outline=(219,185,99,255),width=2)
                d.polygon([(cx-20,gy-128),(cx+20,gy-128),(cx+37,gy-8),(cx-35,gy-8)],fill=(224,177,65,255))
                d.polygon([(cx-5,gy-122),(cx+6,gy-122),(cx+14,gy-8),(cx-15,gy-8)],fill=(245,213,115,255))
                d.line((cx-14,gy-117,cx-23,gy-35),fill=(87,151,190,255),width=9)
                d.line((cx+14,gy-117,cx+25,gy-35),fill=(87,151,190,255),width=9)
                d.line((cx-20,gy-72,cx+22,gy-72),fill=(115,75,44,255),width=4)
        # Small foreground diya motif only in devotional riverbank scenes.
        if not temple and has_radha and not has_krishna:
            dx,dy=int(w*.28),int(h*.79)
            d.ellipse((dx-21,dy-7,dx+21,dy+9),fill=(140,73,43,255),outline=(224,163,102,255),width=2)
            d.ellipse((dx-3,dy-31,dx+3,dy-5),fill=(255,174,63,255))

    # Soft grain, restrained vignette, and gentle atmospheric finish.
    arr=np.asarray(img.convert("RGB"),dtype=np.float32)
    arr=np.clip(arr+rng.normal(0,2.2,(h,w,1)),0,255).astype(np.uint8)
    img=Image.fromarray(arr,"RGB")
    vign=Image.new("L",(w,h),0); vd=ImageDraw.Draw(vign)
    vd.ellipse((-w*.12,-h*.18,w*1.12,h*1.18),fill=185)
    vign=vign.filter(ImageFilter.GaussianBlur(max(18,int(w*.06))))
    img=Image.composite(img,Image.new("RGB",(w,h),(10,15,25)),vign)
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
