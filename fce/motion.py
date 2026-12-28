"""Lightweight FFmpeg motion effects for phone-safe FCE previews."""
from __future__ import annotations


def cinematic_motion_filter(width: int, height: int, fps: int, frames: int,
                            scene: dict, shot: dict) -> str:
    """Build a deterministic Ken-Burns move plus low-cost animated atmosphere.

    The still illustration remains locally generated. FFmpeg adds a gentle
    camera push/drift and a location-aware moving highlight without allocating
    a full-resolution frame sequence in Python.
    """
    if min(width, height, fps, frames) <= 0:
        raise ValueError("Motion filter dimensions, FPS and frames must be positive.")

    span = max(frames - 1, 1)
    zoom_step = 0.055 / span
    period = max(fps * 4, frames)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        "zoompan="
        f"z='min(1+{zoom_step:.12f}*on,1.055)':"
        f"x='iw/2-(iw/zoom/2)+sin(on/{period}*PI*2)*iw*0.006':"
        f"y='ih/2-(ih/zoom/2)+cos(on/{period}*PI*2)*ih*0.004':"
        f"d=1:s={width}x{height}:fps={fps}"
    )

    location = (str(scene.get("location", "")) + " " +
                str(scene.get("heading", ""))).lower()
    description = " ".join(str(shot.get(k, "")) for k in
                           ("shot_type", "visual_description", "action")).lower()
    river = any(word in location + " " + description
                for word in ("river", "riverside", "ghat", "नदी", "नदीतट", "घाट"))
    if river:
        # Two narrow, slow-moving reflective streaks; no extra frame buffers.
        vf += (
            ",drawbox=x='mod(t*72,w+64)-64':y='h*0.805':w=42:h=2:"
            "color=0xF7D9A5@0.48:t=fill"
            ",drawbox=x='mod(t*49+90,w+52)-52':y='h*0.875':w=28:h=1:"
            "color=0xB9DCE5@0.34:t=fill"
        )
    else:
        # A few tiny drifting warm motes add depth to courtyard/interior plates.
        vf += (
            ",drawbox=x='mod(t*13+iw*0.18,iw)':y='h*0.36+sin(t*1.1)*h*0.025':"
            "w=2:h=2:color=0xF6D9A5@0.38:t=fill"
            ",drawbox=x='mod(t*9+iw*0.62,iw)':y='h*0.49+cos(t*0.8)*h*0.02':"
            "w=2:h=2:color=0xF6D9A5@0.30:t=fill"
        )
    return vf + ",format=yuv420p"
