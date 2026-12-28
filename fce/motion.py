"""Phone-safe cinematic motion and finishing filters for FCE previews."""
from __future__ import annotations


def cinematic_motion_filter(width: int, height: int, fps: int, frames: int,
                            scene: dict, shot: dict) -> str:
    """Build a stronger shot-aware camera move and restrained cinematic finish.

    All effects are FFmpeg filters: no Python frame buffers or generated
    full-resolution image sequences are allocated during rendering.
    """
    if min(width, height, fps, frames) <= 0:
        raise ValueError("Motion filter dimensions, FPS and frames must be positive.")

    span = max(frames - 1, 1)
    shot_type = str(shot.get("shot_type", "")).upper().replace("-", "_")
    # A visibly stronger but bounded push; the extra crop margin also permits
    # a small directional truck/tilt without exposing empty frame edges.
    zoom_gain, pan_x, pan_y = {
        "ESTABLISHING": (0.075, 0.014, 0.004),
        "WIDE": (0.080, -0.014, 0.003),
        "MEDIUM": (0.095, 0.016, -0.006),
        "CLOSE_UP": (0.115, -0.018, 0.008),
        "DETAIL": (0.125, 0.006, -0.010),
    }.get(shot_type, (0.085, 0.010, 0.005))
    zoom_step = zoom_gain / span
    period = max(fps * 5, frames)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        "zoompan="
        f"z='min(1+{zoom_step:.12f}*on,{1 + zoom_gain:.3f})':"
        f"x='iw/2-(iw/zoom/2)+sin(on/{period}*PI*2)*iw*0.008+on/{span}*iw*{pan_x:.4f}':"
        f"y='ih/2-(ih/zoom/2)+cos(on/{period}*PI*2)*ih*0.006+on/{span}*ih*{pan_y:.4f}':"
        f"d=1:s={width}x{height}:fps={fps}"
    )

    location = (str(scene.get("location", "")) + " " +
                str(scene.get("heading", ""))).lower()
    description = " ".join(str(shot.get(k, "")) for k in
                           ("shot_type", "visual_description", "action")).lower()
    river = any(word in location + " " + description
                for word in ("river", "riverside", "ghat", "नदी", "नदीतट", "घाट"))

    if river:
        # Layered water glints move at different speeds to imply depth.
        vf += (
            ",drawbox=x='mod(t*72,w+64)-64':y='h*0.805':w=42:h=2:"
            "color=0xF7D9A5@0.52:t=fill"
            ",drawbox=x='mod(t*49+90,w+52)-52':y='h*0.875':w=28:h=1:"
            "color=0xB9DCE5@0.38:t=fill"
            ",drawbox=x='mod(t*31+170,w+76)-76':y='h*0.925':w=18:h=1:"
            "color=0xFFF0D0@0.30:t=fill"
            ",drawbox=x='mod(t*11+w*0.22,w)':y='h*0.34+sin(t)*h*0.02':"
            "w=2:h=2:color=0xFFE2B0@0.34:t=fill"
        )
    else:
        # More than two independent motes make the atmosphere perceptible,
        # while remaining simple 2x2 overlays rather than rendered particles.
        for speed, xpos, ypos, alpha in (
            (13, 0.18, 0.30, 0.42), (9, 0.62, 0.47, 0.34),
            (7, 0.82, 0.63, 0.30), (17, 0.38, 0.73, 0.26),
            (5, 0.73, 0.22, 0.24),
        ):
            vf += (
                f",drawbox=x='mod(t*{speed}+w*{xpos},w)':"
                f"y='h*{ypos}+sin(t*{speed / 12:.3f})*h*0.018':"
                f"w=2:h=2:color=0xF6D9A5@{alpha:.2f}:t=fill"
            )

    # Five finishing touches: warm contrast/saturation, warm highlight bias,
    # edge vignette, restrained detail sharpening, and animated fine grain.
    vf += (
        ",eq=contrast=1.10:saturation=1.14:brightness=0.008:gamma=1.02"
        ",colorbalance=rs=0.018:gs=0.004:bs=-0.014:rm=0.012:gm=0:bm=-0.008"
        ",vignette=PI/5"
        ",unsharp=5:5:0.30:3:3:0.0"
        ",noise=alls=2:allf=t+u"
        ",format=yuv420p"
    )
    return vf
