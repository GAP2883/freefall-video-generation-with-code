"""Low-resolution procedural 2D character rig for FCE v6.

This is stylized silhouette animation, not photorealistic human synthesis.
"""
from __future__ import annotations
import math
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw


def _joint(a, length, angle):
    return (a[0]+math.cos(angle)*length, a[1]+math.sin(angle)*length)


def render_character_clip(output: Path, width: int, height: int, fps: int,
                          frames: int, action: str = "walk",
                          x_position: float = .52, scale: float = 1.0) -> Path:
    """Pipe one RGBA frame at a time to FFmpeg; no frame stack is retained."""
    if action not in {"walk","run","idle","wave"}:
        raise ValueError("action must be walk, run, idle or wave")
    if not (320 <= width <= 1280 and 180 <= height <= 720 and width%2==0 and height%2==0):
        raise ValueError("Character canvas outside supported even dimensions.")
    if not (1 <= fps <= 30 and 1 <= frames <= 1800 and .15 <= x_position <= .85 and .5 <= scale <= 1.4):
        raise ValueError("Character animation settings exceed safe limits.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is required.")
    output=Path(output)
    if output.exists(): raise FileExistsError(f"Refusing to overwrite {output}")
    output.parent.mkdir(parents=True,exist_ok=True)
    cmd=[ffmpeg,"-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgba",
         "-s",f"{width}x{height}","-r",str(fps),"-i","-","-an","-c:v","qtrle",
         "-pix_fmt","argb",str(output)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    cx=int(width*x_position); ground=int(height*.84); unit=height*.19*scale
    try:
        for frame in range(frames):
            t=frame/max(fps,1)
            phase=t*(10 if action=="run" else 6) if action in {"walk","run"} else 0
            stride=math.sin(phase)*(.34 if action=="run" else .23)
            bob=abs(math.sin(phase*2))*unit*.045 if action in {"walk","run"} else math.sin(t*2)*unit*.012
            canvas=Image.new("RGBA",(width,height),(0,0,0,0)); d=ImageDraw.Draw(canvas)
            hip=(cx,ground-unit*1.02-bob); shoulder=(cx,ground-unit*1.72-bob)
            head=(cx,ground-unit*1.96-bob)
            d.ellipse((head[0]-unit*.18,head[1]-unit*.18,head[0]+unit*.18,head[1]+unit*.18),
                      fill=(34,29,31,255))
            d.line((shoulder,hip),fill=(48,43,43,255),width=max(5,int(unit*.24)))
            for side in (-1,1):
                shoulder_pt=(shoulder[0]+side*unit*.07,shoulder[1]+unit*.08)
                hip_pt=(hip[0]+side*unit*.07,hip[1])
                if action=="wave" and side==1:
                    elbow=(shoulder_pt[0]+unit*.38,shoulder_pt[1]-unit*.38)
                    hand=(elbow[0]+unit*.08,elbow[1]-unit*.34)
                else:
                    swing=math.sin(phase+math.pi*(side>0))*.55 if action in {"walk","run"} else 0
                    elbow=_joint(shoulder_pt,unit*.43,math.pi/2+side*.45+swing)
                    hand=_joint(elbow,unit*.40,math.pi/2+side*.25+swing)
                d.line((shoulder_pt,elbow,hand),fill=(74,54,43,255),width=max(4,int(unit*.12)),joint="curve")
                swing=math.sin(phase+math.pi*(side>0))*.65 if action in {"walk","run"} else 0
                knee=_joint(hip_pt,unit*.53,math.pi/2+swing)
                foot=_joint(knee,unit*.48,math.pi/2-swing*.7)
                d.line((hip_pt,knee,foot),fill=(29,31,38,255),width=max(5,int(unit*.14)),joint="curve")
            proc.stdin.write(canvas.tobytes())
        proc.stdin.close()
        stderr=proc.stderr.read().decode("utf-8","replace")
        code=proc.wait(timeout=180)
        if code or not output.is_file(): raise RuntimeError("Character encode failed: "+stderr[-1000:])
    except Exception:
        if proc.poll() is None: proc.kill()
        output.unlink(missing_ok=True)
        raise
    return output
